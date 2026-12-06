import pytest

from resumeforge.records import Application, Measurement, journal

BASE = {"resume_sha256": "1" * 64, "jd_sha256": "2" * 64}


def test_manual(tmp_path):
    m = Measurement(
        **BASE,
        provider="Synthetic mock",
        label="Mock match",
        score=70,
        uploaded_filename="demo.txt",
        timestamp="2026-01-01T10:00:00Z",
        status="completed",
        evidence_reference="Synthetic receipt",
        keywords_matched=7,
        keywords_total=10,
    )
    for _ in range(2):
        result = journal(tmp_path / "db", m)
    assert len(result["measurements"]) == 1
    for overrides in (
        {"status": "quota"},
        {"keywords_matched": 11},
        {"uploaded_filename": "../a"},
    ):
        with pytest.raises(ValueError):
            Measurement(**(m.model_dump() | overrides))


def test_application(tmp_path):
    a = Application(
        **BASE,
        employer="Synthetic Co",
        role="Analyst",
        applied="2026-01-01",
        outcome="applied",
    )
    assert journal(tmp_path / "db", a)["observed_shortlist_rate"] is None
    result = journal(
        tmp_path / "db",
        a.model_copy(update={"outcome": "shortlisted", "shortlisted": True}),
    )
    assert result["applications"] == 1 and result["observed_shortlist_rate"] == 1
