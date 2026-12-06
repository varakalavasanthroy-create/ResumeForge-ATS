"""Restricted native Courier edits with independent Poppler verification."""
import argparse
import io
import json
import math
import subprocess
import tempfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream, TextStringObject

from .provenance import verify_source


def runs(page):
    allowed = {"/Type", "/Parent", "/Resources", "/MediaBox", "/Contents",
               "/CropBox", "/TrimBox", "/BleedBox", "/ArtBox", "/Rotate"}
    if set(page) - allowed:
        raise ValueError("Unsupported page features")
    if page.get("/Rotate", 0) or page.get("/Annots"):
        raise ValueError("Rotation and annotations are unsupported")
    width, height = float(page.mediabox.width), float(page.mediabox.height)
    if not (0 < width <= 2000 and 0 < height <= 2000):
        raise ValueError("Page exceeds rendering budget")
    if list(page.mediabox) != [0, 0, width, height]:
        raise ValueError("Unsupported page origin")
    for key in ("/CropBox", "/TrimBox", "/BleedBox", "/ArtBox"):
        if key in page and list(page[key]) != list(page.mediabox):
            raise ValueError("Unsupported page boxes")
    resources = page["/Resources"]
    if set(resources) != {"/Font"}:
        raise ValueError("Only font resources are supported")
    for font in resources["/Font"].values():
        font = font.get_object()
        if set(font) - {"/Type", "/Subtype", "/BaseFont", "/Encoding"}:
            raise ValueError("Embedded or complex fonts unsupported")
        if font.get("/BaseFont") != "/Courier" or font.get("/Subtype") != "/Type1":
            raise ValueError("Only standard Courier is supported")
        if font.get("/Encoding", "/StandardEncoding") != "/StandardEncoding":
            raise ValueError("Unsupported encoding")
    stream = page.get_contents()
    ops = stream.operations
    if not ops or len(ops) % 5:
        raise ValueError("Unsupported content sequence")
    result = []
    for index in range(0, len(ops), 5):
        block = ops[index:index + 5]
        if [op for _, op in block] not in (
            [b"BT", b"Tf", b"Tm", b"Tj", b"ET"],
            [b"BT", b"Tf", b"Tm", b"TJ", b"ET"],
        ):
            raise ValueError("Unsupported text or graphics operators")
        if block[0][0] or block[4][0]:
            raise ValueError("Unexpected operands")
        font_args, matrix, shown = block[1][0], block[2][0], block[3][0]
        if len(font_args) != 2 or font_args[0] not in resources["/Font"]:
            raise ValueError("Invalid font resource")
        size = float(font_args[1])
        if len(matrix) != 6 or list(matrix[:4]) != [1, 0, 0, 1]:
            raise ValueError("Unsupported text matrix")
        x, y = map(float, matrix[4:])
        if len(shown) != 1:
            raise ValueError("Unsupported text operands")
        value = shown[0]
        if block[3][1] == b"TJ":
            if len(value) != 1:
                raise ValueError("Kerning arrays are unsupported")
            value = value[0]
        if not isinstance(value, TextStringObject) or not value or any(
            ord(c) < 32 or ord(c) > 126 for c in value
        ):
            raise ValueError("Only printable ASCII strings are supported")
        if not all(math.isfinite(v) for v in (size, x, y)) or not 6 <= size <= 24:
            raise ValueError("Invalid text geometry")
        box = (x - 2, height - y - size - 2, x + len(value) * size * 0.6 + 2,
               height - y + size * 0.4 + 2)
        if box[0] < 0 or box[1] < 0 or box[2] > width or box[3] > height:
            raise ValueError("Text clipping risk")
        for old in result:
            a = old["box"]
            if box[0] < a[2] and a[0] < box[2] and box[1] < a[3] and a[1] < box[3]:
                raise ValueError("Overlapping text")
        result.append({"index": index + 3, "text": str(value), "box": box})
    return stream, result


