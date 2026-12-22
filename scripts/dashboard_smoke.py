"""Exercise the real offline dashboard with synthetic inputs and save a screenshot."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from playwright.sync_api import sync_playwright


def main():
    output = Path("artifacts")
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        environment = dict(os.environ, RESUMEFORGE_DATA_DIR=str(Path(directory) / "jobs"))
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        base_url = f"http://127.0.0.1:{port}/"
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "resumeforge.api:app",
             "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
            env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            opener = build_opener(ProxyHandler({}))
            ready = False
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Synthetic dashboard process exited")
                try:
                    with opener.open(base_url, timeout=1) as response:
                        ready = response.status == 200
                    if ready:
                        break
                except (URLError, ConnectionError, TimeoutError):
                    time.sleep(0.1)
            if not ready:
                raise RuntimeError("Synthetic dashboard server did not start")
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=os.getenv("RF_TEST_CHROMIUM"))
                page = browser.new_page(viewport={"width": 1380, "height": 1000})
                errors, requests = [], []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on("request", lambda request: requests.append(request.url))
                try:
                    page.goto(base_url)
                    page.locator("#resume-file").set_input_files({
                        "name": "synthetic.txt", "mimeType": "text/plain",
                        "buffer": b"Synthetic applicant\nPython",
                    })
                    page.wait_for_function(
                        "document.getElementById('r').value === 'Synthetic applicant\\nPython'"
                    )
                    page.locator("#j").fill("Python; FEA; SQL")
                    page.locator("summary", has_text="Career evidence").click()
                    for field, value in (("id", "beam"), ("scope", "Academic project"),
                                         ("claim", "Used finite element analysis."),
                                         ("source", "Synthetic browser fixture")):
                        page.locator("#fact-" + field).fill(value)
                    page.locator("#fact-confirm").check()
                    page.locator("#apply-fact").click()
                    assert json.loads(page.locator("#e").input_value())[0]["status"] == "USER_CONFIRMED"
                    page.get_by_role("button", name="Save evidence profile", exact=True).click()
                    page.wait_for_function(
                        "document.getElementById('message').textContent.includes('Saved the scoped')"
                    )
                    page.get_by_role("button", name="Start optimization", exact=True).click()
                    page.wait_for_function(
                        "document.getElementById('status').textContent === 'completed'",
                        timeout=20000,
                    )
                    page.wait_for_function(
                        "document.getElementById('selected').textContent.includes('finite element analysis')"
                    )
                    baseline = float(page.locator("#baseline").inner_text())
                    selected = float(page.locator("#coverage").inner_text())
                    assert baseline == 33.33
                    assert selected == 66.67
                    assert "Evidence-supported improvement ceiling" in page.locator("#reason").inner_text()
                    page.get_by_role("button", name="Load recorded candidates").click()
                    page.wait_for_function("document.querySelectorAll('#history tr').length > 0")
                    with page.expect_download() as receipt:
                        page.get_by_text("Download resume", exact=True).click()
                    receipt.value.save_as(output / "optimized-synthetic.txt")
                    assert "finite element analysis" in (output / "optimized-synthetic.txt").read_text()
                    page.get_by_role("button", name="Use selected run hashes", exact=True).click()
                    page.wait_for_function(
                        "document.getElementById('application-record').value.includes('resume_sha256')"
                    )
                    application = json.loads(page.locator("#application-record").input_value())
                    application.update(employer="Synthetic company", role="Synthetic analyst",
                                       applied="2026-12-01", outcome="shortlisted", shortlisted=True)
                    page.locator("#application-record").fill(json.dumps(application))
                    page.get_by_role("button", name="Record application outcome", exact=True).click()
                    page.wait_for_function(
                        "document.getElementById('career-note').textContent.startsWith('1 applications')"
                    )
                    assert "100.00%" in page.locator("#outcomes").inner_text()
                    from resumeforge.provenance import bind_source
                    demo = Path(directory) / "demo"
                    subprocess.run([sys.executable, "scripts/pdf_demo.py", "--output", str(demo)],
                                   check=True, capture_output=True)
                    page.locator("#e").fill(json.dumps([{
                        "id": "demo", "scope": "Academic project", "claim": "Used FEA.",
                        "source": "Synthetic source", "status": "DOCUMENT_SUPPORTED",
                        "citation": bind_source("Academic project", "Used FEA."),
                    }]))
                    page.locator("#fact-choice").select_option("demo")
                    assert page.locator("#apply-fact").is_disabled()
                    page.locator("#document-editor summary").first.click()
                    page.locator("#edit-file").set_input_files(demo / "synthetic-before.pdf")
                    page.locator("#edit-old").fill("Used CFD.")
                    page.locator("#edit-id").select_option("demo")
                    page.locator("#compare-edit").click()
                    page.locator("#edit-download").wait_for(state="visible")
                    assert page.locator("#pages img").count() == 4
                    assert "Used FEA." in page.locator("#document-diff").inner_text()
                    with page.expect_download() as edited:
                        page.locator("#edit-download").click()
                    assert edited.value.path().read_bytes() == (demo / "synthetic-after.pdf").read_bytes()
                    page.set_viewport_size({"width": 390, "height": 844})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.set_viewport_size({"width": 1380, "height": 1000})
                    assert errors == []
                    assert all(url.startswith((base_url, "blob:" + base_url, "data:image/png")) for url in requests)
                    (output / "dashboard-smoke.json").write_text(json.dumps({
                        "synthetic": True, "browser_errors": errors,
                        "all_page_requests_loopback": True, "baseline_coverage": baseline,
                        "selected_coverage": selected, "download_verified": True, "local_file_upload_verified": True,
                        "profile_and_outcome_controls_verified": True,
                        "protected_citation_and_pdf_comparison_verified": True,
                    }, indent=2))
                finally:
                    page.screenshot(path=str(output / "dashboard.png"), full_page=True)
                    browser.close()
        finally:
            server.terminate()
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    main()
