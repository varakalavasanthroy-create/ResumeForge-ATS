"""Package only ResumeForge's Streamlit UI and its browser runtime for GitHub Pages."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TARGET = ROOT / "dist" / "pages"
MODULES = HERE / "node_modules"
PYODIDE = MODULES / "pyodide"
STLITE = MODULES / "@stlite" / "browser" / "build"
# Explicitly exclude the API, job manager, private files, and local credentials.
APP_FILES = (
    "streamlit_app.py", "examples/resume.txt", "examples/optimization-jd.txt",
    "resumeforge/__init__.py", "resumeforge/engine.py", "resumeforge/context.py",
    "resumeforge/optimizer.py", "resumeforge/multiobjective.py",
    "resumeforge/provenance.py", "resumeforge/ingestion.py",
    "resumeforge/worker_limits.py", "resumeforge/sources.py",
)
PACKAGES = (
    "altair", "anyio", "click", "lxml", "micropip", "numpy", "packaging",
    "pandas", "pillow", "protobuf", "pyarrow", "pyodide-http", "starlette",
    "typing-extensions",
)
# These pure Python packages are absent from the Pyodide distribution.
WHEELS = {
    "pypdf": ("7.4.2", "pypdf", []),
    "python-docx": ("1.2.0", "docx", ["lxml", "typing-extensions"]),
    "itsdangerous": ("2.2.0", "itsdangerous", []),
    "python-multipart": ("0.0.37", "python_multipart", []),
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def runtime_wheels(index, runtime, cache):
    """Resolve native wheels from the integrity-locked npm release at build time."""
    version = json.loads((PYODIDE / "package.json").read_text())["version"]
    needed = set()

    def collect(package):
        name = package.replace("_", "-").lower()
        if name not in needed:
            needed.add(name)
            for dep in index[name]["depends"]:
                collect(dep)

    for package in PACKAGES:
        collect(package)

    def fetch(name):
        record = index[name]
        filename = record["file_name"]
        if Path(filename).name != filename or not filename.endswith(".whl"):
            raise ValueError("Unexpected Pyodide package path")
        dest = cache / filename
        url = f"https://cdn.jsdelivr.net/pyodide/v{version}/full/{filename}"
        if not dest.exists() or digest(dest) != record["sha256"]:
            for retry in range(3):
                try:
                    with urlopen(url, timeout=90) as response, dest.open("wb") as out:
                        shutil.copyfileobj(response, out)
                    break
                except (OSError, HTTPException):
                    if retry == 2:
                        raise
                    time.sleep(2 ** retry)
        if digest(dest) != record["sha256"]:
            raise ValueError(f"Integrity mismatch for {filename}")
        shutil.copyfile(dest, runtime / filename)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, sorted(needed)))


def pure_wheels(index, runtime):
    """Extend the local package index so visitors don't need a connection to PyPI."""
    with tempfile.TemporaryDirectory() as directory:
        subprocess.run([
            sys.executable, "-m", "pip", "download", "--only-binary=:all:",
            "--no-deps", "--disable-pip-version-check", "--dest", directory,
            *(f"{name}=={version}" for name, (version, _, _) in WHEELS.items()),
        ], check=True)
        for name, (version, module, dependencies) in WHEELS.items():
            prefix = name.replace("-", "_") + "-" + version
            wheel, = Path(directory).glob(prefix + "-*-none-any.whl")
            index[name] = {
                "name": name, "version": version, "imports": [module],
                "file_name": wheel.name, "sha256": digest(wheel),
                "install_dir": "site", "package_type": "package",
                "depends": dependencies, "unvendored_tests": False, "tool": {},
            }
            shutil.copyfile(wheel, runtime / wheel.name)


def main():
    cache = ROOT / "artifacts" / "pyodide-cache"
    cache.mkdir(parents=True, exist_ok=True)
    if TARGET.exists():
        shutil.rmtree(TARGET)
    runtime = TARGET / "python"
    runtime.mkdir(parents=True)
    for item in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip"):
        shutil.copyfile(PYODIDE / item, runtime / item)
    lock = json.loads((PYODIDE / "pyodide-lock.json").read_text())
    runtime_wheels(lock["packages"], runtime, cache)
    pure_wheels(lock["packages"], runtime)
    (runtime / "pyodide-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    shutil.copytree(STLITE, TARGET / "stlite", ignore=shutil.ignore_patterns("*.map", "*.d.ts"))
    config = tomllib.loads((ROOT / ".streamlit/config.toml").read_text())
    options = {
        "entrypoint": "streamlit_app.py",
        "files": {name: (ROOT / name).read_text(encoding="utf-8") for name in APP_FILES},
        "requirements": list(WHEELS),
        "prebuiltPackageNames": ["lxml"],
        "sharedWorker": False,
        "streamlitConfig": {
            f"{group}.{key}": value for group in ("theme", "client", "browser")
            for key, value in config[group].items()
        },
    }
    (TARGET / "app.json").write_text(json.dumps(options), encoding="utf-8")
    for item in ("index.html", "launch.js", "NOTICE.txt"):
        shutil.copyfile(HERE / item, TARGET / item)
    shutil.copyfile(ROOT / "LICENSE", TARGET / "LICENSE.txt")
    print(f"Created {TARGET} from {len(APP_FILES)} allowlisted source files.")


if __name__ == "__main__":
    main()
