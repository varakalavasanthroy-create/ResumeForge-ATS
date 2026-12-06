"""Single-user local workbench and bounded private background jobs."""
import os
import tempfile
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .dashboard import HTML
from .ingestion import MAX_BYTES, extract_bytes
from .jobs import CapacityError, JobManager
from .optimizer import Config, metrics, optimize


@asynccontextmanager
async def lifespan(application):
    try:
        yield
    finally:
        manager = getattr(application.state, "jobs", None)
        if manager is not None:
            manager.shutdown()
            application.state.jobs = None


app = FastAPI(title="ResumeForge ATS", lifespan=lifespan)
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
    config: dict[str, float | int | str] = Field(default_factory=dict)


@app.middleware("http")
async def local_requests(request: Request, call_next):
    from starlette.responses import PlainTextResponse

    if request.method in {"POST", "DELETE"}:
        if request.headers.get("origin") not in (None, str(request.base_url).rstrip("/")):
            return PlainTextResponse("Foreign origin", status_code=403)
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            limit = MAX_BYTES if request.url.path == "/extract" else 300000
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
