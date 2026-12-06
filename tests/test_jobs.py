import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from resumeforge.api import app
from resumeforge.jobs import CapacityError, JobManager
from resumeforge.optimizer import Config, optimize


def payload():
    return {"resume": "Synthetic original", "jd": "Python",
            "evidence": [{"id": "one", "scope": "Academic project", "claim": "Used Python.",
                          "source": "Synthetic attestation", "status": "USER_CONFIRMED"}],
            "config": {"policy": "multiobjective", "target": 100}}


def wait(manager, job_id, statuses):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        result = manager.summary(job_id)
        if result["status"] in statuses:
            return result
        if result["status"] == "failed":
            raise AssertionError(result["error"])
        time.sleep(0.01)
    raise AssertionError("Synthetic optimization did not reach the requested state")


def test_background_job_artifacts_and_private_summary(tmp_path):
    manager = JobManager(tmp_path / "jobs")
    try:
        job = manager.create(payload())
        result = wait(manager, job["job_id"], {"completed"})
        assert result["progress"]["best_coverage"] == 100
        assert "Synthetic original" not in json.dumps(result)
        comparison = manager.comparison(job["job_id"])
        assert comparison["original"] == "Synthetic original"
        assert "Used Python." in comparison["optimized"]
        assert "No newline at end of file" in comparison["diff"]
        assert manager.rollback(job["job_id"], 0).read_text() == "Synthetic original"
        assert manager.artifact(job["job_id"], "report").exists()
    finally:
        manager.shutdown()


@pytest.mark.parametrize("action,stopped", [("pause", "paused"), ("cancel", "cancelled")])
def test_control_acknowledgement_and_explicit_resume(tmp_path, action, stopped):
    entered, release = threading.Event(), threading.Event()

    def runner(*args, **kwargs):
        entered.set()
        if not release.wait(5):
            raise TimeoutError("Synthetic worker gate")
        return optimize(*args, **kwargs)

    manager = JobManager(tmp_path, runner=runner)
    try:
        job_id = manager.create(payload())["job_id"]
        assert entered.wait(5)
        requested = manager.control(job_id, action)
        assert requested["status"] == action + "_requested"
        release.set()
        wait(manager, job_id, {stopped})
        manager.control(job_id, "resume")
        assert wait(manager, job_id, {"completed"})["progress"]["best_coverage"] == 100
    finally:
        release.set()
        manager.shutdown()


def test_queue_is_bounded_and_active_deletion_is_rejected(tmp_path):
    entered, release = threading.Event(), threading.Event()

    def runner(*args, **kwargs):
        entered.set()
        release.wait(5)
        return optimize(*args, **kwargs)

    manager = JobManager(tmp_path, runner=runner)
    try:
        first = manager.create(payload())["job_id"]
        assert entered.wait(5)
        second = manager.create(payload())["job_id"]
        with pytest.raises(CapacityError):
            manager.create(payload())
        with pytest.raises(ValueError):
            manager.delete(first)
        manager.control(second, "cancel")
        release.set()
        wait(manager, first, {"completed"})
        wait(manager, second, {"cancelled"})
    finally:
        release.set()
        manager.shutdown()


def test_restart_recovers_checkpoint_without_automatic_execution(tmp_path):
    manager = JobManager(tmp_path)
    job_id = manager.create(payload())["job_id"]
    wait(manager, job_id, {"completed"})
    manager.shutdown()
    state_file = tmp_path / job_id / "state.json"
    state = json.loads(state_file.read_text())
    state["status"] = "running"
    state_file.write_text(json.dumps(state))
    recovered = JobManager(tmp_path)
    try:
        assert recovered.summary(job_id)["status"] == "paused"
        recovered.control(job_id, "resume")
        assert wait(recovered, job_id, {"completed"})["progress"]["best_coverage"] == 100
    finally:
        recovered.shutdown()


def test_storage_lease_prevents_two_servers(tmp_path):
    manager = JobManager(tmp_path)
    try:
        with pytest.raises(CapacityError, match="already in use"):
            JobManager(tmp_path)
    finally:
        manager.shutdown()
    reopened = JobManager(tmp_path)
    reopened.shutdown()


def test_artifact_and_input_tampering_fail_closed(tmp_path):
    manager = JobManager(tmp_path)
    try:
        job_id = manager.create(payload())["job_id"]
        wait(manager, job_id, {"completed"})
        best = manager.artifact(job_id, "resume")
        best.write_text("Fabricated replacement")
        with pytest.raises(ValueError, match="integrity"):
            manager.artifact(job_id, "resume")
        source = tmp_path / job_id / "input.json"
        source.write_text("{}")
        with pytest.raises(ValueError, match="integrity"):
            manager.rollback(job_id, 0)
    finally:
        manager.shutdown()


