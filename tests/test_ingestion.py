import hashlib
import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from resumeforge.api import app
from resumeforge.ingestion import extract_bytes, parser_slot


def document(suffix):
    if suffix == ".txt":
        return b"Synthetic candidate\nUsed Python."
    if suffix == ".docx":
        from docx import Document

        stream = io.BytesIO()
        doc = Document()
        doc.add_paragraph("Synthetic candidate")
        doc.add_paragraph("Used Python.")
        doc.save(stream)
        return stream.getvalue()
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer, target = PdfWriter(), io.BytesIO()
    page = writer.add_blank_page(400, 300)
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({
            NameObject("/F1"): DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Courier"),
            })
        })
    })
    text = DecodedStreamObject()
    text.set_data(b"BT /F1 12 Tf 1 0 0 1 30 200 Tm (Used Python.) Tj ET")
    page.replace_contents(text)
    writer.write(target)
    return target.getvalue()


@pytest.mark.parametrize("suffix", [".txt", ".pdf", ".docx"])
def test_real_bounded_worker_and_source_hash(suffix):
    data = document(suffix)
    report = extract_bytes(data, "synthetic" + suffix)
    assert "Used Python." in report["text"]
    assert report["input_sha256"] == hashlib.sha256(data).hexdigest()
    assert not report["layout_preservation_verified"]
    assert report["external_transmissions"] == 0


@pytest.mark.parametrize("name", ["../r.txt", "C:\\r.txt", "r.exe", "r.tex", "r\n.txt"])
def test_filename_and_unsupported_formats(name):
    with pytest.raises(ValueError):
        extract_bytes(b"Synthetic text", name)


def test_archive_expansion_and_invalid_signatures_fail_closed():
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b" " * 20_000_001)
    with pytest.raises(ValueError):
        extract_bytes(data.getvalue(), "synthetic.docx")
    for suffix in (".pdf", ".docx"):
        with pytest.raises(ValueError):
            extract_bytes(b"Not a document", "synthetic" + suffix)


def test_parser_capacity_and_timeout_release(monkeypatch):
    import subprocess

    with parser_slot, pytest.raises(BlockingIOError):
        extract_bytes(b"Synthetic", "synthetic.txt")
    with monkeypatch.context() as patch:
        def timeout(*args, **kwargs):
            raise subprocess.TimeoutExpired("synthetic-worker", 12)
        patch.setattr("resumeforge.ingestion.subprocess.run", timeout)
        with pytest.raises(ValueError, match="time budget"):
            extract_bytes(b"Synthetic", "synthetic.txt")
    assert extract_bytes(b"Synthetic", "synthetic.txt")["text"] == "Synthetic"


def test_local_upload_api_limits_origin_and_private_error_sanitization():
    with TestClient(app) as client:
        response = client.post("/extract?filename=synthetic.txt", content=b"Synthetic Python")
        assert response.status_code == 200
        assert response.json()["text"] == "Synthetic Python"
        assert response.headers["cache-control"] == "no-store"
        assert client.post("/extract?filename=../r.txt", content=b"secret-synthetic-marker").status_code == 422
        invalid = client.post("/extract", content=b"secret-synthetic-marker")
        assert invalid.status_code == 422 and "secret-synthetic-marker" not in invalid.text
        assert client.post("/extract?filename=r.txt", content=b" ", headers={
            "Origin": "https://example.invalid"
        }).status_code == 403
        assert client.post("/extract?filename=r.txt", content=b"x" * 5_000_001).status_code == 413
        assert client.post("/extract?filename=r.txt", content=b"Large", headers={
            "Content-Length": "1"
        }).status_code == 400
