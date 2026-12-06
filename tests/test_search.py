from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from resumeforge.api import app
from resumeforge.cli import main
from resumeforge.optimizer import Config, metrics, optimize, verify
from resumeforge.provenance import bind_source

FACT = {
    "id": "one",
    "claim": "Used finite element analysis on a beam.",
    "scope": "Academic project",
    "source": "Synthetic notebook",
    "status": "DOCUMENT_SUPPORTED",
}


FACT["citation"] = bind_source(FACT["scope"], FACT["claim"])


@pytest.mark.parametrize(
    "jd,resume",
    [
        ("Creo or SolidWorks", "Used SolidWorks"),
        ("SEO", "search engine optimization"),
        ("GAAP", "generally accepted accounting principles"),
        ("EHR", "electronic health records"),
        ("Python or MATLAB", "MATLAB"),
    ],
)
def test_domains(jd, resume):
    assert metrics(resume, jd)["internal_index"] == 100


def test_search(tmp_path):
    args = ("Python", "Python; FEA; SQL", [FACT], Config(), tmp_path / "state")
    result = optimize(*args)
    assert result["baseline"]["internal_index"] == 33.33
    assert result["best"]["internal_index"] == 66.67
    assert result["stop"] == "Evidence-supported improvement ceiling"
    assert optimize(*args) == result
    assert not verify(
        result["text"].replace("Academic project", "Employer"),
        "Python",
        ["one"],
        [FACT],
    )
    assert not verify(result["text"] + " Saved 80%", "Python", ["one"], [FACT])
    with pytest.raises(ValueError):
        optimize("Changed", *args[1:])


@pytest.mark.parametrize(
    "status", ["EXPOSURE_ONLY", "TRAINING_INTEREST", "UNVERIFIED", "CONTRADICTED"]
)
def test_unsupported(status, tmp_path):
    result = optimize(
        "Original", "FEA", [dict(FACT, status=status)], Config(), tmp_path / "db"
    )
    assert not result["ids"]
    assert result["best"]["internal_index"] == 0


def test_stops(tmp_path):
    assert (
        optimize("SQL", "SQL", [], Config(), tmp_path / "a")["stop"]
        == "Internal target reached"
    )
    r = optimize(
        "Resume", "FEA; SQL", [FACT], Config(gain=80, patience=2), tmp_path / "b"
    )
    assert r["stop"] == "No meaningful improvement"
    assert len(r["history"]) == 1
    assert (
        optimize("Resume", "unknown", [], Config(), tmp_path / "c")["best"][
            "internal_index"
        ]
        is None
    )


def test_cli(tmp_path):
    base = Path(__file__).resolve().parents[1] / "examples"
    args = [
        "--resume",
        str(base / "resume.txt"),
        "--jd",
        str(base / "optimization-jd.txt"),
        "--evidence",
        str(base / "evidence.json"),
        "--output",
        str(tmp_path),
    ]
    for cmd in ("optimize", "resume-run", "verify"):
        main([cmd, *args])
    main(["rollback", *args, "--version", "0"])
    assert (tmp_path / "version-0.txt").read_bytes() == (
        base / "resume.txt"
    ).read_bytes()
    (tmp_path / "best.txt").write_text("Invented")
    with pytest.raises(SystemExit):
        main(["verify", *args])


def test_api():
    c = TestClient(app)
    assert c.get("/").status_code == 200
    data = {"resume": "Test", "jd": "FEA", "evidence": [FACT]}
    assert c.post("/optimize", json=data).json()["best"]["internal_index"] == 100
    assert (
        c.post(
            "/analyze", json=data, headers={"origin": "https://unrelated.invalid"}
        ).status_code
        == 403
    )
    assert c.post("/optimize", json=dict(data, evidence=[{}])).status_code == 422