def test_uuid_collision_does_not_remove_existing_job(tmp_path, monkeypatch):
    manager = JobManager(tmp_path)
    try:
        job_id = manager.create(payload())["job_id"]
        wait(manager, job_id, {"completed"})

        class Collision:
            hex = job_id

        monkeypatch.setattr("resumeforge.jobs.uuid.uuid4", lambda: Collision())
        with pytest.raises(FileExistsError):
            manager.create(payload())
        assert manager.summary(job_id)["status"] == "completed"
        assert manager.artifact(job_id, "resume").exists()
    finally:
        manager.shutdown()


def test_job_api_controls_comparison_downloads_and_deletion(tmp_path, monkeypatch):
    monkeypatch.setenv("RESUMEFORGE_DATA_DIR", str(tmp_path / "jobs"))
    with TestClient(app) as client:
        created = client.post("/jobs", json=payload())
        assert created.status_code == 202
        job_id = created.json()["job_id"]
        wait(app.state.jobs, job_id, {"completed"})
        summary = client.get("/jobs/" + job_id)
        assert summary.headers["cache-control"] == "no-store"
        assert "Synthetic original" not in summary.text
        assert client.get("/jobs/" + job_id + "/comparison").json()["original"] == "Synthetic original"
        download = client.get("/jobs/" + job_id + "/artifacts/resume")
        assert "Used Python." in download.text
        assert "attachment" in download.headers["content-disposition"]
        assert client.post("/jobs/" + job_id + "/versions/0").text == "Synthetic original"
        denied = client.delete("/jobs/" + job_id, headers={"origin": "https://unrelated.invalid"})
        assert denied.status_code == 403
        assert client.delete("/jobs/" + job_id).status_code == 204
        assert client.get("/jobs/" + job_id).status_code == 404
        assert not (tmp_path / "jobs" / job_id).exists()


def test_source_gates_precede_job_storage(tmp_path):
    manager = JobManager(tmp_path)
    try:
        data = payload()
        data["evidence"][0]["status"] = "DOCUMENT_SUPPORTED"
        with pytest.raises(TypeError, match="citation"):
            manager.create(data)
        assert manager.list() == []
    finally:
        manager.shutdown()


@pytest.mark.parametrize("policy", ["coverage", "multiobjective"])
def test_core_control_preserves_default_callers_and_requires_explicit_resume(tmp_path, policy):
    data = payload()
    cfg = Config(policy=policy, target=100)
    args = (data["resume"], data["jd"], data["evidence"], cfg, tmp_path / "db")
    paused = optimize(*args, control=lambda: "pause")
    assert paused["stop"] == "Paused"
    assert optimize(*args)["stop"] == "Paused"
    assert optimize(*args, resume=True)["best"]["internal_index"] == 100


def test_worker_failure_is_sanitized_and_can_be_resumed(tmp_path):
    def broken(*args, **kwargs):
        raise RuntimeError("PRIVATE-SYNTHETIC-ERROR")
    manager = JobManager(tmp_path, runner=broken)
    try:
        job_id = manager.create(payload())["job_id"]
        failed = wait(manager, job_id, {"failed"})
        assert "PRIVATE-SYNTHETIC-ERROR" not in json.dumps(failed)
        manager.runner = optimize
        manager.control(job_id, "resume")
        assert wait(manager, job_id, {"completed"})["progress"]["best_coverage"] == 100
    finally:
        manager.shutdown()


def test_partial_submission_failure_leaves_no_stale_worker_or_permit(tmp_path, monkeypatch):
    manager = JobManager(tmp_path)
    original_submit = manager.executor.submit
    pending = []

    def uncertain(function, *args):
        pending.append((function, args))
        raise RuntimeError("Synthetic submission failure")

    try:
        monkeypatch.setattr(manager.executor, "submit", uncertain)
        with pytest.raises(RuntimeError):
            manager.create(payload())
        assert manager.list() == []
        function, args = pending.pop()
        function(*args)
        monkeypatch.setattr(manager.executor, "submit", original_submit)
        job_id = manager.create(payload())["job_id"]
        assert wait(manager, job_id, {"completed"})["progress"]["best_coverage"] == 100
    finally:
        manager.shutdown()
