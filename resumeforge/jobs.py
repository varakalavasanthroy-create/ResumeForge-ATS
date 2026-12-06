"""Bounded local optimization jobs with private persistent inputs and checkpoints."""
import hashlib
import json
import re
import shutil
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from .optimizer import Config, optimize, render, validate
from .progress import read_progress

ACTIVE = {"queued", "running", "pause_requested", "cancel_requested"}


class CapacityError(ValueError):
    pass


def storage_lease(root):
    lease = (root / "service.lock").open("a+b")
    try:
        if sys.platform == "win32":
            import msvcrt
            if lease.tell() == 0:
                lease.write(b"0")
                lease.flush()
            lease.seek(0)
            msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lease.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        lease.close()
        raise CapacityError("Job storage is already in use by another process") from exc
    return lease


def file_hash(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


class JobManager:
    def __init__(self, root, runner=optimize, workers=1, queue_size=1, retained=20):
        if any(type(value) is not int for value in (workers, queue_size, retained)):
            raise TypeError("Local worker limits must be integers")
        if not 1 <= workers <= 4 or not 0 <= queue_size <= 10 or not 1 <= retained <= 100:
            raise ValueError("Invalid local worker limits")
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lease = storage_lease(self.root)
        self.runner = runner
        self.lock = threading.RLock()
        self.records = {}
        self.closed = False
        self.retained = retained
        self.capacity = threading.BoundedSemaphore(workers + queue_size)
        try:
            for directory in sorted(self.root.iterdir()):
                if not re.fullmatch(r"[0-9a-f]{32}", directory.name) or directory.is_symlink():
                    continue
                if not (directory / "state.json").is_file():
                    continue
                record = json.loads((directory / "state.json").read_text())
                if record.get("id") != directory.name or record.get("schema") != 1:
                    raise ValueError("Invalid local job metadata")
                Config(**record["config"])
                record["control"] = None
                record["generation"] = 0
                record.setdefault("artifact_sha256", {})
                if record["status"] in ACTIVE:
                    record["status"] = "cancelled" if record["status"] == "cancel_requested" else "paused"
                    record["error"] = "Execution interrupted; checkpoint retained"
                self.records[record["id"]] = record
                self._save(record)
            if len(self.records) > retained:
                raise CapacityError("Stored jobs exceed the configured retention limit")
            self.executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="resumeforge")

        except Exception:
            self.lease.close()
            raise

    def _path(self, job_id, name):
        return self.root / job_id / name

    def _save(self, record):
        keys = ("id", "status", "config", "input_sha256", "created_at", "error", "artifact_sha256")
        state = {key: record[key] for key in keys}
        state["schema"] = 1
        self._atomic(self._path(record["id"], "state.json"), json.dumps(state))

    @staticmethod
    def _atomic(path, text):
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(text.encode("utf-8"))
        temporary.replace(path)

    def _payload(self, record):
        with self._path(record["id"], "input.json").open("rb") as source:
            raw = source.read(300_001)
        if len(raw) > 300_000 or hashlib.sha256(raw).hexdigest() != record["input_sha256"]:
            raise ValueError("Job input integrity mismatch")
        payload = json.loads(raw)
        if payload["config"] != record["config"]:
            raise ValueError("Job configuration mismatch")
        return payload

    def create(self, payload):
        config = Config(**payload.get("config", {}))
        validate(payload["evidence"])
        if not payload["resume"].strip() or not payload["jd"].strip():
            raise ValueError("Empty job input")
        payload = dict(payload, config=asdict(config))
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
        if len(raw) > 300_000:
            raise ValueError("Job input exceeds byte budget")
        with self.lock:
            if self.closed or len(self.records) >= self.retained:
                raise CapacityError("Local job storage capacity reached")
            if shutil.disk_usage(self.root).free < 100_000_000:
                raise CapacityError("Insufficient local disk space")
            if not self.capacity.acquire(blocking=False):
                raise CapacityError("Local worker queue is full")
            job_id = uuid.uuid4().hex
            record = {"id": job_id, "status": "queued", "config": asdict(config),
                      "input_sha256": hashlib.sha256(raw).hexdigest(),
                      "created_at": time.time(), "error": None, "control": None, "artifact_sha256": {},
                      "generation": 1}
            directory = self.root / job_id
            created = False
            try:
                directory.mkdir(mode=0o700)
                created = True
                with (directory / "input.json").open("xb") as target:
                    target.write(raw)
                self.records[job_id] = record
                self._save(record)
                self.executor.submit(self._run, job_id, False, record["generation"])
            except Exception:
                if self.records.get(job_id) is record:
                    del self.records[job_id]
                try:
                    if created and directory.exists():
                        shutil.rmtree(directory)
                finally:
                    self.capacity.release()
                raise
        return self.summary(job_id)

    def _control(self, job_id):
        with self.lock:
            return self.records[job_id]["control"]

    def _run(self, job_id, resume, generation):
        with self.lock:
            record = self.records.get(job_id)
            if record is None or record["generation"] != generation:
                return
        try:
            with self.lock:
                record = self.records[job_id]
                record["status"] = (record["control"] + "_requested"
                                    if record["control"] else "running")
                self._save(record)
            payload = self._payload(record)
            result = self.runner(payload["resume"], payload["jd"], payload["evidence"],
                                 Config(**record["config"]), self._path(job_id, "checkpoint.sqlite"),
                                 control=lambda: self._control(job_id), resume=resume)
            report_text = json.dumps(result, indent=2)
            self._atomic(self._path(job_id, "best.txt"), result["text"])
            self._atomic(self._path(job_id, "report.json"), report_text)
            with self.lock:
                record["status"] = {"Paused": "paused", "Cancelled": "cancelled"}.get(
                    result["stop"], "completed")
                record["error"] = None
                record["artifact_sha256"] = {
                    "resume": hashlib.sha256(result["text"].encode()).hexdigest(),
                    "report": hashlib.sha256(report_text.encode()).hexdigest(),
                }
                self._save(record)
        except Exception:  # noqa: BLE001 -- Worker boundary sanitizes all private input errors.
            with self.lock:
                record = self.records.get(job_id)
                if record is not None and record["generation"] == generation:
                    record["status"] = "failed"
                    record["error"] = "Optimization failed; validate inputs, evidence and checkpoint"
                    try:
                        self._save(record)
                    except OSError:
                        pass
        finally:
            self.capacity.release()

    def control(self, job_id, action):
        with self.lock:
            record = self.records[job_id]
            if action == "resume":
                if self.closed or record["status"] not in {"paused", "cancelled", "failed"}:
                    raise ValueError("Job cannot be resumed in its current state")
                if not self.capacity.acquire(blocking=False):
                    raise CapacityError("Local worker queue is full")
                previous = dict(record)
                try:
                    self._payload(record)
                    record.update(control=None, status="queued", error=None,
                                  generation=record["generation"] + 1)
                    self._save(record)
                    self.executor.submit(self._run, job_id, True, record["generation"])
                except Exception:
                    record.update(previous)
                    try:
                        self._save(record)
                    finally:
                        self.capacity.release()
                    raise
            elif action in {"pause", "cancel"}:
                if record["status"] not in ACTIVE:
                    raise ValueError("Job is not active")
                if record["control"] != "cancel":
                    record["control"] = action
                record["status"] = record["control"] + "_requested"
                self._save(record)
            else:
                raise ValueError("Unknown job control")
        return self.summary(job_id)

    def summary(self, job_id):
        with self.lock:
            record = dict(self.records[job_id])
        progress = None
        try:
            progress = read_progress(self._path(job_id, "checkpoint.sqlite"))
        except (ValueError, OSError, KeyError, TypeError):
            pass
        return {"job_id": job_id, "status": record["status"], "error": record["error"],
                "created_at": record["created_at"], "target": record["config"]["target"],
                "policy": record["config"]["policy"], "progress": progress}

    def list(self):
        with self.lock:
            ids = sorted(self.records, key=lambda key: self.records[key]["created_at"], reverse=True)
        result = []
        for job_id in ids:
            try:
                result.append(self.summary(job_id))
            except KeyError:
                continue
        return result

    def artifact(self, job_id, kind):
        with self.lock:
            record = self.records[job_id]
            self._payload(record)
            names = {"resume": "best.txt", "report": "report.json"}
            if kind not in names:
                raise ValueError("Unknown artifact")
            path = self._path(job_id, names[kind])
            expected = record["artifact_sha256"].get(kind)
            if not path.is_file() or expected is None:
                raise FileNotFoundError("No verified exported version yet")
            if file_hash(path) != expected:
                raise ValueError("Exported artifact integrity mismatch")
            return path

    def comparison(self, job_id):
        import difflib

        with self.lock:
            record = self.records[job_id]
            payload = self._payload(record)
            revised = self.artifact(job_id, "resume").read_bytes().decode("utf-8")
            lines = difflib.unified_diff(
                payload["resume"].splitlines(keepends=True), revised.splitlines(keepends=True),
                fromfile="original", tofile="selected")
            diff = "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                           for line in lines)
            return {"original": payload["resume"], "optimized": revised, "diff": diff}

    def rollback(self, job_id, version):
        with self.lock:
            record = self.records[job_id]
            if record["status"] in ACTIVE:
                raise ValueError("Pause the job before exporting a prior version")
            payload = self._payload(record)
            result = optimize(payload["resume"], payload["jd"], payload["evidence"],
                              Config(**record["config"]), self._path(job_id, "checkpoint.sqlite"))
            if not 0 <= version < len(result["versions"]):
                raise ValueError("Unknown version")
            text = render(payload["resume"], result["versions"][version], validate(payload["evidence"]))
            path = self._path(job_id, f"version-{version}.txt")
            if path.exists() and file_hash(path) != hashlib.sha256(text.encode()).hexdigest():
                raise ValueError("Version export integrity mismatch")
            if not path.exists():
                with path.open("xb") as target:
                    target.write(text.encode())
            return path

    def delete(self, job_id):
        with self.lock:
            record = self.records[job_id]
            if record["status"] in ACTIVE:
                raise ValueError("Stop the job before deleting its private files")
            directory = self.root / job_id
            if directory.exists():
                shutil.rmtree(directory)
            del self.records[job_id]

    def shutdown(self):
        with self.lock:
            self.closed = True
            for record in self.records.values():
                if record["status"] in ACTIVE and record["control"] != "cancel":
                    record["control"] = "pause"
        self.executor.shutdown(wait=True)
        self.lease.close()