def native_edit(source, destination, old, fact):
    """Replace one complete text operand; output is written only after every check."""
    from PIL import Image, ImageChops, ImageDraw

    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError("Destination must be new")
    verify_source(fact)
    if fact["status"] not in {"DOCUMENT_SUPPORTED", "VERIFIED"}:
        raise ValueError("A source-supported fact is required")
    new = fact["claim"]
    if new == old or len(new) != len(old) or any(ord(c) < 32 or ord(c) > 126 for c in new):
        raise ValueError("Replacement must be different equal-length printable ASCII")
    if Path(source).stat().st_size > 5_000_000:
        raise ValueError("PDF exceeds input budget")
    raw = Path(source).read_bytes()
    reader = PdfReader(io.BytesIO(raw), strict=True)
    if reader.is_encrypted or len(reader.pages) != 1:
        raise ValueError("Only unencrypted single-page PDFs are supported")
    if set(reader.root_object) - {"/Type", "/Pages", "/Metadata"}:
        raise ValueError("Unsupported document features")
    stream, items = runs(reader.pages[0])
    hits = [r for r in items if r["text"] == old]
    if len(hits) != 1:
        raise ValueError("Replacement must select exactly one complete text run")
    hit = hits[0]
    position = items.index(hit)
    if position == 0 or items[position - 1]["text"] != fact["scope"]:
        raise ValueError("The preceding text run must identify the evidence scope")
    writer = PdfWriter()
    writer.clone_document_from_reader(reader)
    page = writer.pages[0]
    edited = ContentStream(page.get_contents(), writer)
    operands, operator = edited.operations[hit["index"]]
    if operator == b"Tj":
        operands[0] = TextStringObject(new)
    else:
        operands[0][0] = TextStringObject(new)
    page.replace_contents(edited)
    output = io.BytesIO()
    writer.write(output)
    revised = output.getvalue()
    parsed = PdfReader(io.BytesIO(revised), strict=True)
    after_stream, after = runs(parsed.pages[0])
    if [r["box"] for r in after] != [r["box"] for r in items]:
        raise ValueError("Text origin or width changed")
    if len(after_stream.operations) != len(stream.operations) or any(
        before != after_op for i, (before, after_op) in enumerate(
            zip(stream.operations, after_stream.operations, strict=True)
        ) if i != hit["index"]
    ):
        raise ValueError("Unapproved content stream change")
    expected = [new if r["text"] == old else r["text"] for r in items]
    if [r["text"] for r in after] != expected or list(page.mediabox) != list(reader.pages[0].mediabox):
        raise ValueError("Structural verification failed")
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        for name, payload in (("before", raw), ("after", revised)):
            path = base / (name + ".pdf")
            path.write_bytes(payload)
            subprocess.run(["pdftoppm", "-r", "144", "-singlefile", "-png", str(path), str(base / name)],
                           check=True, capture_output=True, timeout=30)
            subprocess.run(["pdftotext", "-layout", str(path), str(base / (name + ".txt"))],
                           check=True, capture_output=True, timeout=30)
        before_text = (base / "before.txt").read_text()
        after_text = (base / "after.txt").read_text()
        if before_text.count(old) != 1 or after_text != before_text.replace(old, new, 1):
            raise ValueError("Independent extraction mismatch")
        with Image.open(base / "before.png") as a, Image.open(base / "after.png") as b:
            if a.size != b.size:
                raise ValueError("Rendered geometry changed")
            diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
            if not diff.getbbox():
                raise ValueError("Replacement did not render")
            ImageDraw.Draw(diff).rectangle(tuple(round(v * 2) for v in hit["box"]), fill=0)
            if diff.getbbox():
                raise ValueError("Pixels changed outside approved region")
    with destination.open("xb") as target:
        target.write(revised)
    return {"page_count": 1, "text_runs": len(items), "equal_width": True,
            "outside_region_pixels_changed": 0, "independent_extractor": "pdftotext",
            "independent_renderer": "pdftoppm", "source_support": verify_source(fact)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--old", required=True)
    parser.add_argument("--fact", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(native_edit(args.source, args.output, args.old,
                                json.loads(args.fact.read_text())), indent=2))


if __name__ == "__main__":
    main()
