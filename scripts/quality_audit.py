"""Collect measured static, dependency and secret scans without printing secret values."""
import hashlib
import importlib.metadata
import json
import re
import subprocess
import tempfile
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


def run(command, output=None, cwd=None):
    result = subprocess.run(command, check=False, text=True, capture_output=True, timeout=300, cwd=cwd)
    if output is not None:
        Path(output).write_text(result.stdout + result.stderr, encoding="utf-8")
    return result


def reviewed_locations(payload):
    if (not isinstance(payload, dict) or set(payload) != {"schema", "locations"}
            or payload["schema"] != 1 or not isinstance(payload["locations"], list)
            or len(payload["locations"]) > 500):
        raise ValueError("Invalid reviewed-secret metadata")
    allowed = set()
    for item in payload["locations"]:
        if (not isinstance(item, dict) or set(item) != {"blob", "line", "type", "reason"}
                or not re.fullmatch("[a-f0-9]{40}", item["blob"])
                or type(item["line"]) is not int or item["line"] < 1
                or (item["type"], item["reason"]) not in {
                    ("Basic Auth Credentials", "synthetic_rejected_basic_auth"),
                    ("Hex High Entropy String", "public_sha256_or_revision"),
                    ("Base64 High Entropy String", "public_npm_sha512_integrity"),
                }):
            raise ValueError("Invalid reviewed-secret location")
        if run(["git", "cat-file", "-t", item["blob"]]).stdout.strip() != "blob":
            raise ValueError("Reviewed source blob is absent")
        allowed.add((item["blob"], item["line"], item["type"]))
    return allowed


