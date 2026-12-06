"""Verify a newly built wheel away from the source checkout."""
import json
import os
import subprocess
import tempfile
import venv
from pathlib import Path


def main():
    source = Path.cwd()
    wheels = list((source / "dist").glob("*.whl"))
    if len(wheels) != 1:
        raise ValueError("Expected one wheel")
    with tempfile.TemporaryDirectory(prefix="resumeforge-installed-") as folder:
        root = Path(folder)
        venv.EnvBuilder(with_pip=True).create(root / "venv")
        environment = dict(os.environ)
        for key in ("PYTHONPATH", "PYTHONHOME", "GH_TOKEN", "GITHUB_TOKEN"):
            environment.pop(key, None)
        binary = root / "venv" / ("Scripts" if os.name == "nt" else "bin")
        python = binary / ("python.exe" if os.name == "nt" else "python")
        cli = binary / ("resumeforge.exe" if os.name == "nt" else "resumeforge")
        subprocess.run([str(python), "-m", "pip", "install", str(wheels[0])],
                       cwd=root, env=environment, check=True, timeout=300)
        subprocess.run([
            str(python), "-I", "-c",
            ("import resumeforge, sys; from pathlib import Path; "
             "assert Path(resumeforge.__file__).resolve().is_relative_to(Path(sys.prefix))"),
        ], cwd=root, env=environment, check=True, timeout=30)
        result = subprocess.run([
            str(cli), "optimize", "--resume", str(source / "examples/resume.txt"),
            "--jd", str(source / "examples/optimization-jd.txt"),
            "--evidence", str(source / "examples/evidence.json"), "--output", str(root / "run"),
        ], cwd=root, env=environment, check=True, capture_output=True, text=True, timeout=60)
        report = json.loads(result.stdout)
        assert report["best"] == 66.67
        assert report["stop"] == "Evidence-supported improvement ceiling"
        subprocess.run([str(python), str(source / "scripts/pdf_demo.py"),
                        "--output", str(root / "pdf")], cwd=root, env=environment, check=True, timeout=60)
        for path in (root / "pdf").iterdir():
            (source / "dist" / path.name).write_bytes(path.read_bytes())
        record = {"fresh_wheel_install": True, "package_import_verified_in_venv": True,
                  "measured_internal_coverage": report["best"],
                  "stopping_reason": report["stop"], "synthetic_data_only": True}
        (source / "dist/installed-smoke.json").write_text(json.dumps(record, indent=2),
                                                       encoding="utf-8")
        print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
