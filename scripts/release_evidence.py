"""Assemble fixed synthetic CI outputs for the verified GitHub release."""
import json
import os
import re
import shutil
from pathlib import Path


def main():
    base, dist = Path(os.environ["RUNNER_TEMP"]), Path("dist")
    files = {
        "preview/dashboard.png": "dashboard.png",
        "preview/dashboard-smoke.json": "dashboard-smoke.json",
        "preview/docker-smoke.json": "docker-smoke.json",
        "preview/optimized-synthetic.txt": "optimized-synthetic.txt",
        "preview/coverage.json": "coverage.json",
        "benchmark/benchmark-report.json": "benchmark-report.json",
        "quality/quality-summary.json": "quality-summary.json",
        "quality/runtime-licenses.json": "runtime-licenses.json",
        "quality/history-secrets.json": "history-secrets.json",
        "quality/pip-audit.json": "pip-audit.json",
        "quality/bandit.json": "bandit.json",
        "quality/mypy.txt": "mypy.txt",
    }
    for source, destination in files.items():
        path = base / source
        if not path.is_file() or path.stat().st_size > 5_000_000:
            raise ValueError("Required bounded CI evidence is unavailable")
        shutil.copyfile(path, dist / destination)
    tests = re.findall(r"(\d+) passed", (base / "verify.log").read_text())
    if not tests or len(set(tests)) != 1:
        raise ValueError("Could not establish a consistent measured test count")
    coverage = json.loads((dist / "coverage.json").read_text())["totals"]
    benchmark = json.loads((dist / "benchmark-report.json").read_text())
    quality = json.loads((dist / "quality-summary.json").read_text())
    if quality.get("unreviewed_secret_findings") != []:
        raise ValueError("Unreviewed source findings block release")
    result = {
        "verified_sha": os.environ["VERIFIED_SHA"], "verify_run": int(os.environ["VERIFY_RUN"]),
        "quality_run": int(os.environ["QUALITY_RUN"]), "tests_passed": int(tests[0]),
        "line_coverage_percent": 100 * coverage["covered_lines"] / coverage["num_statements"],
        "branch_coverage_percent": 100 * coverage["covered_branches"] / coverage["num_branches"],
        "combined_coverage_percent": coverage["percent_covered"],
        "benchmark_cases": benchmark["case_count"], "benchmark_passed": benchmark["passed"],
        "synthetic_data_only": True, "external_ats_measurements": 0,
    }
    (dist / "release-evidence.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
