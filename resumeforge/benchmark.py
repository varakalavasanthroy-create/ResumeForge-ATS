"""Synthetic functional regression benchmarks; no hiring or provider measurements."""
import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path

from .engine import audit
from .optimizer import Config, optimize


def run_benchmark(case_file):
    with Path(case_file).open("rb") as source:
        raw = source.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Benchmark file exceeds budget")
    dataset = json.loads(raw)
    if dataset.get("schema") != 1 or dataset.get("synthetic") is not True:
        raise ValueError("Use an explicitly synthetic schema-1 dataset")
    cases = dataset["cases"]
    if not isinstance(cases, list) or not 1 <= len(cases) <= 100:
        raise ValueError("Supply 1–100 synthetic cases")
    ids = set()
    rows = []
    with tempfile.TemporaryDirectory() as directory:
        for case in cases:
            key = case["id"]
            if not isinstance(key, str) or not re.fullmatch(r"[a-z0-9_-]{1,64}", key) or key in ids:
                raise ValueError("Case IDs must be unique safe identifiers")
            ids.add(key)
            domain = case["domain"]
            if domain not in {"engineering", "software", "finance", "healthcare",
                              "marketing", "research", "management", "other"}:
                raise ValueError("Unsupported benchmark domain label")
            original, jd = case["resume"], case["jd"]
            cfg = Config(policy="multiobjective", rounds=10, variants=5,
                         patience=3, seconds=10, max_evaluations=100)
            result = optimize(original, jd, case["facts"], cfg, Path(directory) / key)
            eligibility = "unknown"
            if "manifest" in case:
                eligibility = audit(original, jd, case["manifest"])[
                    "eligibility_status_for_configured_gates"]
            baseline = result["baseline"]["internal_index"]
            best = result["best"]["internal_index"]
            passed = (baseline == case["expected_baseline"] and best == case["expected_best"]
                      and eligibility == case.get("expected_eligibility", "unknown"))
            rows.append({"id": key, "domain": domain, "passed": passed,
                         "baseline_coverage": baseline, "best_coverage": best,
                         "weighted_optimization_index": result["best"]["optimization_index"],
                         "eligibility": eligibility, "rounds": result["round"],
                         "evaluations": result["evaluations"], "stop_reason": result["stop"],
                         "external_target_verified": False,
                         "resume_sha256": hashlib.sha256(original.encode()).hexdigest(),
                         "jd_sha256": hashlib.sha256(jd.encode()).hexdigest()})
    return {"dataset_sha256": hashlib.sha256(raw).hexdigest(), "synthetic": True,
            "case_count": len(rows), "passed": sum(row["passed"] for row in rows),
            "results": rows, "interpretation": "Functional synthetic regression only"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run_benchmark(args.cases)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x") as target:
            json.dump(result, target, indent=2)
    print(json.dumps(result, indent=2))
    if result["passed"] != result["case_count"]:
        parser.exit(1, "Synthetic benchmark expectations failed\n")


if __name__ == "__main__":
    main()
