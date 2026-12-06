"""Explicit live synthetic QA. Downloads public models; never part of default tests."""
import hashlib
import http.client
import importlib.metadata
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

from resumeforge.intelligence import Ollama, SemanticMatcher, SentenceEmbeddings


def request(port, route, payload=None, timeout=30):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        connection.request("GET" if payload is None else "POST", route,
                           body=None if payload is None else json.dumps(payload),
                           headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        data = response.read(4_000_001)
        if response.status != 200 or len(data) > 4_000_000:
            raise RuntimeError("Local synthetic model request failed")
        return json.loads(data)
    finally:
        connection.close()


def main():
    if os.environ.get("RESUMEFORGE_LIVE_SYNTHETIC") != "1":
        raise SystemExit("Set RESUMEFORGE_LIVE_SYNTHETIC=1 for explicit public model downloads")
    from huggingface_hub import HfApi, snapshot_download

    import torch

    torch.set_num_threads(1)
    started = time.monotonic()
    statements = ["Built Python data pipelines.", "Prepared bakery pastries."]
    requirements = ["Develop Python software."]
    report = {"synthetic": True, "external_scores": [], "paid_calls": 0,
              "source_authenticity_verified": False, "models": {}}
    model_id = "sentence-transformers/all-MiniLM-L6-v2"
    revision = HfApi(token=False).model_info(model_id).sha
    with tempfile.TemporaryDirectory(prefix="resumeforge-model-") as folder:
        path = snapshot_download(
            model_id, revision=revision, token=False, local_dir=folder,
            allow_patterns=["*.json", "*.txt", "model.safetensors", "1_Pooling/*",
                            "LICENSE", "README.md"],
            ignore_patterns=["onnx/*", "openvino/*"],
        )
        matcher = SemanticMatcher(SentenceEmbeddings(path))
        result = matcher.compare(statements, requirements)
        assert result["matches"][0]["statement"] == statements[0]
        report["sentence_transformers"] = result
        weights = Path(path, "model.safetensors")
        report["models"]["sentence_transformers"] = {
            "id": model_id, "revision": revision,
            "weights_sha256": hashlib.sha256(weights.read_bytes()).hexdigest(),
            "license": "Apache-2.0", "local_files_only": True, "device": "cpu",
        }
    subprocess.run(["docker", "pull", "ollama/ollama:latest"], check=True, timeout=600)
    digest = json.loads(subprocess.check_output([
        "docker", "image", "inspect", "ollama/ollama:latest", "--format", "{{json .RepoDigests}}"
    ], text=True))
    container = subprocess.check_output([
        "docker", "run", "-d", "--cpus", "2", "--memory", "3g",
        "-p", "127.0.0.1::11434", "-e", "OLLAMA_NO_CLOUD=1",
        "-e", "OLLAMA_NUM_PARALLEL=1", "-e", "OLLAMA_MAX_LOADED_MODELS=1",
        "ollama/ollama:latest",
    ], text=True).strip()
    try:
        port = int(subprocess.check_output([
            "docker", "port", container, "11434/tcp"
        ], text=True).strip().rsplit(":", 1)[1])
        deadline = time.monotonic() + 60
        while True:
            try:
                version = request(port, "/api/version")
                break
            except (OSError, ValueError, RuntimeError):
                if time.monotonic() > deadline:
                    raise RuntimeError("Owned Ollama container did not become ready") from None
                time.sleep(1)
        for name in ("all-minilm", "qwen2.5:0.5b"):
            request(port, "/api/pull", {"model": name, "stream": False}, timeout=600)
        endpoint = f"http://127.0.0.1:{port}"
        result = SemanticMatcher(Ollama("all-minilm", endpoint)).compare(
            statements, requirements
        )
        assert result["matches"][0]["statement"] == statements[0]
        report["ollama_embeddings"] = result
        facts = [{"id": "python", "scope": "Synthetic project", "claim": statements[0],
                  "status": "USER_CONFIRMED", "source": "Synthetic attestation"}]
        selected = Ollama("qwen2.5:0.5b", endpoint).select(
            "Synthetic candidate", "Develop Python software.", facts
        )
        assert selected["evidence_ids"] == ["python"]
        assert selected["text"].endswith("Synthetic project — " + statements[0])
        report["ollama_selection"] = selected
        report["models"]["ollama"] = {
            "version": version, "container_digests": digest,
            "installed": request(port, "/api/tags"), "cloud_disabled": True,
            "embedding_license": "Apache-2.0", "chat_license": "Apache-2.0",
        }
    finally:
        subprocess.run(["docker", "stop", "--time", "10", container], check=True, timeout=30)
        subprocess.run(["docker", "rm", "-v", container], check=True, timeout=30)
    report["elapsed_seconds"] = round(time.monotonic() - started, 2)
    report["versions"] = {name: importlib.metadata.version(name) for name in (
        "sentence-transformers", "transformers", "torch", "huggingface-hub"
    )}
    Path("artifacts").mkdir(exist_ok=True)
    Path("artifacts/live-models.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