def history_secrets(root):
    """Scan unique reachable text blobs; never print blob contents or secret values."""
    objects = run(["git", "rev-list", "--objects", "--all"]).stdout.splitlines()
    if len(objects) > 20_000:
        raise ValueError("History exceeds the configured review budget")
    names = dict(line.split(" ", 1) if " " in line else (line, "") for line in objects)
    checked = subprocess.run(
        ["git", "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
        input="\n".join(names) + "\n", capture_output=True, text=True, check=True, timeout=60,
    )
    blobs = [(sha, int(size)) for sha, kind, size in
             (line.split() for line in checked.stdout.splitlines()) if kind == "blob"]
    if len(blobs) > 5000 or sum(size for _, size in blobs) > 100_000_000:
        raise ValueError("History blob budget exceeded")
    with tempfile.TemporaryDirectory(prefix="resumeforge-source-audit-") as folder:
        scanned, skipped, reviewed_metadata = 0, 0, 0
        for sha, size in blobs:
            if size > 1_000_000:
                raise ValueError("A history blob requires separate large-file review")
            raw = subprocess.check_output(["git", "cat-file", "blob", sha], timeout=10)
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                skipped += 1
                continue
            if names.get(sha) == "security/reviewed-secrets.json":
                reviewed_locations(json.loads(text))
                reviewed_metadata += 1
                continue
            if "\x00" in text:
                skipped += 1
                continue
            suffix = Path(names.get(sha, "source.txt")).suffix or ".txt"
            Path(folder, sha + suffix).write_text(text, encoding="utf-8")
            scanned += 1
        control = Path(folder, "positive-control.json")
        token = "ghp_" + hashlib.sha256(b"synthetic detector control").hexdigest()[:36]
        control.write_text(json.dumps({"token": token}), encoding="utf-8")
        result = run(["detect-secrets", "scan", "--no-verify", "--all-files", "."], cwd=folder)
        if result.returncode:
            raise ValueError("Historical secret scan failed")
        findings = json.loads(result.stdout).get("results", {})
        controls = [path for path in findings if Path(path).name == control.name]
        if not controls:
            raise ValueError("Historical detector positive control was not found")
        for path in controls:
            del findings[path]
        output = {"text_blobs_scanned": scanned, "binary_blobs_skipped": skipped, "validated_review_metadata_blobs": reviewed_metadata,
                  "results": {
            Path(path).stem: {"path_hint": names.get(Path(path).stem, ""), "findings": items}
            for path, items in findings.items()
        }}
        (root / "history-secrets.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
        return {"text_blobs_scanned": scanned, "binary_blobs_skipped": skipped,
                "validated_review_metadata_blobs": reviewed_metadata,
                "flagged_blobs": len(output["results"]),
                "finding_count": sum(len(item["findings"]) for item in output["results"].values())}


def main():
    root = Path("artifacts")
    root.mkdir(exist_ok=True)
    inventory = runtime_inventory()
    permissive = {"MIT", "MIT License", "BSD-3-Clause", "Apache-2.0", "PSF-2.0", "MIT-CMU"}
    unreviewed_licenses = [item["name"] for item in inventory
                           if item["license_metadata"] not in permissive]
    (root / "runtime-licenses.json").write_text(json.dumps(inventory, indent=2), encoding="utf-8")
    mypy = run(["mypy", "--ignore-missing-imports", "--check-untyped-defs", "resumeforge"],
               root / "mypy.txt")
    audit = run(["pip-audit", "--progress-spinner", "off", "--format", "json",
                 "--output", str(root / "pip-audit.json")], root / "pip-audit-status.txt")
    bandit = run(["bandit", "-r", "resumeforge", "-f", "json", "--exit-zero",
                  "-o", str(root / "bandit.json")])
    high = run(["bandit", "-r", "resumeforge", "-lll", "-f", "json",
                "-o", str(root / "bandit-high.json")])
    approved = reviewed_locations(json.loads(Path("security/reviewed-secrets.json").read_text()))
    secrets = run(["detect-secrets", "scan", "--no-verify", "--exclude-files",
                   "^security/reviewed-secrets[.]json$"])
    if secrets.returncode == 0:
        findings = json.loads(secrets.stdout)
        (root / "secrets.json").write_text(json.dumps(findings, indent=2), encoding="utf-8")
        summary = [{"file": path, "line": item["line_number"], "type": item["type"]}
                   for path, items in findings.get("results", {}).items() for item in items]
    else:
        summary = None
    historical = history_secrets(root)
    historical_details = json.loads((root / "history-secrets.json").read_text())
    locations = [{"blob": blob, "path_hint": item["path_hint"],
                  "line": finding["line_number"], "type": finding["type"]}
                 for blob, item in historical_details["results"].items()
                 for finding in item["findings"]]
    print("HISTORY_LOCATIONS=" + json.dumps(locations))
    unreviewed = [item for item in locations
                  if (item["blob"], item["line"], item["type"]) not in approved]
    for item in summary or []:
        blob = run(["git", "hash-object", "--", item["file"]]).stdout.strip()
        if (blob, item["line"], item["type"]) not in approved:
            unreviewed.append(item)
    report = {"history_secret_scan": historical, "mypy_status": mypy.returncode, "pip_audit_status": audit.returncode,
              "bandit_report_status": bandit.returncode, "bandit_high_status": high.returncode,
              "secret_scan_status": secrets.returncode, "secret_findings": summary,
              "unreviewed_secret_findings": unreviewed,
              "unreviewed_runtime_licenses": unreviewed_licenses,
              "scope": "Current tracked source and installed QA environment; no private data"}
    (root / "quality-summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("QUALITY_SUMMARY=" + json.dumps(report))
    print("RUNTIME_LICENSES=" + json.dumps(inventory))
    print("TYPECHECK_RESULT=" + json.dumps(mypy.stdout + mypy.stderr))
    static = json.loads((root / "bandit.json").read_text())
    print("BANDIT_COUNTS=" + json.dumps(static.get("metrics", {}).get("_totals", {})))
    if mypy.returncode or audit.returncode or high.returncode or secrets.returncode or unreviewed or unreviewed_licenses:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
