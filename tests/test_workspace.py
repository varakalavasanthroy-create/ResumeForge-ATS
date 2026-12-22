import hashlib
import json
import time
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from resumeforge.api import app
from resumeforge.workspace import LocalWorkspace


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("RESUMEFORGE_DATA_DIR", str(tmp_path / "jobs"))
    with TestClient(app) as value:
        yield value


def facts():
    return [{"id": "one", "scope": "Academic project", "claim": "Used FEA.",
             "status": "USER_CONFIRMED", "source": "Synthetic attestation"}]


def completed_job(client):
    payload = {"resume": "Synthetic candidate\nPython", "jd": "Python; FEA; SQL",
               "evidence": facts(), "config": {"policy": "multiobjective"}}
    result = client.post("/jobs", json=payload)
    assert result.status_code == 202
    job = result.json()["job_id"]
    for _ in range(500):
        status = client.get("/jobs/" + job).json()["status"]
        if status == "completed":
            return job
        assert status != "error"
        time.sleep(0.01)
    raise AssertionError("Synthetic job did not complete")


def test_profile_revision_and_factual_validation(client):
    assert client.get("/career/profile").json()["evidence"] == []
    response = client.post("/career/profile", json={"evidence": facts()})
    assert response.status_code == 200
    revision = response.json()["revision"]
    assert len(revision) == 64 and not response.json()["source_authenticity_verified"]
    assert client.post("/career/profile", json={"evidence": []}).status_code == 409
    invalid = facts()
    invalid[0]["status"] = "VERIFIED"
    response = client.post("/career/profile", json={
        "evidence": invalid, "expected_revision": revision,
    })
    assert response.status_code == 409
    assert client.get("/career/profile").json()["evidence"] == facts()
    assert client.post("/career/profile", json={"evidence": facts()}, headers={
        "Origin": "https://example.invalid"
    }).status_code == 403


def test_application_journal_and_unknown_denominators(client):
    hashes = {"resume_sha256": "a" * 64, "jd_sha256": "b" * 64}
    record = hashes | {"application_id": "synthetic-one", "employer": "Synthetic company",
                       "role": "Analyst", "applied": "2026-12-01", "outcome": "applied",
                       "cohort": "optimized"}
    assert client.post("/career/applications", json=record).status_code == 200
    first = client.get("/career").json()
    assert first["summary"]["analytics"]["overall"]["shortlist"]["known"] == 0
    record.update(outcome="shortlisted", shortlisted=True)
    client.post("/career/applications", json=record)
    data = client.get("/career").json()
    assert len(data["applications"]) == 1
    assert data["summary"]["analytics"]["overall"]["shortlist"]["observed_rate"] == 1
    assert not data["outcome_causality_verified"]
    assert data["summary"]["analytics"]["overall"]["interview"]["known"] == 0
    assert client.delete("/career").status_code == 204
    assert client.get("/career/profile").json()["evidence"] == []
    assert client.get("/career").json()["applications"] == []


def test_manual_receipt_is_bound_to_the_verified_selected_job(client):
    job = completed_job(client)
    hashes = client.get(f"/career/jobs/{job}/hashes").json()
    selected = client.get(f"/jobs/{job}/artifacts/resume").content
    assert hashes["resume_sha256"] == hashlib.sha256(selected).hexdigest()
    record = hashes | {"provider": "Jobstack AI", "label": "Job match", "score": 75,
                       "uploaded_filename": "synthetic.txt", "timestamp": "2026-12-01T10:00:00Z",
                       "status": "completed", "evidence_reference": "Synthetic manual receipt"}
    endpoint = f"/career/measurements/{job}?provider=jobstack"
    wrong = record | {"jd_sha256": "0" * 64}
    assert client.post(endpoint, json=wrong).status_code == 409
    result = client.post(endpoint, json=record)
    assert result.status_code == 200
    assert not result.json()["provider_receipt_authenticity_verified"]
    assert len(client.get("/career").json()["summary"]["measurements"]) == 1
    baseline = client.get(f"/career/jobs/{job}/hashes?version=baseline").json()
    assert baseline["resume_sha256"] != hashes["resume_sha256"]
    assert client.get("/career/providers").json()["live_providers"] == []
    assert client.get("/career/jobs/unknown/hashes").status_code == 404


def test_private_profile_integrity_and_bounded_revision_retention(tmp_path):
    import sqlite3
    import threading
    from types import SimpleNamespace

    manager = SimpleNamespace(root=tmp_path, lock=threading.RLock())
    workspace = LocalWorkspace(manager)
    revision = ""
    for number in range(25):
        record = facts()
        record[0]["claim"] = f"Used FEA in synthetic study {number}."
        revision = workspace.profile(record, revision)["revision"]
    with closing(sqlite3.connect(workspace.path)) as connection, connection:
        assert connection.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] == 20
        connection.execute("UPDATE profiles SET payload=? WHERE id=(SELECT MAX(id) FROM profiles)",
                           (json.dumps(facts()),))
    with pytest.raises(ValueError, match="integrity"):
        workspace.profile()
    workspace.delete()
    assert not workspace.path.exists()
