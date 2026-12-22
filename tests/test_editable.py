import base64
import io

import pytest
from docx import Document
from fastapi.testclient import TestClient
from test_pdf_native import fact, fixture

from resumeforge.api import app
from resumeforge.editable import edit
from resumeforge.provenance import bind_source

TEX = b"""\\documentclass{article}
\\begin{document}
\\section*{Academic project}
Used CFD.
\\end{document}
"""


def word(split=False, duplicate=False):
    d = Document()
    d.add_heading("Academic project", 1)
    p = d.add_paragraph()
    if split:
        p.add_run("Used ")
        p.add_run("CFD.")
    else:
        p.add_run("Used CFD.").bold = True
    if duplicate:
        d.add_paragraph("Used CFD.")
    data = io.BytesIO()
    d.save(data)
    return data.getvalue()


def test_keeps_docx_run_and_paragraph_style():
    content = word()
    result = edit(content, ".docx", "Used CFD.", fact())
    output = Document(io.BytesIO(base64.b64decode(result["content"])))
    assert output.paragraphs[0].style.name == "Heading 1"
    assert output.paragraphs[1].runs[0].bold
    assert output.paragraphs[1].text == "Used FEA."
    assert not result["receipt"]["layout_preservation_verified"]


@pytest.mark.parametrize("source", [word(split=True), word(duplicate=True)])
def test_ambiguous_docx_rejected(source):
    with pytest.raises(ValueError):
        edit(source, ".docx", "Used CFD.", fact())


def test_tex_special_characters_and_line_endings():
    new = "Used FEA & reduced error by 10%."
    f = {**fact(), "claim": new, "citation": bind_source("Academic project", new)}
    data = TEX.replace(b"\n", b"\r\n")
    result = edit(data, ".tex", "Used CFD.", f)
    assert base64.b64decode(result["content"]) == data.replace(
        b"Used CFD.", rb"Used FEA \& reduced error by 10\%.")


@pytest.mark.parametrize("data", [b"Used CFD.", TEX.replace(b"Academic", b"Company"),
    TEX.replace(b"Used", b"%Used"), TEX.replace(b"Used", rb"\input{other} Used")])
def test_reject_missing_or_complex_source(data):
    with pytest.raises(ValueError):
        edit(data, ".tex", "Used CFD.", fact())


@pytest.mark.parametrize("suffix", [".pdf", ".docx", ".tex"])
def test_verified_edit_api(tmp_path, suffix):
    path = tmp_path / "cv.pdf"
    fixture(path)
    data = {".pdf": path.read_bytes(), ".docx": word(), ".tex": TEX}[suffix]
    with TestClient(app) as client:
        payload = {"content": base64.b64encode(data).decode(), "suffix": suffix,
                   "old": "Used CFD.", "fact": fact()}
        result = client.post("/documents/edit", json=payload)
        assert result.status_code == 200
        assert result.headers["cache-control"] == "no-store"
        body = result.json()
        assert "+Used FEA." in body["diff"] and "-Used CFD." in body["diff"]
        if suffix == ".pdf":
            assert body["receipt"]["verified_render_pages"] == 1
            a, b = body["previews"][0]
            assert a != b and base64.b64decode(a).startswith(b"\x89PNG")
        else:
            assert body["previews"] == []
        payload["fact"]["status"] = "USER_CONFIRMED"
        rejected = client.post("/documents/edit", json=payload)
        assert rejected.status_code == 422 and "Used CFD." not in rejected.text
