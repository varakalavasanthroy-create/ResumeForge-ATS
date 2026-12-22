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
    page.replace_contents(stream)
    writer.write(path)


def fact():
    return {"id": "a", "scope": "Academic project", "claim": "Used FEA.",
            "status": "DOCUMENT_SUPPORTED", "source": "Synthetic record",
            "citation": bind_source("Academic project", "Used FEA.")}


@pytest.mark.parametrize("operator", ["Tj", "TJ"])
def test_native_edit_and_independent_checks(tmp_path, operator):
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


def multi_fixture(path, font="Courier", count=3, target=1, heading_x=30, heading_y=240):
    writer = PdfWriter()
    for number in range(count):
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
        heading = "Academic project" if number == target else f"Section {number}"
        claim = "Used CFD." if number == target else "Used SQL."
        stream = DecodedStreamObject()
        stream.set_data((
            f"BT /F1 12 Tf 1 0 0 1 {heading_x} {heading_y} Tm ({heading}) Tj ET\n"
            f"BT /F1 12 Tf 1 0 0 1 30 200 Tm ({claim}) Tj ET"
        ).encode())
        page.replace_contents(stream)
    writer.write(path)


@pytest.mark.parametrize("font,target", [
    ("Courier", 0), ("Courier-Bold", 1),
    ("Courier-Oblique", 3), ("Courier-BoldOblique", 4),
])
def test_all_pages_and_courier_variants(tmp_path, font, target):
    source, dest = tmp_path / "a.pdf", tmp_path / "b.pdf"
    multi_fixture(source, font, count=5, target=target)
    before = PdfReader(source)
    result = native_edit(source, dest, "Used CFD.", fact())
    after = PdfReader(dest)
    assert result["verified_render_pages"] == 5
    assert result["edited_page"] == target + 1
    assert len(after.pages) == len(before.pages) == 5
    assert result["input_sha256"] != result["output_sha256"]
    for number, page in enumerate(after.pages):
        expected = before.pages[number].extract_text()
        if number == target:
            expected = expected.replace("Used CFD.", "Used FEA.")
        assert page.extract_text() == expected


@pytest.mark.parametrize("x,y", [(130, 240), (30, 290), (30, 160)])
def test_scope_spatial_mismatch_or_reading_order_rejected(tmp_path, x, y):
    source, dest = tmp_path / "a.pdf", tmp_path / "b.pdf"
    multi_fixture(source, heading_x=x, heading_y=y)
    with pytest.raises(ValueError):
        native_edit(source, dest, "Used CFD.", fact())
    assert not dest.exists()


def test_page_budget_and_unsupported_other_page(tmp_path):
    source, dest = tmp_path / "a.pdf", tmp_path / "b.pdf"
    multi_fixture(source, count=6)
    with pytest.raises(ValueError, match="five pages"):
        native_edit(source, dest, "Used CFD.", fact())
    multi_fixture(source)
    writer = PdfWriter(clone_from=source)
    stream = DecodedStreamObject()
    stream.set_data(b"q Q")
    writer.pages[2].replace_contents(stream)
    writer.write(source)
    with pytest.raises(ValueError, match="sequence"):
        native_edit(source, dest, "Used CFD.", fact())
    assert not dest.exists()


@pytest.mark.parametrize("fault", ["pixels", "extraction"])
def test_independent_verification_failure_leaves_no_output(tmp_path, monkeypatch, fault):
    from pathlib import Path

    import resumeforge.pdf_native as module

    source, dest = tmp_path / "a.pdf", tmp_path / "b.pdf"
    multi_fixture(source)
    actual = subprocess.run

    def altered(args, **kwargs):
        result = actual(args, **kwargs)
        if fault == "pixels" and args[0] == "pdftoppm" and args[-1].endswith("after"):
            path = Path(args[-1] + ".ppm")
            with path.open("r+b") as image:
                for _ in range(3):
                    image.readline()
                image.write(bytes(3))
        if fault == "extraction" and args[0] == "pdftotext" and args[-1].endswith("after.txt"):
            Path(args[-1]).write_text("Unapproved extraction")
        return result

    monkeypatch.setattr(module.subprocess, "run", altered)
    with pytest.raises(ValueError, match="Pixels|extraction"):
        native_edit(source, dest, "Used CFD.", fact())
    assert not dest.exists()


