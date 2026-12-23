"""Single supported, scoped substitution in an existing user-supplied document."""

import base64
import difflib
import io
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from .ingestion import MAX_BYTES, parse
from .optimizer import validate
from .pdf_native import native_edit
from .provenance import verify_source
from .sources import digest
from .worker_limits import worker_memory


def _docx(data, old, scope, new):
    from docx import Document
    from docx.oxml.ns import qn
    from lxml import etree

    before = parse(data, ".docx")["text"]
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        if len(set(package.namelist())) != len(package.namelist()):
            raise ValueError("Duplicate DOCX parts")
        for name in package.namelist():
            if name.endswith(".rels") or name == "[Content_Types].xml":
                root = etree.fromstring(package.read(name), etree.XMLParser(
                    load_dtd=False, resolve_entities=False, no_network=True))
                if any(item.get("TargetMode", "Internal") != "Internal"
                       or "macroenabled" in item.get("ContentType", "").lower()
                       or "vbaproject" in item.get("ContentType", "").lower()
                       for item in root):
                    raise ValueError("Unsupported active or external DOCX content")
    document = Document(io.BytesIO(data))
    if any(block.tag not in {qn("w:p"), qn("w:sectPr")} for block in document._element.body):
        raise ValueError("Only simple DOCX paragraphs are editable")
    paragraphs = document.paragraphs
    lines = [p.text for p in paragraphs]
    if lines.count(old) != 1 or before.split("\n") != lines:
        raise ValueError("Choose a unique complete paragraph")
    index = lines.index(old)
    if not index or lines[index - 1] != scope:
        raise ValueError("The preceding paragraph must match the evidence scope")
    for p in paragraphs[index-1:index+1]:
        if (len(p.runs) != 1 or p.runs[0].text != p.text
                or any(child.tag not in {qn("w:pPr"), qn("w:r")} for child in p._p)
                or any(child.tag not in {qn("w:rPr"), qn("w:t")} for child in p.runs[0]._r)
                or p.runs[0].font.hidden or p._p.xpath(".//w:vanish | .//w:webHidden")):
            raise ValueError("Scope and target must be plain single-run paragraphs")
    paragraphs[index].runs[0].text = new
    result = io.BytesIO()
    document.save(result)
    output = result.getvalue()
    lines[index] = new
    after = parse(output, ".docx")["text"]
    if after != "\n".join(lines):
        raise ValueError("Reopened DOCX differs from authorized text")
    return output, before, after


def _literal(value):
    if not value.isprintable() or any(c in value for c in r"\{}~^"):
        raise ValueError("LaTeX requires literal text without commands")
    return "".join(("\\" if c in "$%&#_" else "") + c for c in value)


def _latex(data, old, scope, new):
    text = data.decode("utf-8")
    lines = text.splitlines(keepends=True)
    stripped = [row.rstrip("\r\n") for row in lines]
    # Limit the grammar so a displayed line cannot occur inside comments or a macro.
    if (len(lines) < 5 or not re.fullmatch(r"\\documentclass\{(article|report)\}", stripped[0])
            or stripped[1] != r"\begin{document}" or stripped[-1] != r"\end{document}"):
        raise ValueError("Provide a complete, simple LaTeX document")
    for row in stripped[2:-1]:
        match = re.fullmatch(r"\\(?:sub)?section\*?\{([^{}]+)\}", row)
        content = match.group(1) if match else row
        literal = re.sub(r"\\([$%&#_])", r"\1", content)
        if _literal(literal) != content:
            raise ValueError("Unsupported LaTeX markup or comment")
    if stripped.count(_literal(old)) != 1:
        raise ValueError("Choose one literal source line")
    index = stripped.index(_literal(old))
    if stripped[index-1] not in {prefix + "{" + _literal(scope) + "}" for prefix in
                                (r"\section", r"\section*", r"\subsection", r"\subsection*")}:
        raise ValueError("LaTeX section must match the reviewed scope")
    lines[index] = _literal(new) + lines[index][len(stripped[index]):]
    after = "".join(lines)
    return after.encode(), text, after


def _pdf(data, old, fact):
    with tempfile.TemporaryDirectory() as tmp:
        before, after = Path(tmp) / "source.pdf", Path(tmp) / "edited.pdf"
        before.write_bytes(data)
        receipt = native_edit(before, after, old, fact)
        previews = []
        for page in range(1, receipt["page_count"]+1):
            pair = []
            for path in (before, after):
                image = subprocess.run(
                    ["pdftoppm", "-png", "-scale-to", "1080", "-singlefile",
                     "-f", str(page), "-l", str(page), str(path)],
                    capture_output=True, check=True, timeout=15,
                ).stdout
                if not image.startswith(b"\x89PNG\r\n\x1a\n") or len(image) > 1_000_000:
                    raise ValueError("Invalid page preview")
                pair.append(base64.b64encode(image).decode())
            previews.append(pair)
        output = after.read_bytes()
        return (output, parse(data, ".pdf")["text"], parse(output, ".pdf")["text"],
                receipt, previews)


def edit(data, suffix, old, fact):
    validate([fact])
    if fact["status"] not in {"VERIFIED", "DOCUMENT_SUPPORTED"}:
        raise ValueError("A cited claim is required")
    if (not 0 < len(data) <= MAX_BYTES or not isinstance(old, str) or not old.strip()
            or not old.isprintable() or old == fact["claim"]
            or old != fact.get("replaces", old)):
        raise ValueError("Check original line, source length and citation")
    receipt = {"source_support": verify_source(fact)}
    previews = []
    if suffix == ".pdf":
        output, before, after, receipt, previews = _pdf(data, old, fact)
    elif suffix in {".tex", ".docx"}:
        handler = _latex if suffix == ".tex" else _docx
        output, before, after = handler(data, old, fact["scope"], fact["claim"])
    else:
        raise ValueError("Select a supported format")
    if len(output) > MAX_BYTES:
        raise ValueError("Result exceeds byte budget")
    diff = "\n".join(difflib.unified_diff(before.splitlines(), after.splitlines(),
                                        fromfile="original", tofile="edited", lineterm=""))
    return {"receipt": {**receipt, "input_sha256": digest(data), "output_sha256": digest(output),
                        "layout_preservation_verified": suffix == ".pdf", "claim_id": fact["id"]},
            "content": base64.b64encode(output).decode(), "diff": diff, "previews": previews}


def worker():
    with worker_memory(768):
        if sys.platform != "win32":
            import resource
            resource.setrlimit(resource.RLIMIT_CPU, (40, 40))
        request = json.load(sys.stdin)
        result = edit(base64.b64decode(request["content"], validate=True), request["suffix"],
                      request["old"], request["fact"])
        output = json.dumps(result)
    print(output)


if __name__ == "__main__":
    worker()
