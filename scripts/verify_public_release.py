"""Independently download public release assets without credentials and verify their bytes."""
import email.parser
import hashlib
import io
import json
import os
import re
import subprocess
import zipfile
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    tag = "v0.3.0"
    opener = build_opener(ProxyHandler({}))

    def download(url, limit=5_000_000):
        request = Request(url, headers={"User-Agent": "ResumeForge-public-release-verifier"})
        try:
            with opener.open(request, timeout=60) as response:
                data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Public release object exceeds its verification budget")
            return data
        except Exception:  # noqa: BLE001 -- Do not log redirect URLs or environment details.
            raise RuntimeError("Public release download failed") from None

    def api(path):
        return json.loads(download(f"https://api.github.com/repos/{repo}/" + path))

    release = api("releases/tags/" + tag)
    ref = api("git/ref/tags/" + tag)
    sha = ref["object"]["sha"]
    assert ref["object"]["type"] == "commit"
    assert re.fullmatch("[a-f0-9]{40}", sha) and release["target_commitish"] == sha
    assert release["draft"] is False and release["prerelease"] is True
    assets = {item["name"]: item for item in release["assets"]}
    required = {
        "resumeforge_ats-0.3.0-py3-none-any.whl", "resumeforge_ats-0.3.0.tar.gz",
        "SHA256SUMS", "release-evidence.json", "coverage.json", "benchmark-report.json",
        "quality-summary.json", "dashboard.png", "dashboard-smoke.json",
        "docker-smoke.json", "installed-smoke.json", "optimized-synthetic.txt",
        "synthetic-before.pdf", "synthetic-after.pdf", "synthetic-pdf-report.json",
        "runtime-licenses.json", "pip-audit.json", "bandit.json", "history-secrets.json", "mypy.txt",
    }
    assert set(assets) == required
    downloaded = {}
    for name in sorted(required):
        item = assets[name]
        assert item["state"] == "uploaded"
        raw = download(item["browser_download_url"])
        digest = hashlib.sha256(raw).hexdigest()
        assert item["digest"] == "sha256:" + digest
        assert len(raw) == item["size"]
        downloaded[name] = raw
    sums = {}
    for line in downloaded["SHA256SUMS"].decode().splitlines():
        digest, name = line.split("  ", 1)
        assert name in required and name != "SHA256SUMS" and name not in sums
        sums[name] = digest
    assert set(sums) == required - {"SHA256SUMS"}
    assert all(hashlib.sha256(downloaded[name]).hexdigest() == digest for name, digest in sums.items())
    evidence = json.loads(downloaded["release-evidence.json"])
    assert evidence["verified_sha"] == sha and evidence["tests_passed"] == 209
    assert evidence["benchmark_passed"] == evidence["benchmark_cases"] == 11
    quality = json.loads(downloaded["quality-summary.json"])
    assert quality["unreviewed_secret_findings"] == []
    assert quality["unreviewed_runtime_licenses"] == []
    assert quality["pip_audit_status"] == quality["mypy_status"] == quality["bandit_high_status"] == 0
    installed = json.loads(downloaded["installed-smoke.json"])
    assert installed["fresh_wheel_install"] and installed["package_import_verified_in_venv"]
    pdf = json.loads(downloaded["synthetic-pdf-report.json"])
    assert pdf["verified_render_pages"] == pdf["page_count"] == 2
    assert pdf["outside_region_pixels_changed"] == 0
    with zipfile.ZipFile(io.BytesIO(downloaded["resumeforge_ats-0.3.0-py3-none-any.whl"])) as wheel:
        metadata_path = next(name for name in wheel.namelist() if name.endswith(".dist-info/METADATA"))
        metadata = email.parser.BytesParser().parsebytes(wheel.read(metadata_path))
        assert metadata["Version"] == "0.3.0"
        source_files = [name for name in wheel.namelist() if name.startswith("resumeforge/") and name.endswith(".py")]
        for name in source_files:
            committed = subprocess.check_output(["git", "show", f"{sha}:{name}"], timeout=10)
            assert wheel.read(name) == committed
    report = {
        "tag": tag, "release_sha": sha, "credentials_used_for_downloads": False,
        "public_assets_downloaded_and_hashed": len(downloaded),
        "all_checksums_match": True, "wheel_source_files_match_tag": len(source_files),
        "release_evidence": evidence, "pdf_report": pdf,
    }
    Path("artifacts").mkdir(exist_ok=True)
    Path("artifacts/public-release-verification.json").write_text(json.dumps(report, indent=2),
                                                                encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
