import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from resumeforge.api import app
from resumeforge.cli import main
from resumeforge.multiobjective import frontier
from resumeforge.optimizer import Config, optimize
from resumeforge.progress import read_progress


def facts():
    return [
        {"id": "short", "scope": "Academic project", "claim": "Used Python.",
         "source": "Synthetic attestation", "status": "USER_CONFIRMED"},
        {"id": "long", "scope": "Academic project", "claim": "Used Python " + "for analysis " * 40,
         "source": "Synthetic attestation", "status": "USER_CONFIRMED"},
        {"id": "sql", "scope": "Academic project", "claim": "Used SQL.",
         "source": "Synthetic attestation", "status": "USER_CONFIRMED"},
    ]


def config(**kwargs):
    return Config(**({"policy": "multiobjective", "target": 100, "variants": 5} | kwargs))


def test_shorter_supported_candidate_wins_and_resume_is_identical(tmp_path):
    args = ("Resume", "Python required", facts()[:2], config(), tmp_path / "db")
    result = optimize(*args)
    assert result["ids"] == ["short"]
    assert result["best"]["internal_index"] == 100
    assert result["best"]["optimization_index"] < 100
    assert result["stop"] == "Evidence-supported improvement ceiling"
    assert result["best"]["external_target_verified"] is False
    assert optimize(*args) == result
    assert len(result["seen"]) == len(set(result["seen"]))
    assert all(r["gate_passed"] for r in result["history"])


def test_coverage_always_retained_as_separate_metric(tmp_path):
    r = optimize("Resume", "Python; SQL", facts(), config(), tmp_path / "db")
    assert r["best"]["internal_index"] == 100
    assert r["best"]["optimization_index"] != r["best"]["internal_index"]
    assert "sql" in r["ids"]
    assert r["best"]["optimization_index_label"] == "Weighted internal heuristic"
    assert r["evaluations"] <= config().max_evaluations


def test_pareto_tracking_and_deterministic_deduplication():
    def item(sha, values):
        return {"sha256": sha, "objectives": dict(zip(
            ("coverage", "readability", "brevity"), values, strict=True))}
    a, b, c = item("a", (50, 100, 100)), item("b", (100, 90, 80)), item("c", (20, 80, 70))
    assert frontier([b, c, a, b]) == [a, b]


@pytest.mark.parametrize("limit,reason", [
    ({"max_evaluations": 1}, "Evaluation budget reached"),
    ({"rounds": 1, "variants": 1}, "Round limit"),
    ({"gain": 100, "patience": 1}, "No meaningful improvement"),
])
def test_bounded_stops(tmp_path, limit, reason):
    r = optimize("Resume", "Python; SQL", facts(), config(**limit), tmp_path / "db")
    assert r["stop"] == reason
    assert r["evaluations"] <= config(**limit).max_evaluations


def test_factual_gate_precedes_any_search(tmp_path):
    ledger = facts()
    ledger[0]["status"] = "DOCUMENT_SUPPORTED"
    with pytest.raises(TypeError, match="citation"):
        optimize("Resume", "Python", ledger, config(), tmp_path / "db")
    assert not (tmp_path / "db").exists()


def test_exposure_does_not_supply_candidate(tmp_path):
    ledger = facts()
    for row in ledger:
        row["status"] = "EXPOSURE_ONLY"
    r = optimize("Resume", "Python", ledger, config(), tmp_path / "db")
    assert r["ids"] == []
    assert r["best"]["internal_index"] == 0


def test_target_and_strict_stop(tmp_path):
    r = optimize("Python", "Python", [], config(), tmp_path / "a")
    assert r["stop"] == "Configured internal multi-objective target reached"
    r = optimize("Resume", "Python", facts(), config(), tmp_path / "b", strict=True)
    assert r["text"] == "Resume"
    assert r["stop"].startswith("Strict preservation")


def test_invalid_weights_and_types():
    for kwargs in ({"coverage_weight": 2}, {"rounds": 1.5},
                   {"beam_width": 0}, {"readability_weight": float("nan")}):
        with pytest.raises((ValueError, TypeError)):
            config(**kwargs)


def test_legacy_checkpoint_identity_is_preserved(tmp_path):
    original, jd, ledger = "Resume", "Python", facts()
    baseline = optimize(original, jd, ledger, Config(), tmp_path / "legacy")
    legacy_fields = {k: v for k, v in asdict(Config()).items()
                     if k in {"target", "rounds", "variants", "patience", "gain", "seconds", "seed", "cost"}}
    expected = hashlib.sha256(json.dumps(
        [original, jd, ledger, legacy_fields, None, False], sort_keys=True).encode()).hexdigest()
    assert baseline["identity"] == expected
    assert optimize(original, jd, ledger, Config(), tmp_path / "legacy") == baseline
    with pytest.raises(ValueError, match="Checkpoint"):
        optimize(original, jd, ledger, config(), tmp_path / "legacy")


