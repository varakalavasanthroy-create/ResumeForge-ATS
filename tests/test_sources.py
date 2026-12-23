import hashlib
import json
import sqlite3
from contextlib import closing

import pytest
from test_ingestion import document
from test_pdf_native import fixture

from resumeforge.cli import main
from resumeforge.optimizer import Config, optimize, validate
from resumeforge.provenance import verify_source
from resumeforge.sources import approve, database_path, register

RAW = b"Project Delta\nUsed Python.\nNo SQL experience.\n"


@pytest.fixture(autouse=True)
def private(tmp_path, monkeypatch):
    monkeypatch.setenv("RESUMEFORGE_DATA_DIR", str(tmp_path / "jobs"))


def reviewed(data=RAW):
    key = register(data, "test.txt")["document"]
    return approve(key, 1, 2, "project", "reviewer", reviewed=True)


@pytest.mark.parametrize("ext", [".txt", ".docx", ".pdf"])
def test_register_complete_files_and_reviewer(tmp_path, ext):
    if ext == ".pdf":
        path = tmp_path / "record.pdf"
        fixture(path)
        raw = path.read_bytes()
    else:
        raw = document(ext)
    meta = register(raw, "complete"+ext)
    assert register(raw, "copy"+ext) == meta
    assert meta["raw_sha256"] == hashlib.sha256(raw).hexdigest()
    assert meta["source_authenticity_verified"] is False
    key = meta["document"]
    with pytest.raises(ValueError, match="review"):
        approve(key, 1, 2, "e", "someone")
    fact = approve(key, 1, 2, "e", "someone", reviewed=True)
    assert fact["claim"] == meta["lines"][1]
    assert verify_source(fact)["support"] == "complete_document_line"
    assert verify_source(fact)["source_authenticity_verified"] is False
    assert "text" not in fact["citation"]
    with closing(sqlite3.connect(database_path())) as db:
        assert db.execute("SELECT raw FROM documents").fetchone()[0] == raw
        for table in ["documents", "approvals"]:
            with pytest.raises(sqlite3.IntegrityError, match="append-only"):
                db.execute("DELETE FROM " + table)


@pytest.mark.parametrize(("field", "change"), [
    ("id", "other"), ("scope", "Employer"), ("status", "USER_CONFIRMED"),
    ("source", "other"), ("claim", "Used Python for 10 years."), ("citation", None),
    ("citation.approval", "f"*64), ("citation.scheme", ""),
    ("citation.raw_sha256", "e"*64), ("citation.text_sha256", "0"*64),
    ("citation.document", ""), ("citation.start", 0), ("citation.line", True),
])
def test_no_substitution(field, change):
    fact = reviewed()
    if "." in field:
        fact["citation"][field.split(".")[-1]] = change
    else:
        fact[field] = change
    with pytest.raises(ValueError):
        validate([fact])


@pytest.mark.parametrize("bad", [(0, 2), (1, 1), (3, 2), (1, 99), (True, 2)])
def test_invalid_scope_lines_rejected(bad):
    with pytest.raises(ValueError):
        approve(register(RAW, "e.txt")["document"], *bad, "abc", "Reviewer", reviewed=True)


def test_qualifiers_preserved(tmp_path):
    doc = register(RAW, "example.txt")
    fact = approve(doc["document"], 1, 3, "declined", "reviewer", reviewed=True)
    assert fact["claim"] == "No SQL experience."
    assert optimize("CV", "SQL", [fact], Config(), tmp_path / "state")["ids"] == []
    with pytest.raises(ValueError):
        validate([dict(fact, claim="SQL experience.")])


@pytest.mark.parametrize("corrupt", ["raw", "extracted", "missing", "approval"])
def test_corrupt_backing_store_prevents_restart(tmp_path, corrupt):
    fact = reviewed()
    args = ("CV", "Python", [fact], Config(), tmp_path / "state")
    assert optimize(*args)["ids"] == ["project"]
    if corrupt == "missing":
        database_path().unlink()
    else:
        with closing(sqlite3.connect(database_path())) as db, db:
            if corrupt == "approval":
                db.execute("DROP TRIGGER lock_approvals_UPDATE")
                db.execute("UPDATE approvals SET receipt='{}'")
            else:
                db.execute("DROP TRIGGER lock_documents_UPDATE")
                if corrupt == "raw":
                    db.execute("UPDATE documents SET raw=?", (RAW + b"trailing edits",))
                else:
                    db.execute("UPDATE documents SET extracted='Different'")
    with pytest.raises(ValueError, match="missing|integrity|altered"):
        optimize(*args, resume=True)


def test_cli_review_and_strict_replay(tmp_path, capsys):
    source = tmp_path / "input.txt"
    source.write_bytes(RAW)
    main(["source-add", "--file", str(source)])
    preview = capsys.readouterr().out
    assert "2  Used Python." in preview
    key = json.JSONDecoder().raw_decode(preview)[0]["document"]
    dest = str(tmp_path / "facts.json")
    main(["source-approve", "--document", key, "--heading", "1", "--line", "2",
          "--id", "a", "--reviewer", "reviewer", "--reviewed", "--output", dest])
    args = ["--resume", "examples/resume.txt", "--jd", "examples/optimization-jd.txt",
            "--evidence", dest, "--output", str(tmp_path / "out"), "--require-sources"]
    main(["optimize", *args])
    main(["verify", *args])
    with pytest.raises(SystemExit):
        main(["resume-run", *args[:-1]])
    args[5] = "examples/evidence.json"
    with pytest.raises(SystemExit):
        main(["optimize", *args])
    assert "registered source" in capsys.readouterr().err
