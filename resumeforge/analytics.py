"""Local aggregate conversion statistics; no causal or hiring prediction model."""
import argparse
import json
import math
import sqlite3
from pathlib import Path


def rate(values):
    known = [value for value in values if value is not None]
    successes = sum(known)
    total = len(known)
    interval = None
    if total:
        z = 1.959963984540054
        p = successes / total
        scale = 1 + z * z / total
        center = (p + z * z / (2 * total)) / scale
        radius = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / scale
        interval = [round(max(0, center - radius), 6), round(min(1, center + radius), 6)]
    return {"known": total, "unknown": len(values) - total, "successes": successes,
            "observed_rate": successes / total if total else None,
            "wilson_95_interval": interval}


def summarize(records):
    records = list(records)

    def group(rows):
        return {"applications": len(rows), "shortlist": rate([r.shortlisted for r in rows]),
                "interview": rate([r.interviewed for r in rows]),
                "offer": rate([r.offered for r in rows])}

    conflicts = sum(any((
        r.outcome == "shortlisted" and r.shortlisted is False,
        r.outcome == "interview" and r.interviewed is False,
        r.outcome == "offer" and r.offered is False,
    )) for r in records)
    profiles = {}
    for cohort in ("baseline", "optimized", "unknown"):
        subset = [r for r in records if r.cohort == cohort]
        profiles[cohort] = {
            "eligibility_counts": {key: sum(r.eligibility == key for r in subset)
                                   for key in ("pass", "fail", "unknown")},
            "distinct_employers": len({r.employer.casefold() for r in subset}),
            "distinct_roles": len({r.role.casefold() for r in subset}),
            "distinct_application_months": len({r.applied.strftime("%Y-%m") for r in subset}),
        }
    return {"overall": group(records), "cohort_context": profiles,
            "cohort_definitions": {
                "baseline": "User identified the original resume as submitted.",
                "optimized": "User identified an optimized version as submitted.",
                "unknown": "Submitted version unclassified.",
            },
            "cohorts": {cohort: group([r for r in records if r.cohort == cohort])
                        for cohort in ("baseline", "optimized", "unknown")},
            "status_flag_conflicts": conflicts,
            "causal_effect_estimated": False,
            "definition": "Rates use explicit outcome flags and exclude unknown flags",
            "limitations": [
                "Cohort assignment is user supplied and observational.",
                "Employer, role, timing and candidate differences can confound comparisons.",
                "Wilson intervals assume independent binomial observations.",
                "No probability of future hiring is estimated.",
            ]}


def read_analytics(db):
    from .records import Application, application_key

    try:
        conn = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True, timeout=2)
    except sqlite3.Error as exc:
        raise ValueError("Cannot read application journal") from exc
    try:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='application_events'"
        ).fetchone()
        query = ("SELECT payload FROM application_events ORDER BY id" if exists else
                 "SELECT payload FROM entries WHERE kind='Application' ORDER BY rowid")
        latest = {}
        for payload, in conn.execute(query):
            try:
                record = Application.model_validate_json(payload)
            except ValueError as exc:
                raise ValueError("Invalid application record in journal") from exc
            latest[application_key(record)] = record
        return summarize(latest.values())
    except sqlite3.Error as exc:
        raise ValueError("Invalid application journal") from exc
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(read_analytics(args.db), indent=2))
    except (ValueError, OSError):
        parser.exit(2, "Cannot summarize the application journal. Validate its records.\n")


if __name__ == "__main__":
    main()
