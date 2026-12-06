"""Private SQLite journal for manual measurements and application outcomes."""

import argparse
import json
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    resume_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    jd_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class Measurement(Record):
    provider: str = Field(min_length=1)
    label: str = Field(min_length=1)
    score: float | None = Field(default=None, ge=0, le=100)
    uploaded_filename: str = Field(min_length=1)
    timestamp: datetime
    status: Literal["completed", "quota", "error"]
    evidence_reference: str = Field(min_length=1)
    keywords_matched: int | None = Field(default=None, ge=0)
    keywords_total: int | None = Field(default=None, ge=1)
    missing_keywords: list[str] = Field(default_factory=list)
    resume_quality: float | None = Field(default=None, ge=0, le=100)
    experience_score: float | None = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def check_measurement(self):
        if re.search(r"[/\\]", self.uploaded_filename):
            raise ValueError("Use filename only")
        if self.timestamp.utcoffset() is None:
            raise ValueError("Timestamp must include timezone")
        if (self.status == "completed") != (self.score is not None):
            raise ValueError("Check measurement status and score")
        if (self.keywords_matched is None) != (self.keywords_total is None):
            raise ValueError("Provide both keyword counts")
        if (
            self.keywords_total is not None
            and self.keywords_matched is not None
            and self.keywords_matched > self.keywords_total
        ):
            raise ValueError("Invalid counts")
        return self


class Application(Record):
    employer: str = Field(min_length=1)
    role: str = Field(min_length=1)
    applied: date
    outcome: Literal["applied", "shortlisted", "interview", "offer", "rejected"]
    shortlisted: bool | None = None
    eligibility: Literal["unknown", "pass", "fail"] = "unknown"
    internal_index: float | None = Field(default=None, ge=0, le=100)
    application_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,128}$")
    cohort: Literal["baseline", "optimized", "unknown"] = "unknown"
    interviewed: bool | None = None
    offered: bool | None = None


def application_key(record):
    if record.application_id is not None:
        return ("application_id", record.application_id)
    return ("legacy", record.employer, record.role, record.applied,
            record.resume_sha256, record.jd_sha256)


def journal(db, model=None):
    from .analytics import summarize

    conn = sqlite3.connect(db, timeout=2)
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS entries(kind TEXT, payload TEXT, UNIQUE(kind,payload))"
        )
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='application_events'"
        ).fetchone()
        if not exists:
            conn.execute(
                "CREATE TABLE application_events(id INTEGER PRIMARY KEY, payload TEXT NOT NULL)"
            )
            conn.execute(
                "INSERT INTO application_events(payload) SELECT payload FROM entries "
                "WHERE kind='Application' ORDER BY rowid"
            )
        if isinstance(model, Application):
            conn.execute("INSERT INTO application_events(payload) VALUES(?)",
                         (model.model_dump_json(),))
        elif isinstance(model, Measurement):
            conn.execute("INSERT OR IGNORE INTO entries VALUES(?,?)",
                         ("Measurement", model.model_dump_json()))
        elif model is not None:
            raise TypeError("Unsupported journal record")
        latest = {}
        for payload, in conn.execute("SELECT payload FROM application_events ORDER BY id"):
            record = Application.model_validate_json(payload)
            latest[application_key(record)] = record
        summary = summarize(latest.values())
        known = summary["overall"]["shortlist"]
        result = {
            "applications": len(latest),
            "known_shortlist_outcomes": known["known"],
            "shortlisted": known["successes"],
            "observed_shortlist_rate": known["observed_rate"],
            "analytics": summary,
            "measurements": [json.loads(payload) for payload, in conn.execute(
                "SELECT payload FROM entries WHERE kind='Measurement'")],
        }
        conn.commit()
        return result
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["measurement", "application", "summary", "analytics"])
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--record", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "analytics":
            from .analytics import read_analytics
            print(json.dumps(read_analytics(args.db), indent=2))
            return
        model = None
        if args.action != "summary":
            if not args.record:
                parser.error("--record is required")
            with args.record.open("rb") as source:
                raw = source.read(1_000_001)
            if len(raw) > 1_000_000:
                raise ValueError("Record exceeds input budget")
            model_class: type[Record] = Measurement if args.action == "measurement" else Application
            model = model_class.model_validate_json(raw)
        print(json.dumps(journal(args.db, model), indent=2))
    except (ValueError, OSError, sqlite3.Error):
        parser.exit(2, "Journal operation failed. Validate the input record and database.\n")


if __name__ == "__main__":
    main()
