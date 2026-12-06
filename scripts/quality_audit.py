"""Collect measured static, dependency and secret scans without printing secret values."""
import importlib.metadata
import json
import subprocess
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def runtime_inventory():
    pending = ["resumeforge-ats"]
    visited = set()
    rows = []
    while pending:
        name = canonicalize_name(pending.pop())
        if name in visited:
            continue
        visited.add(name)
        distribution = importlib.metadata.distribution(name)
        metadata = distribution.metadata
        license_text = (metadata.get("License-Expression") or metadata.get("License") or "").strip()
        if not license_text:
            license_text = "; ".join(
                item for item in metadata.get_all("Classifier", []) if item.startswith("License")
            )
        rows.append({"name": metadata["Name"], "version": distribution.version,
                     "license_metadata": license_text, "project_urls": metadata.get_all("Project-URL", [])})
        for raw in distribution.requires or []:
            requirement = Requirement(raw)
            if requirement.marker is None or requirement.marker.evaluate({"extra": ""}):
                pending.append(requirement.name)
    return sorted(rows, key=lambda row: row["name"].casefold())


def run(command, output=None):
    result = subprocess.run(command, text=True, capture_output=True, timeout=300)
    if output is not None:
        Path(output).write_text(result.stdout + result.stderr, encoding="utf-8")
    return result


def main():
    root = Path("artifacts")
    root.mkdir(exist_ok=True)
    inventory = runtime_inventory()
    (root / "runtime-licenses.json").write_text(json.dumps(inventory, indent=2), encoding="utf-8")
    mypy = run(["mypy", "--ignore-missing-imports", "--check-untyped-defs", "resumeforge"],
               root / "mypy.txt")
    audit = run(["pip-audit", "--progress-spinner", "off", "--format", "json",
                 "--output", str(root / "pip-audit.json")], root / "pip-audit-status.txt")
    bandit = run(["bandit", "-r", "resumeforge", "-f", "json", "--exit-zero",
                  "-o", str(root / "bandit.json")])
    high = run(["bandit", "-r", "resumeforge", "-lll", "-f", "json",
                "-o", str(root / "bandit-high.json")])
    secrets = run(["detect-secrets", "scan", "--no-verify"])
    if secrets.returncode == 0:
        findings = json.loads(secrets.stdout)
        (root / "secrets.json").write_text(json.dumps(findings, indent=2), encoding="utf-8")
        summary = [{"file": path, "line": item["line_number"], "type": item["type"]}
                   for path, items in findings.get("results", {}).items() for item in items]
    else:
        summary = None
    report = {"mypy_status": mypy.returncode, "pip_audit_status": audit.returncode,
              "bandit_report_status": bandit.returncode, "bandit_high_status": high.returncode,
              "secret_scan_status": secrets.returncode, "secret_findings": summary,
              "scope": "Current tracked source and installed QA environment; no private data"}
    (root / "quality-summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("QUALITY_SUMMARY=" + json.dumps(report))
    print("RUNTIME_LICENSES=" + json.dumps(inventory))
    print("TYPECHECK_RESULT=" + json.dumps(mypy.stdout + mypy.stderr))
    if mypy.returncode or audit.returncode or high.returncode or secrets.returncode:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
