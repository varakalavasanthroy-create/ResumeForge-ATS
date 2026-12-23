import json

import pytest
from test_provenance import fact

from resumeforge.cli import main
from resumeforge.preparation import materials
from resumeforge.provenance import bind_source


def test_scoped_draft_and_gap_only_roadmap():
    x = {**fact(), "claim": "Used Python for simulations only.",
         "citation": bind_source("Academic project", "Used Python for simulations only.")}
    y = {"id": "b", "claim": "No SQL experience.", "source": "Synthetic",
         "scope": "Docker group", "status": "USER_CONFIRMED"}
    z = {**y, "id": "c", "status": "EXPOSURE_ONLY", "claim": "Used SQL."}
    result = materials("Python; SQL; Docker", [x, y, z])
    assert "Academic project — Used Python for simulations only." in result["cover_letter_draft"]
    assert "Docker" not in result["cover_letter_draft"]
    assert [q["id"] for q in result["interview_questions"]] == ["beam"]
    assert [r["topic"] for r in result["study_roadmap"]] == ["SQL", "Docker"]
    assert result["review_required"] and result["external_transmissions"] == 0


def test_no_positive_claim_no_letter_and_tampering_rejected():
    assert materials("SQL", [fact()])["cover_letter_draft"] is None
    with pytest.raises(ValueError):
        materials("SQL", [{**fact(), "claim": "Used SQL."}])


def test_write_once_cli(tmp_path):
    ledger, jd, out = (tmp_path / name for name in ("facts.json", "jd.txt", "out.json"))
    ledger.write_text(json.dumps([fact()]))
    jd.write_text("SQL")
    args = ["prepare", "--jd", str(jd), "--evidence", str(ledger), "--output", str(out)]
    with pytest.raises(SystemExit):
        main([*args, "--require-sources"])
    main(args)
    assert json.loads(out.read_text())["study_roadmap"][0]["topic"] == "SQL"
    with pytest.raises(SystemExit):
        main(args)


def test_interview_question_uses_supported_alternative():
    claim = {"id": "lab", "scope": "Lab", "source": "Synthetic",
             "claim": "Used Docker for machine learning.", "status": "USER_CONFIRMED"}
    result = materials("AWS or Docker; machine learning", [claim])
    assert "Docker" in result["interview_questions"][0]["question"]
    assert "AWS" not in result["interview_questions"][0]["question"]
    assert result["study_roadmap"] == []
