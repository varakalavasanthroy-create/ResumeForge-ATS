import hashlib
import json

import pytest

from resumeforge.checkers import ManualAdapter, catalogue, compare, main


def receipt(**updates):
    result = {
        "provider": "Jobstack AI", "label": "Job match", "score": 72,
        "resume_sha256": hashlib.sha256(b"Synthetic resume").hexdigest(),
        "jd_sha256": hashlib.sha256(b"Complete synthetic JD\n").hexdigest(),
        "uploaded_filename": "synthetic.txt", "timestamp": "2026-12-01T10:00:00Z",
        "status": "completed", "evidence_reference": "Synthetic mock receipt",
        "keywords_matched": 6, "keywords_total": 9,
    }
    return result | updates


def test_manual_exact_file_binding_and_no_live_interface():
    adapter = ManualAdapter("jobstack")
    record = adapter.import_record(receipt(), b"Synthetic resume", b"Complete synthetic JD\n")
    assert record.score == 72
    for resume, jd in ((b"Changed", b"Complete synthetic JD\n"),
                       (b"Synthetic resume", b"Complete synthetic JD")):
        with pytest.raises(ValueError, match="hashes"):
            adapter.import_record(receipt(), resume, jd)
    with pytest.raises(ValueError, match="provider"):
        ManualAdapter("enhancv").import_record(
            receipt(), b"Synthetic resume", b"Complete synthetic JD\n"
        )
    with pytest.raises(NotImplementedError):
        adapter.measure(b"Synthetic resume", b"JD", consent=True)
    assert catalogue()["live_providers"] == []


def test_provider_labels_and_denominators_stay_separate():
    different_provider = receipt(provider="Enhancv", score=91, keywords_matched=4, keywords_total=4)
    result = compare(receipt(), different_provider)
    assert result["score_delta"] is None
    assert result["before"]["keywords_total"] == 9
    assert result["after"]["keywords_total"] == 4
    assert not result["provider_receipt_authenticity_verified"]
    assert not result["employer_ats_score_verified"]
    result = compare(receipt(), receipt(score=80, keywords_matched=7))
    assert result["score_delta"] == 8 and result["keyword_delta"] == 1
    result = compare(receipt(), receipt(score=80, keywords_matched=7, keywords_total=10))
    assert result["score_delta"] == 8 and result["keyword_delta"] is None


@pytest.mark.parametrize("updates", [
    {"label": "Resume quality"}, {"jd_sha256": "a" * 64},
    {"status": "quota", "score": None}, {"status": "error", "score": None},
])
def test_incompatible_or_failed_measurements_cannot_claim_score_improvement(updates):
    result = compare(receipt(), receipt(**updates))
    assert not result["comparable_scores"]
    assert result["score_delta"] is None and result["reasons"]


def test_checker_cli_import_uses_the_exact_original_bytes(tmp_path, monkeypatch, capsys):
    resume, jd, record, db = (tmp_path / name for name in ("r.txt", "j.txt", "m.json", "db"))
    resume.write_bytes(b"Synthetic resume")
    jd.write_bytes(b"Complete synthetic JD\n")
    record.write_text(json.dumps(receipt()))
    monkeypatch.setattr("sys.argv", [
        "checkers", "import", "--provider", "jobstack", "--record", str(record),
        "--resume", str(resume), "--jd", str(jd), "--db", str(db),
    ])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["measurements"][0]["score"] == 72
    assert result["measurement_method"] == "user_reported_manual"
