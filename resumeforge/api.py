"""Single-user local workbench and bounded private background jobs."""
import hashlib
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
from contextlib import asynccontextmanager
from importlib.metadata import version
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .checkers import ManualAdapter, catalogue
from .dashboard import HTML
from .ingestion import MAX_BYTES, extract_bytes, parser_slot
from .jobs import CapacityError, JobManager
from .optimizer import Config, metrics, optimize
from .records import Application, Measurement
from .workspace import LocalWorkspace


@asynccontextmanager
async def lifespan(application):
    try:
        yield
    finally:
        manager = getattr(application.state, "jobs", None)
        if manager is not None:
            manager.shutdown()
            application.state.jobs = None


app = FastAPI(title="ResumeForge ATS", version=version("resumeforge-ats"), lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
manager_lock = threading.Lock()


def get_manager():
    with manager_lock:
        if getattr(app.state, "jobs", None) is None:
            try:
                app.state.jobs = JobManager(
                    Path(os.environ.get("RESUMEFORGE_DATA_DIR", "private/jobs")),
                    workers=int(os.environ.get("RESUMEFORGE_WORKERS", "1")),
                    queue_size=int(os.environ.get("RESUMEFORGE_QUEUE", "1")),
                )
            except (ValueError, TypeError, KeyError, OSError) as exc:
                raise HTTPException(503, "Local job storage is unavailable") from exc
        return app.state.jobs


class Inputs(BaseModel):
    resume: str = Field(min_length=1, max_length=100000)
    jd: str = Field(min_length=1, max_length=50000)
    evidence: list[dict[str, Any]] = Field(default_factory=list, max_length=100)
    config: dict[str, Any] = Field(default_factory=dict)


@app.middleware("http")
async def local_requests(request: Request, call_next):
    from starlette.responses import PlainTextResponse

    if request.method in {"POST", "DELETE"}:
        if request.headers.get("origin") not in (None, str(request.base_url).rstrip("/")):
            return PlainTextResponse("Foreign origin", status_code=403)
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            limit = {"/extract": MAX_BYTES, "/documents/edit": 7_000_000}.get(
                request.url.path, 300000)
            if not size.isdigit() or int(size) > limit:
                return PlainTextResponse("Request body limit", status_code=413)
            body = bytearray()
            async for chunk in request.stream():
                if len(chunk) > limit - len(body):
                    return PlainTextResponse("Request body limit", status_code=413)
                body.extend(chunk)
            if len(body) != int(size):
                return PlainTextResponse("Request length mismatch", status_code=400)
            request._body = bytes(body)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_fields(request, error):
    return JSONResponse({"detail": "Invalid request fields"}, status_code=422)


@app.post("/extract")
async def extract_document(request: Request, filename: str):
    try:
        return await run_in_threadpool(extract_bytes, await request.body(), filename)
    except BlockingIOError as exc:
        raise HTTPException(429, "Local document parser is busy") from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, "Unsupported document or extraction limit reached") from exc
    except OSError as exc:
        raise HTTPException(503, "Local document parser is unavailable") from exc


class DocumentEdit(BaseModel):
    suffix: Literal[".pdf", ".docx", ".tex"]
    content: str = Field(min_length=1, max_length=6_666_668)
    old: str = Field(min_length=1, max_length=4000)
    fact: dict[str, Any]


@app.post("/documents/edit")
def edit_document(data: DocumentEdit):
    if not parser_slot.acquire(blocking=False):
        raise HTTPException(429, "Local document parser is busy")
    try:
        proc = subprocess.run([sys.executable, "-m", "resumeforge.editable"],
                              input=data.model_dump_json().encode(), capture_output=True,
                              timeout=90, check=False)
        if proc.returncode or len(proc.stdout) > 24_000_000:
            raise HTTPException(422, "Edit rejected. Check the scope, exact line, "
                                "citation, document format and local Poppler installation.")
        return Response(content=proc.stdout, media_type="application/json")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise HTTPException(503, "Document editor unavailable or timed out") from exc
    finally:
        parser_slot.release()


@app.post("/analyze")
def analyze(data: Inputs):
    return metrics(data.resume, data.jd)


@app.post("/optimize")
def run(data: Inputs):
    try:
        with tempfile.TemporaryDirectory() as directory:
            return optimize(data.resume, data.jd, data.evidence, Config(**data.config),
                            Path(directory) / "state.sqlite")
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, "Invalid evidence or optimizer configuration") from exc


@app.post("/jobs", status_code=202)
def create_job(data: Inputs):
    try:
        return get_manager().create(data.model_dump())
    except CapacityError as exc:
        raise HTTPException(429, "Local job capacity reached") from exc
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, "Invalid job input, evidence or configuration") from exc
    except OSError as exc:
        raise HTTPException(503, "Local job storage operation failed") from exc


@app.get("/jobs")
def list_jobs():
    return get_manager().list()


