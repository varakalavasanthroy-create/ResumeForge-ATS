"""Bounded local document extraction in an isolated, time-limited subprocess."""
import hashlib
import importlib
import io
import json
import math
import subprocess
import sys
import threading
import zipfile
from pathlib import PurePosixPath

from .worker_limits import worker_memory

MAX_BYTES = 5_000_000
MAX_TEXT = 200_000
parser_slot = threading.BoundedSemaphore(1)


def parse(data, suffix):
    """Trusted worker entry point. Never executes document code or external references."""
    if not data or len(data) > MAX_BYTES or suffix not in {".txt", ".pdf", ".docx"}:
        raise ValueError("Unsupported format, empty input or byte limit exceeded")
    warnings = []
    if suffix == ".txt":
        text = data.decode("utf-8-sig")
        pages = None
    elif suffix == ".docx":
        from docx import Document

        if not data.startswith(b"PK"):
            raise ValueError("Invalid DOCX signature")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 500 or sum(item.file_size for item in entries) > 20_000_000:
                raise ValueError("DOCX expansion budget exceeded")
            for item in entries:
                path = PurePosixPath(item.filename)
                if (path.is_absolute() or ".." in path.parts or "\\" in item.filename
                        or item.flag_bits & 1 or item.file_size > 10_000_000
                        or "vbaproject" in item.filename.casefold()
                        or item.filename.startswith("word/embeddings/")):
                    raise ValueError("Unsupported DOCX archive content")
        document = Document(io.BytesIO(data))
        parts = []
        for block in document.iter_inner_content():
            if hasattr(block, "text"):
                parts.append(block.text)
            elif hasattr(block, "rows"):
                parts.extend(" | ".join(cell.text for cell in row.cells) for row in block.rows)
        text, pages = "\n".join(parts), None
        warnings.append("DOCX tables are extracted in row order; headers and text boxes need review")
    else:
        from pypdf import PdfReader

        if not data.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF signature")
        reader = PdfReader(io.BytesIO(data), strict=True)
        if reader.is_encrypted or not 1 <= len(reader.pages) <= 20:
            raise ValueError("Encrypted PDF or page budget exceeded")
        if any(key in reader.root_object for key in ("/OpenAction", "/AA", "/AcroForm", "/Names")):
            raise ValueError("Active, attached or form PDF content is unsupported")
        parts = []
        for page in reader.pages:
            if "/AA" in page:
                raise ValueError("Active PDF page content is unsupported")
            parts.append(page.extract_text() or "")
            if sum(map(len, parts)) > MAX_TEXT:
                raise ValueError("Extracted text budget exceeded")
        text, pages = "\n".join(parts), len(reader.pages)
        warnings.append("PDF reading order and hidden text are not certified; inspect extracted text")
    if not text.strip():
        raise ValueError("No readable text; image-only documents require separate review")
    if len(text) > MAX_TEXT or any(ord(char) < 32 and char not in "\n\r\t" for char in text):
        raise ValueError("Unsupported control characters or extracted text budget exceeded")
    return {"text": text, "input_sha256": hashlib.sha256(data).hexdigest(),
            "format": suffix[1:], "pages": pages, "warnings": warnings,
            "layout_preservation_verified": False, "external_transmissions": 0}


def extract_bytes(data, filename):
    if (not isinstance(filename, str) or not 1 <= len(filename) <= 128
            or "/" in filename or "\\" in filename or not filename.isprintable()):
        raise ValueError("Use a printable filename without a directory")
    suffix = PurePosixPath(filename).suffix.lower()
    if suffix not in {".txt", ".pdf", ".docx"} or not data or len(data) > MAX_BYTES:
        raise ValueError("Unsupported format, empty input or byte limit exceeded")
    if not parser_slot.acquire(blocking=False):
        raise BlockingIOError("The local document parser is busy")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "resumeforge.ingestion", "--worker", suffix],
            check=False, input=data, capture_output=True, timeout=20,
        )
        if result.returncode or len(result.stdout) > 1_500_000:
            raise ValueError(f"Document extraction rejected (worker status {result.returncode})")
        report = json.loads(result.stdout)
        if report["input_sha256"] != hashlib.sha256(data).hexdigest():
            raise ValueError("Extraction input integrity mismatch")
        return report
    except subprocess.TimeoutExpired:
        raise ValueError("Document extraction exceeded its time budget") from None
    finally:
        parser_slot.release()


def worker():
    try:
        with worker_memory(512):
            if sys.platform != "win32":
                import resource

                modules = {".pdf": "pypdf", ".docx": "docx"}
                if sys.argv[2] in modules:
                    importlib.import_module(modules[sys.argv[2]])
                usage = resource.getrusage(resource.RUSAGE_SELF)
                cpu_limit = math.ceil(usage.ru_utime + usage.ru_stime) + 8
                resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, cpu_limit))
            report = parse(sys.stdin.buffer.read(MAX_BYTES + 1), sys.argv[2])
            output = json.dumps(report, ensure_ascii=False)
        sys.stdout.write(output)
    except MemoryError:
        raise SystemExit(3) from None
    except ImportError:
        raise SystemExit(4) from None
    except Exception:  # noqa: BLE001 -- Worker boundary never emits private document errors.
        raise SystemExit(2) from None


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--worker":
        raise SystemExit("Use the local extraction API or extract_bytes")
    worker()
