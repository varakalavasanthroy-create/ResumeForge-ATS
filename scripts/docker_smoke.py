"""Verify private job persistence through the actual read-only container entry point."""
import json
import subprocess
import time
import uuid
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener


def main():
    token = uuid.uuid4().hex
    volume = "resumeforge-smoke-" + token
    container = None
    created = False
    opener = build_opener(ProxyHandler({}))

    def http(path, payload=None):
        request = Request("http://127.0.0.1:18000" + path,
                          data=None if payload is None else json.dumps(payload).encode(),
                          headers={"Content-Type": "application/json",
                                   "Origin": "http://127.0.0.1:18000"})
        with opener.open(request, timeout=3) as response:
            return json.load(response)

    def start():
        identifier = subprocess.check_output([
            "docker", "run", "-d", "--rm", "--read-only", "--tmpfs", "/tmp",
            "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit=128",
            "-p", "127.0.0.1:18000:8000", "--mount",
            f"type=volume,source={volume},target=/home/forge/data", "resumeforge",
        ], text=True).strip()
        for _ in range(100):
            try:
                http("/jobs")
                return identifier
            except (URLError, ConnectionError, TimeoutError):
                time.sleep(0.1)
        subprocess.run(["docker", "stop", identifier], check=False, capture_output=True)
        raise RuntimeError("Synthetic container did not start")

    try:
        subprocess.run(["docker", "volume", "create", "--label",
                        "resumeforge.synthetic_smoke=" + token, volume],
                       check=True, capture_output=True)
        owner = subprocess.check_output([
            "docker", "volume", "inspect", "--format",
            '{{ index .Labels "resumeforge.synthetic_smoke" }}', volume,
        ], text=True).strip()
        if owner != token:
            raise RuntimeError("Smoke volume ownership mismatch")
        created = True
        container = start()
        job = http("/jobs", {
            "resume": "Synthetic original", "jd": "Python",
            "evidence": [{"id": "one", "scope": "Synthetic project", "claim": "Used Python.",
                          "status": "USER_CONFIRMED", "source": "Synthetic container fixture"}],
            "config": {"policy": "multiobjective", "max_evaluations": 10, "seconds": 10},
        })
        for _ in range(100):
            measured = http("/jobs/" + job["job_id"])
            if measured["status"] == "completed":
                break
            if measured["status"] == "failed":
                raise RuntimeError("Synthetic container job failed")
            time.sleep(0.1)
        else:
            raise RuntimeError("Synthetic container job timed out")
        assert measured["progress"]["best_coverage"] == 100
        subprocess.run(["docker", "stop", container], check=True, capture_output=True)
        container = None
        container = start()
        restored = http("/jobs/" + job["job_id"])
        assert restored["status"] == "completed"
        assert restored["progress"]["best_coverage"] == 100
        output = Path("artifacts")
        output.mkdir(exist_ok=True)
        (output / "docker-smoke.json").write_text(json.dumps({
            "synthetic": True, "read_only_root": True,
            "persistent_job_restored": True,
            "selected_coverage": restored["progress"]["best_coverage"],
        }, indent=2))
    finally:
        if container is not None:
            subprocess.run(["docker", "stop", container], check=False, capture_output=True)
        if created:
            subprocess.run(["docker", "volume", "rm", volume], check=False, capture_output=True)


if __name__ == "__main__":
    main()
