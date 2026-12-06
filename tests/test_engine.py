import json
from pathlib import Path

import pytest

from resumeforge.engine import audit, contains, digest, extract

EX = Path(__file__).resolve().parents[1] / "examples"


def example():
    return (
        extract(EX / "resume.txt"),
        extract(EX / "jd.txt"),
        json.loads((EX / "manifest.json").read_text()),
    )


def test_example():
    r = audit(*example())
    assert r["literal_weight_matched"] == 6
    assert r["evidence_supported_weight_matched"] == 5
    assert r["weight_denominator"] == 8
    assert r["eligibility_status_for_configured_gates"] == "fail"
    assert not r["external_scores"]


def test_alternatives_once():
    resume, jd, cfg = example()
    assert audit(resume + " Creo", jd, cfg)["evidence_supported_weight_matched"] == 5


def test_interest_not_skill():
    r = audit(*example())
    iso = next(x for x in r["requirements"] if x["id"] == "iso")
    assert iso["aliases_found"] and not iso["evidence_supported_match"]


def test_missing_evidence_note():
    resume, jd, cfg = example()
    cfg["requirements"][0]["evidence_note"] = ""
    with pytest.raises(ValueError):
        audit(resume, jd, cfg)


def test_jd_change():
    resume, jd, cfg = example()
    with pytest.raises(ValueError):
        audit(resume, jd.replace("SolidWorks or Creo", "CAD"), cfg)


def test_no_substring_match():
    assert not contains("detail", "AI")
    assert contains("Use ANSYS\nFluent", "ANSYS Fluent")


def test_empty_input():
    with pytest.raises(ValueError):
        audit("", "JD", {})


def test_no_gates_unknown():
    resume, jd, cfg = example()
    cfg["eligibility"] = []
    assert (
        audit(resume, jd, cfg)["eligibility_status_for_configured_gates"] == "unknown"
    )


def test_duplicate_requirements():
    resume, jd, cfg = example()
    cfg["requirements"].append(cfg["requirements"][0])
    with pytest.raises(ValueError):
        audit(resume, jd, cfg)


def test_hash_changes(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("A")
    h = digest(p)
    p.write_text("B")
    assert digest(p) != h


def test_docx_parsing(tmp_path):
    from docx import Document

    p = tmp_path / "jd.docx"
    d = Document()
    d.add_paragraph("Mechanical design")
    table = d.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "ANSYS"
    d.save(p)
    assert extract(p) == "Mechanical design\nANSYS"


def test_native_pdf_parsing(tmp_path):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    p = tmp_path / "resume.pdf"
    w = PdfWriter()
    page = w.add_blank_page(300, 300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 30 200 Td (Mechanical Design) Tj ET")
    page[NameObject("/Contents")] = stream
    w.write(p)
    assert "Mechanical Design" in extract(p)
