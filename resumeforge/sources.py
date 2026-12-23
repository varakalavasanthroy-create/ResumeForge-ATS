"""Private, append-only document and human review records for complete-file citations."""

import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from .ingestion import MAX_BYTES, extract_bytes

SCHEME = "registered-line-v1"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _encoded(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def database_path() -> Path:
    return Path(os.getenv("RESUMEFORGE_DATA_DIR", "private/jobs")) / "sources" / "registry.sqlite"


@contextmanager
def _registry(*, create=False):
    path = database_path()
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError("Source registry must be an owned local file")
    if create:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not path.exists():
            path.touch(mode=0o600, exist_ok=False)
    if not path.is_file():
        raise ValueError("Source registry missing")
    try:
        with closing(sqlite3.connect(path, timeout=2)) as db, db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA foreign_keys=ON")
            if create:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, "
                           "raw BLOB NOT NULL, extracted TEXT NOT NULL, format TEXT NOT NULL)")
                db.execute("CREATE TABLE IF NOT EXISTS approvals (id TEXT PRIMARY KEY, "
                           "document TEXT NOT NULL REFERENCES documents(id), receipt TEXT NOT NULL)")
                for table in ("documents", "approvals"):
                    for action in ("UPDATE", "DELETE"):
                        db.execute(f"CREATE TRIGGER IF NOT EXISTS lock_{table}_{action} "
                                   f"BEFORE {action} ON {table} BEGIN "
                                   "SELECT RAISE(ABORT, 'append-only source registry'); END")
            yield db
    except sqlite3.Error as exc:
        raise ValueError("Source registry unavailable or invalid") from exc


def _document(db, key):
    row = db.execute("SELECT raw,extracted,format FROM documents WHERE id=?", (key,)).fetchone()
    if not row:
        raise ValueError("Source document missing")
    raw, text, fmt = row
    info = {"raw_sha256": digest(raw), "text_sha256": digest(text.encode()), "format": fmt}
    if digest(_encoded(info)) != key:
        raise ValueError("Source document integrity mismatch")
    return info, text


def register(data: bytes, filename: str) -> dict:
    result = extract_bytes(data, filename)
    text = result["text"]
    info = {"raw_sha256": result["input_sha256"], "text_sha256": digest(text.encode()),
            "format": result["format"]}
    key = digest(_encoded(info))
    with _registry(create=True) as db:
        db.execute("INSERT OR IGNORE INTO documents VALUES(?,?,?,?)",
                   (key, data, text, result["format"]))
        _document(db, key)
    return dict(info, document=key, warnings=result["warnings"],
                lines=text.splitlines(), source_authenticity_verified=False)


def _build(key, info, text, heading, line, ident, reviewer):
    if not all(isinstance(s, str) and 0 < len(s.strip()) <= 128 and s.isprintable()
               for s in (ident, reviewer)):
        raise ValueError("Review requires a claim ID and reviewer")
    lines = text.splitlines(keepends=True)
    if (type(heading) is not int or type(line) is not int
            or not 1 <= heading < line <= len(lines)):
        raise ValueError("Choose a scope heading before a complete claim line")
    scope, claim = lines[heading - 1].strip(), lines[line - 1].strip()
    if not scope or not claim or not scope.isprintable() or not claim.isprintable():
        raise ValueError("Scope and claim must be nonempty printable lines")
    start = sum(map(len, lines[:line - 1])) + lines[line - 1].index(claim)
    receipt = dict(info, document=key, heading=heading, line=line, start=start,
                   end=start + len(claim), id=ident, reviewer=reviewer, scope=scope,
                   claim=claim, scheme=SCHEME)
    approval = digest(_encoded(receipt))
    fact = {"id": ident, "status": "DOCUMENT_SUPPORTED", "scope": scope, "claim": claim,
            "source": "registry:" + key,
            "citation": dict(info, scheme=SCHEME, document=key, approval=approval,
                             heading=heading, line=line, start=start, end=start+len(claim))}
    return receipt, fact


def approve(document, heading, line, ident, reviewer, *, reviewed=False):
    """After full-text inspection, explicitly bind one line to its reviewed heading."""
    if reviewed is not True:
        raise ValueError("Explicit scope and qualifier review required")
    with _registry() as db:
        info, text = _document(db, document)
        receipt, fact = _build(document, info, text, heading, line, ident, reviewer)
        encoded = _encoded(receipt).decode()
        approval = fact["citation"]["approval"]
        db.execute("INSERT OR IGNORE INTO approvals VALUES(?,?,?)", (approval, document, encoded))
        if db.execute("SELECT document,receipt FROM approvals WHERE id=?", (approval,)).fetchone() != (
            document, encoded
        ):
            raise ValueError("Stored approval differs")
    return fact


def registered(fact):
    if not isinstance(fact, dict):
        return False
    citation = fact.get("citation")
    return (str(fact.get("source", "")).startswith("registry:")
            or isinstance(citation, dict) and bool(
                {"scheme", "approval", "raw_sha256", "text_sha256", "document"} & citation.keys()
            ))


def verify_link(fact):
    citation = fact.get("citation")
    if not isinstance(citation, dict) or citation.get("scheme") != SCHEME:
        raise ValueError("Registered citation missing")
    approval = citation.get("approval")
    if not isinstance(approval, str) or not re.fullmatch("[a-f0-9]{64}", approval):
        raise ValueError("Invalid source approval")
    with _registry() as db:
        row = db.execute("SELECT document,receipt FROM approvals WHERE id=?", (approval,)).fetchone()
        if not row or digest(row[1].encode()) != approval:
            raise ValueError("Missing or altered scope approval")
        document, record = row[0], json.loads(row[1])
        info, text = _document(db, document)
        receipt, expected = _build(document, info, text, record["heading"], record["line"],
                                   record["id"], record["reviewer"])
        if receipt != record or _encoded(expected) != _encoded({k: fact.get(k) for k in expected}):
            raise ValueError("Claim differs from registered source or review")
    return {**citation, "support": "complete_document_line", "source_authenticity_verified": False}


def add_commands(sub):
    add = sub.add_parser("source-add", help="Register a private source and show numbered lines")
    add.add_argument("--file", type=Path, required=True)
    review = sub.add_parser("source-approve", help="Create one reviewed evidence ledger")
    for key in ("document", "id", "reviewer"):
        review.add_argument("--" + key, required=True)
    review.add_argument("--heading", type=int, required=True)
    review.add_argument("--line", type=int, required=True)
    review.add_argument("--reviewed", action="store_true", required=True)
    review.add_argument("--output", type=Path, required=True)


def command(args):
    if args.action == "source-add":
        with args.file.open("rb") as stream:
            report = register(stream.read(MAX_BYTES + 1), args.file.name)
        lines = report.pop("lines")
        print(json.dumps(report, indent=2))
        for index, line in enumerate(lines, 1):
            print(f"{index:4}  {line}")
        return
    fact = approve(args.document, args.heading, args.line, args.id, args.reviewer,
                   reviewed=args.reviewed)
    args.output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump([fact], stream, indent=2)
    print(json.dumps(verify_link(fact)))