def test_recovery_from_unfinished_round_boundary(tmp_path):
    args = ("Resume", "Python; SQL", facts(), config(), tmp_path / "db")
    complete = optimize(*args)
    with closing(sqlite3.connect(tmp_path / "db")) as conn, conn:
        state = json.loads(conn.execute("SELECT state FROM snapshot").fetchone()[0])
        state["stop"] = None
        conn.execute("UPDATE snapshot SET state=?", (json.dumps(state),))
    recovered = optimize(*args)
    assert recovered["ids"] == complete["ids"]
    assert recovered["best"] == complete["best"]


def test_checkpoint_candidate_tampering_rejected(tmp_path):
    args = ("Resume", "Python", facts(), config(), tmp_path / "db")
    optimize(*args)
    with closing(sqlite3.connect(tmp_path / "db")) as conn, conn:
        state = json.loads(conn.execute("SELECT state FROM snapshot").fetchone()[0])
        state["selected"]["optimization_index"] = 999
        conn.execute("UPDATE snapshot SET state=?", (json.dumps(state),))
    with pytest.raises(ValueError, match="verification"):
        optimize(*args)


def test_multiobjective_cli(tmp_path):
    examples = Path(__file__).resolve().parents[1] / "examples"
    args = ["--resume", str(examples / "resume.txt"),
            "--jd", str(examples / "optimization-jd.txt"),
            "--evidence", str(examples / "evidence.json"), "--output", str(tmp_path),
            "--policy", "multiobjective", "--max-evaluations", "10",
            "--coverage-weight", "0.8", "--readability-weight", "0.1", "--brevity-weight", "0.1"]
    for command in ("optimize", "resume-run", "verify"):
        main([command, *args])
    report = json.loads((tmp_path / "report.json").read_text())
    assert report["policy"] == "multiobjective"
    assert report["best"]["internal_index"] == 66.67


def test_time_budget_is_recorded(tmp_path, monkeypatch):
    clock = iter([0.0, 1.0, 2.0])
    monkeypatch.setattr("resumeforge.multiobjective.time.monotonic", lambda: next(clock))
    result = optimize("Resume", "Python", facts(), config(seconds=0.1), tmp_path / "db")
    assert result["stop"] == "Time limit"
    assert result["elapsed"] >= 0.1
    assert result["ids"] == []


def test_seed_reproduces_history_and_pareto_front(tmp_path):
    first = optimize("Resume", "Python; SQL", facts(), config(variants=1), tmp_path / "a")
    second = optimize("Resume", "Python; SQL", list(reversed(facts())),
                      config(variants=1), tmp_path / "b")
    assert first["history"] == second["history"]
    assert first["pareto"] == second["pareto"]
    assert first["best"] == second["best"]


def test_multiobjective_api_entry_point():
    response = TestClient(app).post("/optimize", json={
        "resume": "Resume", "jd": "Python", "evidence": facts(),
        "config": {"policy": "multiobjective", "max_evaluations": 5},
    })
    assert response.status_code == 200
    assert response.json()["policy"] == "multiobjective"
    assert response.json()["evaluations"] <= 5


def test_progress_summary_has_no_resume_or_claim_text(tmp_path, capsys):
    db = tmp_path / "snapshot with spaces"
    result = optimize("Private synthetic original", "Python", facts(), config(), db)
    summary = read_progress(db)
    assert summary["target"] == 100
    assert summary["status"] == "completed"
    assert summary["candidates"] == len(result["history"])
    assert summary["best_optimization_index"] == result["best"]["optimization_index"]
    assert "Private synthetic original" not in json.dumps(summary)
    assert "Academic project" not in json.dumps(summary)
    main(["progress", "--checkpoint", str(db)])
    assert json.loads(capsys.readouterr().out) == summary


def test_progress_missing_database_is_never_created(tmp_path):
    db = tmp_path / "missing"
    with pytest.raises(ValueError, match="checkpoint"):
        read_progress(db)
    assert not db.exists()


def test_legacy_progress_keeps_missing_limits_unknown(tmp_path):
    optimize("Resume", "Python", facts(), Config(), tmp_path / "db")
    result = read_progress(tmp_path / "db")
    assert result["policy"] == "coverage"
    assert result["target"] is None
    assert result["best_optimization_index"] == 100
