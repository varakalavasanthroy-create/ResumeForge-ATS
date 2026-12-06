import json
import subprocess
import sys

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from resumeforge.pdf_native import native_edit
from resumeforge.provenance import bind_source


def fixture(path, font="Courier", operator="Tj"):
    writer = PdfWriter()
    page = writer.add_blank_page(400, 300)
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({
            NameObject("/F1"): DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/" + font),
            }),
        }),
    })
    show = "(Used CFD.) Tj" if operator == "Tj" else "[(Used CFD.)] TJ"
    stream = DecodedStreamObject()
    stream.set_data(("BT /F1 12 Tf 1 0 0 1 30 240 Tm (Academic project) Tj ET\n"
                     "BT /F1 12 Tf 1 0 0 1 30 200 Tm " + show + " ET").encode())
    page[NameObject("/Contents")] = stream
    writer.write(path)


def fact():
    return {"id": "a", "scope": "Academic project", "claim": "Used FEA.",
            "status": "DOCUMENT_SUPPORTED", "source": "Synthetic record",
            "citation": bind_source("Academic project", "Used FEA.")}


@pytest.mark.parametrize("operator", ["Tj", "TJ"])
def test_native_edit_and_independent_checks(tmp_path, operator, monkeypatch):
    original_run = subprocess.run

    def diagnostic_run(args, **kwargs):
        result = original_run(args, **kwargs)
        if args[0] == "pdftotext":
            from pathlib import Path
            print("Synthetic extracted text", repr(Path(args[-1]).read_text()))
        return result

    monkeypatch.setattr(subprocess, "run", diagnostic_run)
    source, dest = tmp_path / "a.pdf", tmp_path / "b.pdf"
    fixture(source, operator=operator)
    original = source.read_bytes()
    report = native_edit(source, dest, "Used CFD.", fact())
    assert report["outside_region_pixels_changed"] == 0
    assert "Used FEA." in PdfReader(dest).pages[0].extract_text()
    assert source.read_bytes() == original
    with pytest.raises(ValueError):
        native_edit(source, dest, "Used CFD.", fact())


def test_pdf_cli(tmp_path):
    source, dest, evidence = tmp_path / "a.pdf", tmp_path / "b.pdf", tmp_path / "fact.json"
    fixture(source)
    evidence.write_text(json.dumps(fact()))
    result = subprocess.run([sys.executable, "-m", "resumeforge.pdf_native",
        "--source", str(source), "--output", str(dest), "--old", "Used CFD.",
        "--fact", str(evidence)], check=True, capture_output=True, text=True)
    assert json.loads(result.stdout)["independent_renderer"] == "pdftoppm"


def test_unsupported_font_fails_closed(tmp_path):
    source, dest = tmp_path / "a.pdf", tmp_path / "b.pdf"
    fixture(source, font="Helvetica")
    with pytest.raises(ValueError, match="Courier"):
        native_edit(source, dest, "Used CFD.", fact())
    assert not dest.exists()


def test_scope_mismatch_fails_closed(tmp_path):
    source, dest = tmp_path / "a.pdf", tmp_path / "b.pdf"
    fixture(source)
    item = fact()
    item["scope"] = "Employer"
    item["citation"] = bind_source("Employer", item["claim"])
    with pytest.raises(ValueError, match="scope"):
        native_edit(source, dest, "Used CFD.", item)
    assert not dest.exists()
