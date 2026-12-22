import json
import sqlite3
from contextlib import closing
from typing import ClassVar

import pytest
from test_multiobjective import config, facts

from resumeforge import semantic_search
from resumeforge.cli import main
from resumeforge.multiobjective import optimize_multi
from resumeforge.semantic_search import SemanticObjective


class Encoder:
    calls: ClassVar[list] = []
    drift = False

    def __init__(self, path):
        pass

    def encode(self, lines):
        self.calls.append(lines)
        return [[1, 0] if (s.startswith("Python") or "analysis" in s) != self.drift
                else [0, 1] for s in lines]


@pytest.fixture
def model(tmp_path, monkeypatch):
    root = tmp_path / "model"
    root.mkdir()
    (root / "config.json").write_text("{}")
    monkeypatch.setattr(semantic_search, "SentenceEmbeddings", Encoder)
    Encoder.calls.clear()
    return root


def run(model, ledger=None, weight=0.35, **kwargs):
    return optimize_multi("Resume", "Python required", facts() if ledger is None else ledger,
                          config(), model.parent / "db",
                          semantic=SemanticObjective(model, weight), **kwargs)


def test_weighted_selection_cache_and_restart(model):
    result = run(model)
    assert result["ids"] == ["long"]
    assert result["best"]["objectives"]["semantic"] == 100
    assert result["semantic"]["vector_count"] == 5
    assert result["best"]["internal_index"] == 100
    Encoder.calls.clear()
    assert run(model, resume=True) == result
    assert Encoder.calls == [["Python required"]]
    with pytest.raises(ValueError, match="configuration|policy"):
        run(model, weight=0.2)


def test_model_files_and_runtime_drift(model, monkeypatch):
    run(model)
    with monkeypatch.context() as patch:
        patch.setattr(Encoder, "drift", True)
        with pytest.raises(ValueError, match="drift"):
            run(model)
    (model / "config.json").write_text('{"revision": 2}')
    with pytest.raises(ValueError, match="model"):
        run(model)


@pytest.mark.parametrize("target", ["vectors", "snapshot"])
def test_changed_vector_or_comparison(model, target):
    run(model)
    with closing(sqlite3.connect(model.parent / "db")) as db, db:
        if target == "vectors":
            db.execute("update vectors set checksum='changed'")
        else:
            state = json.loads(db.execute("select state from snapshot").fetchone()[0])
            state["history"][0]["objectives"]["semantic"] = -1
            db.execute("update snapshot set state=?", (json.dumps(state),))
    with pytest.raises(ValueError, match="vectors|comparison"):
        run(model)


def test_cannot_pay_for_unsupported_skills_or_score_regression(model):
    ledger = facts()
    ledger[1]["status"] = "EXPOSURE_ONLY"
    ledger[2]["claim"] = "Did analysis."
    result = run(model, ledger, weight=0.9)
    assert result["ids"] == ["short"]
    assert "Used Python for analysis " not in str(Encoder.calls)
    assert any(h["objectives"]["semantic"] == 100 and not h["improvement"]
               for h in result["history"])


def test_pause_restart_and_bounds(model):
    paused = run(model, control=lambda: "pause")
    assert paused["stop"] == "Paused"
    assert run(model, resume=True)["ids"] == ["long"]
    for weight in (0, 1, -0.2, float("nan"), None):
        with pytest.raises(ValueError, match="weight"):
            run(model, weight=weight)
    with pytest.raises(ValueError, match="2000"):
        run(model, [{**facts()[0], "claim": "x" * 2001}])


def test_cli_text_only_and_replay(model, tmp_path):
    for file, value in (("cv.txt", "Resume"), ("jd.txt", "Python"),
                        ("e.json", json.dumps(facts()))):
        (tmp_path / file).write_text(value)
    args = ["--resume", str(tmp_path / "cv.txt"), "--jd", str(tmp_path / "jd.txt"),
            "--evidence", str(tmp_path / "e.json"), "--output", str(tmp_path / "out"),
            "--semantic-model", str(model), "--semantic-weight", "0.35"]
    with pytest.raises(SystemExit):
        main(["optimize", *args])
    for action in ("optimize", "verify", "resume-run"):
        main([action, *args, "--policy", "multiobjective"])
    assert "for analysis" in (tmp_path / "out/best.txt").read_text()


def test_repeated_input_still_obeys_work_limit(model):
    with pytest.raises(ValueError, match="128 lines"):
        optimize_multi("Resume", "Python\n" * 128, [], config(), model.parent / "bounded",
                       semantic=SemanticObjective(model, 0.2))
    assert Encoder.calls == []