@pytest.mark.parametrize("fault", [
    "rotation", "annotation", "origin", "crop", "resources", "embedded_font",
    "encoding", "subset", "matrix", "font_size", "glyph", "kerning", "overlap",
    "missing_font", "hidden_text", "clipping", "page_budget", "root_action",
])
def test_unsupported_pdf_features_never_create_a_revised_file(tmp_path, fault):
    from pypdf.generic import ArrayObject, NumberObject, RectangleObject

    source, dest = tmp_path / "a.pdf", tmp_path / "b.pdf"
    fixture(source)
    writer = PdfWriter(clone_from=source)
    page = writer.pages[0]
    fonts = page["/Resources"]["/Font"]["/F1"]
    if fault == "rotation":
        page[NameObject("/Rotate")] = NumberObject(90)
    elif fault == "annotation":
        page[NameObject("/Annots")] = ArrayObject([])
    elif fault == "origin":
        page.mediabox = RectangleObject([10, 0, 410, 300])
    elif fault == "crop":
        page.cropbox = RectangleObject([0, 0, 390, 300])
    elif fault == "resources":
        page["/Resources"][NameObject("/XObject")] = DictionaryObject()
    elif fault == "embedded_font":
        fonts[NameObject("/FontDescriptor")] = DictionaryObject()
    elif fault == "encoding":
        fonts[NameObject("/Encoding")] = NameObject("/CustomEncoding")
    elif fault == "subset":
        fonts[NameObject("/BaseFont")] = NameObject("/ABCDEF+Courier")
    elif fault == "page_budget":
        page.mediabox = RectangleObject([0, 0, 2001, 300])
    elif fault == "root_action":
        writer.root_object[NameObject("/OpenAction")] = DictionaryObject()
    else:
        raw = page.get_contents().get_data()
        changes = {
            "matrix": (b"1 0 0 1 30 200", b"2 0 0 1 30 200"),
            "font_size": (b"/F1 12 Tf", b"/F1 30 Tf"),
            "glyph": (b"Used CFD.", b"Used\tCFD."),
            "kerning": (b"(Used CFD.) Tj", b"[(Used ) 20 (CFD.)] TJ"),
            "overlap": (b"30 200 Tm", b"30 230 Tm"),
            "missing_font": (b"/F1 12 Tf", b"/F2 12 Tf"),
            "hidden_text": (b"(Used CFD.) Tj", b"3 Tr (Used CFD.) Tj"),
            "clipping": (b"30 200 Tm", b"390 200 Tm"),
        }
        old, new = changes[fault]
        stream = DecodedStreamObject()
        stream.set_data(raw.replace(old, new))
        page.replace_contents(stream)
    writer.write(source)
    with pytest.raises(ValueError):
        native_edit(source, dest, "Used CFD.", fact())
    assert not dest.exists()


@pytest.mark.parametrize("fault", ["geometry", "font_resource", "untouched_text"])
def test_independent_structural_guard_rejects_unapproved_writer_changes(tmp_path, monkeypatch, fault):
    from pypdf.generic import RectangleObject

    source, dest = tmp_path / "a.pdf", tmp_path / "b.pdf"
    multi_fixture(source)
    actual = PdfWriter.write

    def altered(writer, stream):
        page = writer.pages[2]
        if fault == "geometry":
            page.mediabox = RectangleObject([0, 0, 399, 300])
        elif fault == "font_resource":
            page["/Resources"]["/Font"]["/F1"][NameObject("/BaseFont")] = NameObject("/Courier-Bold")
        else:
            contents = DecodedStreamObject()
            contents.set_data(page.get_contents().get_data().replace(b"Used SQL.", b"Used FEA."))
            page.replace_contents(contents)
        return actual(writer, stream)

    monkeypatch.setattr(PdfWriter, "write", altered)
    with pytest.raises(ValueError):
        native_edit(source, dest, "Used CFD.", fact())
    assert not dest.exists()


def test_glyph_budget_and_oversized_source_fail_before_output(tmp_path):
    source, dest = tmp_path / "a.pdf", tmp_path / "b.pdf"
    fixture(source)
    item = fact()
    item["claim"] = "Used FÉA."
    item["citation"] = bind_source(item["scope"], item["claim"])
    with pytest.raises(ValueError, match="ASCII"):
        native_edit(source, dest, "Used CFD.", item)
    source.write_bytes(b" " * 5_000_001)
    with pytest.raises(ValueError, match="input budget"):
        native_edit(source, dest, "Used CFD.", fact())
    assert not dest.exists()


@pytest.mark.parametrize("encoding", ["WinAnsiEncoding", "MacRomanEncoding"])
@pytest.mark.parametrize("operator", ["Tj", "TJ"])
def test_named_encodings_and_absolute_td(tmp_path, encoding, operator):
    source, dest = tmp_path / "a.pdf", tmp_path / "b.pdf"
    fixture(source, operator=operator)
    writer = PdfWriter(clone_from=source)
    page = writer.pages[0]
    font = page["/Resources"]["/Font"]["/F1"]
    font[NameObject("/Encoding")] = NameObject("/" + encoding)
    stream = DecodedStreamObject()
    stream.set_data(page.get_contents().get_data().replace(b"1 0 0 1 ", b"").replace(b" Tm", b" Td"))
    page.replace_contents(stream)
    writer.write(source)
    report = native_edit(source, dest, "Used CFD.", fact())
    assert report["verified_render_pages"] == 1
    assert "Used FEA." in PdfReader(dest).pages[0].extract_text()


def test_raster_comparison_is_bounded(tmp_path):
    from resumeforge.raster import compare_pages

    original, other = tmp_path / "a.ppm", tmp_path / "b.ppm"
    raw = b"P6\n3 2\n255\n" + bytes(18)
    original.write_bytes(raw)
    for bad in (raw, raw[:-1], raw+b" ", b"P5\n", b"P6\n20000 2\n255\n",
                b"P6\n3 1\n255\n" + bytes(9)):
        other.write_bytes(bad)
        with pytest.raises(ValueError):
            compare_pages(original, other, (0, 0, 1, 1))
    other.write_bytes(raw[:-1]+b"X")
    with pytest.raises(ValueError, match="Pixels"):
        compare_pages(original, other, (0, 0, 0, 0))
    compare_pages(original, other, (1, 0.5, 1, 0.5))
