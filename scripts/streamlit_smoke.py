"""Synthetic Chromium checks for the Streamlit checkout or a hosted app."""

import argparse
import os
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from playwright.sync_api import expect, sync_playwright


@contextmanager
def local_app():
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    url = f"http://127.0.0.1:{port}/"
    with tempfile.TemporaryDirectory() as root:
        jobs = Path(root) / "jobs"
        server = subprocess.Popen([
            sys.executable, "-m", "streamlit", "run", "streamlit_app.py",
            "--server.headless=true", "--server.fileWatcherType=none",
            "--server.address=127.0.0.1", f"--server.port={port}",
        ], env=dict(os.environ, RESUMEFORGE_DATA_DIR=str(jobs)))
        try:
            opener = build_opener(ProxyHandler({}))
            for _ in range(150):
                if server.poll() is not None:
                    raise RuntimeError("Streamlit exited during startup")
                try:
                    with opener.open(url + "_stcore/health", timeout=1) as response:
                        if response.status == 200:
                            break
                except (URLError, ConnectionError, TimeoutError):
                    time.sleep(0.2)
            else:
                raise TimeoutError("Streamlit did not start")
            yield url
            assert not jobs.exists(), "The app wrote to the local job store"
        finally:
            server.terminate()
            server.wait(timeout=15)


@contextmanager
def pages_app():
    """Serve just the built site, including GitHub Pages' project subpath."""
    site = Path("dist/pages").resolve(strict=True)
    prefix = "/ResumeForge-ATS/"

    class SiteHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=site, **kwargs)

        def send_head(self):
            if not self.path.startswith(prefix):
                self.send_error(404)
                return None
            self.path = self.path[len(prefix) - 1:]
            return super().send_head()

        def log_request(self, code="-", size="-"):
            if int(code) >= 400:
                super().log_request(code, size)

    with ThreadingHTTPServer(("127.0.0.1", 0), SiteHandler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}{prefix}"
        finally:
            server.shutdown()
            thread.join()


def button(app, label):
    return app.get_by_role("button", name=label, exact=True)


def open_app(context, url):
    page = context.new_page()
    page.set_default_timeout(60000)
    page.goto(url, wait_until="domcontentloaded", timeout=90000)
    # Community Cloud may embed the app inside the hosting page.
    for _ in range(480):
        for frame in page.frames:
            if button(frame, "Try the example").is_visible():
                return frame
        page.wait_for_timeout(500)
    raise TimeoutError("The Streamlit form did not become visible")


def download(app, expected):
    with app.page.expect_download() as pending:
        button(app, "Download resume (.txt)").click()
    file = pending.value
    assert file.url.startswith("blob:"), "Expected a browser-local download"
    assert file.suggested_filename == "resumeforge.txt"
    assert file.path().read_bytes() == expected


def compare(app):
    button(app, "Compare requirements").click()
    expect(app.get_by_text("Review the match", exact=True)).to_be_visible()


