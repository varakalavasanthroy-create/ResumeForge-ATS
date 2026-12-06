"""Manual, input-bound ATS measurements. No live checker automation."""
import argparse
import hashlib
import json
from pathlib import Path

from .records import Measurement, journal

PROVIDERS = {
    "jobstack": {
        "name": "Jobstack AI", "url": "https://jobstack.ai/resume-checker",
        "mode": "manual", "automation_authorized": False,
        "notes": "Public checker observed; no permitted scoring API verified.",
    },
    "makeperfectresume": {
        "name": "MakePerfectResume", "url": "https://makeperfectresume.com/ats-checker",
        "mode": "manual", "automation_authorized": False,
        "notes": "Public pages give conflicting feature descriptions. Confirm current checker manually.",
    },
    "enhancv": {
        "name": "Enhancv", "url": "https://developers.enhancv.com/",
        "mode": "manual", "automation_authorized": False,
        "notes": "Documented business API covers resume management, not a verified ATS scoring endpoint.",
    },
    "jobscan": {
        "name": "Jobscan", "url": "https://www.jobscan.co/partnerships",
        "mode": "manual", "automation_authorized": False,
        "notes": "Partner access requires provider agreement. No authorized scoring API is configured.",
    },
}


def catalogue():
    return {"checked_on": "2026-12-06", "live_providers": [],
            "providers": PROVIDERS, "private_transmissions": 0}


def bounded_read(path, limit=20_000_000):
    with Path(path).open("rb") as handle:
        data = handle.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("Input is empty or exceeds its byte budget")
    return data


class ManualAdapter:
    """Bind a self-reported receipt to identical full input bytes without uploading."""

    def __init__(self, provider):
        if provider not in PROVIDERS:
            raise ValueError("Unknown configured checker")
        self.provider = provider

    def import_record(self, record, resume, jd):
        record = Measurement.model_validate(record)
        if record.provider != PROVIDERS[self.provider]["name"]:
            raise ValueError("Receipt provider differs from the configured adapter")
        if not isinstance(resume, bytes) or not isinstance(jd, bytes):
            raise TypeError("Use the complete original input bytes")
        if not resume or not jd or len(resume) > 20_000_000 or len(jd) > 1_000_000:
            raise ValueError("Input is empty or exceeds its byte budget")
        if (hashlib.sha256(resume).hexdigest() != record.resume_sha256
                or hashlib.sha256(jd).hexdigest() != record.jd_sha256):
            raise ValueError("Receipt input hashes differ from the exact supplied files")
        return record

    def measure(self, *args, **kwargs):
        raise NotImplementedError("Live automation is unavailable; import an authorized manual receipt")


def compare(before, after):
    before, after = Measurement.model_validate(before), Measurement.model_validate(after)
    reasons = []
    if before.provider != after.provider:
        reasons.append("Different providers")
    if before.label != after.label:
        reasons.append("Different score labels")
    if before.jd_sha256 != after.jd_sha256:
        reasons.append("Different full job descriptions")
    if before.status != "completed" or after.status != "completed":
        reasons.append("One or both measurements are incomplete")
    comparable_counts = (
        not reasons and before.keywords_total is not None
        and before.keywords_total == after.keywords_total
    )
    return {
        "comparable_scores": not reasons, "reasons": reasons,
        "score_delta": round(after.score - before.score, 4) if not reasons else None,
        "comparable_keyword_counts": comparable_counts,
        "keyword_delta": after.keywords_matched - before.keywords_matched
        if comparable_counts else None,
        "before": before.model_dump(mode="json"), "after": after.model_dump(mode="json"),
        "measurement_method": "user_reported_manual",
        "provider_receipt_authenticity_verified": False,
        "employer_ats_score_verified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("catalogue", "import", "compare"))
    parser.add_argument("--provider", choices=tuple(PROVIDERS))
    parser.add_argument("--record", type=Path)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--jd", type=Path)
    parser.add_argument("--db", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "catalogue":
            result = catalogue()
        elif args.action == "import":
            if not all((args.provider, args.record, args.resume, args.jd, args.db)):
                parser.error("import requires --provider, --record, --resume, --jd and --db")
            record = ManualAdapter(args.provider).import_record(
                json.loads(bounded_read(args.record, 1_000_000)),
                bounded_read(args.resume), bounded_read(args.jd, 1_000_000)
            )
            result = journal(args.db, record)
            result["measurement_method"] = "user_reported_manual"
            result["provider_receipt_authenticity_verified"] = False
        else:
            if not args.before or not args.record:
                parser.error("compare requires --before and --record")
            result = compare(json.loads(bounded_read(args.before, 1_000_000)),
                             json.loads(bounded_read(args.record, 1_000_000)))
        print(json.dumps(result, indent=2))
    except (ValueError, TypeError, OSError):
        parser.exit(2, "Checker operation failed. Validate the receipt and exact input files.\n")


if __name__ == "__main__":
    main()