@app.get("/jobs/{job_id}")
def job_status(job_id: str):
    try:
        return get_manager().summary(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Unknown job") from exc


@app.post("/jobs/{job_id}/control/{action}")
def control_job(job_id: str, action: Literal["pause", "cancel", "resume"]):
    try:
        return get_manager().control(job_id, action)
    except KeyError as exc:
        raise HTTPException(404, "Unknown job") from exc
    except CapacityError as exc:
        raise HTTPException(429, "Local worker queue is full") from exc
    except (ValueError, OSError) as exc:
        raise HTTPException(409, "Job control is unavailable in its current state") from exc


@app.get("/jobs/{job_id}/artifacts/{kind}")
def download_job(job_id: str, kind: Literal["resume", "report"]):
    manager = get_manager()
    try:
        with manager.lock:
            data = manager.artifact(job_id, kind).read_bytes()
        extension = "txt" if kind == "resume" else "json"
        return Response(data, media_type="text/plain" if kind == "resume" else "application/json",
                        headers={"Content-Disposition":
                                 f'attachment; filename="resumeforge-{job_id[:8]}.{extension}"'})
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(404, "Verified artifact is unavailable") from exc
    except ValueError as exc:
        raise HTTPException(409, "Artifact integrity verification failed") from exc
    except OSError as exc:
        raise HTTPException(503, "Local artifact storage is unavailable") from exc


@app.get("/jobs/{job_id}/comparison")
def comparison(job_id: str):
    try:
        return get_manager().comparison(job_id)
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(404, "Comparison is unavailable") from exc
    except ValueError as exc:
        raise HTTPException(409, "Input or artifact integrity verification failed") from exc
    except OSError as exc:
        raise HTTPException(503, "Local comparison storage is unavailable") from exc


@app.post("/jobs/{job_id}/versions/{version}")
def export_version(job_id: str, version: int):
    manager = get_manager()
    try:
        with manager.lock:
            data = manager.rollback(job_id, version).read_bytes()
        return Response(data, media_type="text/plain",
                        headers={"Content-Disposition":
                                 f'attachment; filename="resumeforge-version-{version}.txt"'})
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(404, "Version is unavailable") from exc
    except ValueError as exc:
        raise HTTPException(409, "Version export is unavailable or failed verification") from exc


@app.delete("/jobs/{job_id}", status_code=204)
def delete_job(job_id: str):
    try:
        get_manager().delete(job_id)
    except KeyError as exc:
        raise HTTPException(404, "Unknown job") from exc
    except ValueError as exc:
        raise HTTPException(409, "Stop the job before deleting its private files") from exc
    except OSError as exc:
        raise HTTPException(503, "Local deletion could not complete; retry is safe") from exc


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return HTML


class ProfileInput(BaseModel):
    evidence: list[dict[str, Any]] = Field(default_factory=list, max_length=100)
    expected_revision: str = Field(default="", pattern=r"^(?:[a-f0-9]{64})?$")


def career_call(operation):
    manager = get_manager()
    try:
        with manager.lock:
            return operation(LocalWorkspace(manager), manager)
    except KeyError as exc:
        raise HTTPException(404, "Unknown saved run") from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(409, "Career operation rejected; check inputs, revision and retention limits") from exc
    except (sqlite3.Error, OSError) as exc:
        raise HTTPException(503, "Private career storage is unavailable") from exc


@app.get("/career/profile")
def read_profile():
    return career_call(lambda workspace, manager: workspace.profile())


@app.post("/career/profile")
def save_profile(data: ProfileInput):
    return career_call(lambda workspace, manager: workspace.profile(
        data.evidence, data.expected_revision
    ))


@app.get("/career")
def career_summary():
    return career_call(lambda workspace, manager: {
        "applications": workspace.applications(), "summary": workspace.record(),
        "local_only": True, "outcome_causality_verified": False,
    })


@app.get("/career/providers")
def checker_providers():
    return catalogue()


def job_text_hashes(manager, job_id, version):
    record = manager.records[job_id]
    payload = manager._payload(record)
    resume = (payload["resume"].encode("utf-8") if version == "baseline"
              else manager.artifact(job_id, "resume").read_bytes())
    jd = payload["jd"].encode("utf-8")
    return {"resume_sha256": hashlib.sha256(resume).hexdigest(),
            "jd_sha256": hashlib.sha256(jd).hexdigest()}


@app.get("/career/jobs/{job_id}/hashes")
def career_job_hashes(job_id: str, version: Literal["baseline", "selected"] = "selected"):
    return career_call(lambda workspace, manager: job_text_hashes(manager, job_id, version))


@app.post("/career/applications")
def record_application(data: Application):
    return career_call(lambda workspace, manager: workspace.record(data))


@app.post("/career/measurements/{job_id}")
def record_measurement(job_id: str, data: Measurement, provider: str,
                       version: Literal["baseline", "selected"] = "selected"):
    def operation(workspace, manager):
        record = manager.records[job_id]
        payload = manager._payload(record)
        resume = (payload["resume"].encode("utf-8") if version == "baseline"
                  else manager.artifact(job_id, "resume").read_bytes())
        receipt = ManualAdapter(provider).import_record(
            data, resume, payload["jd"].encode("utf-8")
        )
        workspace.record(receipt)
        return {"measurement_method": "user_reported_manual",
                "provider_receipt_authenticity_verified": False}
    return career_call(operation)


@app.delete("/career", status_code=204)
def delete_career_data():
    career_call(lambda workspace, manager: workspace.delete())
