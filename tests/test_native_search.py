import json
import sqlite3
from contextlib import closing

import pytest
from test_pdf_native import fact, multi_fixture

from resumeforge import native_search
from resumeforge.cli import main


@pytest.fixture
def run(tmp_path):
    src, jd, facts = (tmp_path / filename for filename in ("cv.pdf", "jd.txt", "facts.json"))
    multi_fixture(src)
    jd.write_text("FEA required.")
    facts.write_text(json.dumps([{**fact(), "replaces": "Used CFD."}]))
    return ["--resume", str(src), "--jd", str(jd), "--evidence", str(facts),
            "--output", str(tmp_path / "run"), "--preserve-layout", "native"]


def test_replay_and_rollback(run, tmp_path):
    out = tmp_path / "run"
    main(["optimize", *run])
    result = json.loads((out / "report.json").read_text())
    assert result["best"]["internal_index"] == 100
    assert result["history"][0]["verification"]["verified_render_pages"] == 3
    assert result["history"][0]["verification"]["edited_page"] == 2
    main(["verify", *run])
    main(["resume-run", *run])
    for n in ("0", "1"):
        main(["rollback", *run, "--version", n])
    assert (out / "version-0.pdf").read_bytes() == (tmp_path / "cv.pdf").read_bytes()
    assert (out / "version-1.pdf").read_bytes() == (out / "best.pdf").read_bytes()
    with pytest.raises(SystemExit):
        main(["rollback", *run, "--version", "2"])
    with pytest.raises(SystemExit):
        main(["resume-run", *run, "--seed", "29"])
    (out / "best.pdf").write_bytes(b"tampered")
    with pytest.raises(SystemExit):
        main(["verify", *run])


def test_crash_and_mutated_checkpoint(run, tmp_path, monkeypatch):
    out = tmp_path / "run"
    def crash(*args):
        raise ValueError("simulate independent verification failure")
    with monkeypatch.context() as m:
        m.setattr(native_search, "native_edit", crash)
        with pytest.raises(SystemExit):
            main(["optimize", *run])
    assert not (out / "best.pdf").exists()
    main(["resume-run", *run])
    with closing(sqlite3.connect(out / "checkpoint.sqlite")) as db, db:
        state = json.loads(db.execute("select state from snapshot").fetchone()[0])
        state["history"][0]["verification"]["edited_page"] = 4
        db.execute("update snapshot set state=?", (json.dumps(state),))
    with pytest.raises(SystemExit):
        main(["verify", *run])


@pytest.mark.parametrize("jd", ["CFD; FEA; FEA", "Leadership", "unlisted"])
def test_preserve_covered_requirements(run, tmp_path, jd):
    (tmp_path / "jd.txt").write_text(jd)
    main(["optimize", *run])
    main(["verify", *run])
    assert (tmp_path / "run/best.pdf").read_bytes() == (tmp_path / "cv.pdf").read_bytes()


@pytest.mark.parametrize("changes", [{"replaces": ""}, {"replaces": "Old line."},
                                      {"status": "USER_CONFIRMED"}])
def test_explicit_change_required(run, tmp_path, changes):
    (tmp_path / "facts.json").write_text(json.dumps([{**fact(), "replaces": "Used CFD.", **changes}]))
    with pytest.raises(SystemExit):
        main(["optimize", *run])
    assert not (tmp_path / "run/best.pdf").exists()