def check(url, pages=False):
    expect.set_options(timeout=90000 if pages else 20000)
    unexpected = []

    def check_asset(request):
        if request.url.startswith(("blob:", "data:")):
            return
        if (request.method != "GET" or not request.url.startswith(url)
                or "?" in request.url or request.post_data_buffer):
            unexpected.append((request.method, request.resource_type))

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("RF_TEST_CHROMIUM"))
        first = browser.new_context()
        second = browser.new_context(viewport={"width": 390, "height": 844})
        if pages:
            assert url.endswith("/")
            for session in (first, second):
                session.on("request", check_asset)
                session.on("page", lambda p: p.on("websocket", lambda ws: unexpected.append("ws")))
        a = open_app(first, url)
        button(a, "Try the example").click()
        expect(a.get_by_label("Resume", exact=True)).to_have_value(
            Path("examples/resume.txt").read_text(encoding="utf-8"))
        compare(a)
        expect(a.get_by_text("1 of 3", exact=True)).to_be_visible()
        button(a, "Optimize resume").click()
        expect(a.get_by_text("Confirm the statements", exact=False)).to_be_visible()
        a.get_by_text("I confirm these statements", exact=False).click()
        button(a, "Optimize resume").click()
        expect(a.get_by_text("2 of 3", exact=True)).to_be_visible()
        a.get_by_text("See remaining gaps and matches").click()
        expect(a.get_by_text("Gap", exact=True)).to_have_count(1)
        expect(a.get_by_text("Job · SQL preferred.", exact=True)).to_be_visible()

        b = open_app(second, url)
        resume = b.get_by_label("Resume", exact=True)
        job = b.get_by_label("Job description", exact=True)
        expect(resume).to_have_value("")
        expect(job).to_have_value("")
        expect(button(b, "Download resume (.txt)")).to_have_count(0)
        uploader = b.locator('input[type="file"]')
        uploader.set_input_files({"name": "bad.pdf", "mimeType": "application/pdf",
                                  "buffer": b"invalid synthetic input"})
        expect(b.get_by_text("Couldn’t extract", exact=False)).to_be_visible()
        original = "Synthetic Cedar team — SQL\nInterested in Python."
        uploader.set_input_files({"name": "sample.txt", "mimeType": "text/plain",
                                  "buffer": original.encode()})
        expect(resume).to_have_value(original)
        job.fill("SQL required.\nPython preferred.\nBachelor degree.")
        compare(b)
        expect(b.get_by_text("1 of 2", exact=True)).to_be_visible()
        expect(b.get_by_text("Education · Bachelor degree.", exact=True)).to_be_visible()
        expect(b.get_by_label("Project or role")).to_have_value("")
        b.get_by_label("Project or role").fill("Cedar")
        b.get_by_label("Statements · one per line").fill("Used Python for a demo.")
        b.get_by_text("I confirm these statements", exact=False).click()
        button(b, "Optimize resume").click()
        expect(b.get_by_text("2 of 2", exact=True)).to_be_visible()
        expect(b.get_by_text("Synthetic beam", exact=False)).to_have_count(0)
        expect(a.get_by_text("Cedar", exact=False)).to_have_count(0)
        download(b, (original + "\n\nSelected evidence\nCedar — Used Python for a demo.").encode())
        download(a, Path("examples/optimized.txt").read_text(encoding="utf-8").encode())

        button(b, "Clear session").click()
        expect(resume).to_have_value("")
        expect(job).to_have_value("")
        expect(button(b, "Download resume (.txt)")).to_have_count(0)
        a.get_by_text("Original", exact=True).click()
        expect(a.locator("pre").last).not_to_contain_text("Selected evidence")
        download(a, Path("examples/resume.txt").read_text(encoding="utf-8").encode())
        button(a, "Edit evidence").click()
        button(a, "Edit documents").click()
        expect(a.get_by_label("Resume", exact=True)).to_have_value(
            Path("examples/resume.txt").read_text(encoding="utf-8"))
        expect(button(a, "Download resume (.txt)")).to_have_count(0)
        a.get_by_label("Resume", exact=True).fill("Synthetic replacement")
        a.get_by_label("Job description", exact=True).fill("Weekly planning meetings.")
        compare(a)
        expect(a.get_by_text("Unscored", exact=True)).to_be_visible()
        expect(a.get_by_label("Project or role")).to_have_value("")
        button(a, "Keep original and review").click()
        expect(a.get_by_text("No evidence added.", exact=False)).to_be_visible()
        download(a, b"Synthetic replacement")
        first.close()
        second.close()
        browser.close()
        assert not unexpected, f"Unexpected network traffic on static site: {unexpected}"
    print("Passed comparison, confirmation, upload rejection, isolated sessions, "
          "four exact downloads, reset and editing.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="Already running app, e.g. its Streamlit HTTPS URL")
    parser.add_argument("--pages", action="store_true",
                        help="Verify dist/pages or a public Pages URL ending in '/'")
    args = parser.parse_args()
    if args.url:
        check(args.url, pages=args.pages)
    elif args.pages:
        with pages_app() as address:
            check(address, pages=True)
    else:
        with local_app() as address:
            check(address)
