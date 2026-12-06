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


def journal(db, model=None):
    with sqlite3.connect(db) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS entries(kind TEXT, payload TEXT, UNIQUE(kind,payload))"
        )
        if model is not None:
            conn.execute(
                "INSERT OR IGNORE INTO entries VALUES(?,?)",
                (type(model).__name__, model.model_dump_json()),
            )
        rows = [
            Application.model_validate_json(v)
            for (v,) in conn.execute(
                "SELECT payload FROM entries WHERE kind='Application' ORDER BY rowid"
            )
        ]
        latest = {
            (r.employer, r.role, r.applied, r.resume_sha256, r.jd_sha256): r
            for r in rows
        }
        known = [r.shortlisted for r in latest.values() if r.shortlisted is not None]
        return {
            "applications": len(latest),
            "known_shortlist_outcomes": len(known),
            "shortlisted": sum(known),
            "observed_shortlist_rate": sum(known) / len(known) if known else None,
            "measurements": [
                json.loads(v)
                for (v,) in conn.execute(
                    "SELECT payload FROM entries WHERE kind='Measurement'"
                )
            ],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["measurement", "application", "summary"])
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--record", type=Path)
    args = parser.parse_args()
    model = None
    if args.action != "summary":
        if not args.record:
            parser.error("--record is required")
        model = (
            {"measurement": Measurement, "application": Application}[args.action]
        ).model_validate_json(args.record.read_bytes())
    print(json.dumps(journal(args.db, model), indent=2))


if __name__ == "__main__":
    main()
