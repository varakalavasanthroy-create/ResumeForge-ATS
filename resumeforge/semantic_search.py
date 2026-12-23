"""Opt-in CPU embeddings for a single, bounded, checkpointed search."""
import hashlib
import json
import math
from pathlib import Path

from .intelligence import SentenceEmbeddings, check_texts, check_vectors
from .optimizer import ACCEPTED


def fingerprint(root: Path) -> str:
    """Identify the actual model files, including tokenizer and pooling config."""
    if not root.is_dir():
        raise ValueError("Supply an existing local model directory")
    files = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Use a self-contained local model directory")
        if path.is_file():
            with path.open("rb") as stream:
                files.append((path.relative_to(root).as_posix(),
                              hashlib.file_digest(stream, "sha256").hexdigest()))
    if not files:
        raise ValueError("Local model directory is empty")
    return digest(files)


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


class SemanticObjective:
    """Match each JD line against the original lines and selected approved claims."""

    def __init__(self, path, weight):
        if type(weight) not in (int, float) or not math.isfinite(weight) or not 0 < weight < 1:
            raise ValueError("Semantic weight must be between zero and one, exclusive")
        self.path, self.weight = Path(path), weight

    def prepare(self, conn, original, jd, registry):
        original_lines = [s.strip() for s in original.splitlines() if s.strip()]
        requirements = [s.strip() for s in jd.splitlines() if s.strip()]
        claims = {k: v["claim"] for k, v in registry.items() if v["status"] in ACCEPTED}
        if len(original_lines) + len(requirements) + len(claims) > 128:
            raise ValueError("Combined semantic input exceeds 128 lines")
        texts = list(dict.fromkeys(requirements + original_lines + list(claims.values())))
        check_texts(texts)
        model = fingerprint(self.path)
        try:
            encoder = SentenceEmbeddings(self.path)
        except ImportError as exc:
            raise ValueError("Install the semantic extra to enable local scoring") from exc
        conn.execute("CREATE TABLE IF NOT EXISTS vectors (id INTEGER PRIMARY KEY CHECK(id=1), "
                     "model TEXT, inputs TEXT, data TEXT, checksum TEXT)")
        row = conn.execute("SELECT model,inputs,data,checksum FROM vectors WHERE id=1").fetchone()
        inputs = digest(texts)
        # Recompute the first vector independently to detect runtime or encoder drift.
        probe = check_vectors(encoder.encode(texts[:1]), 1)[0]
        if row:
            if (model, inputs) != row[:2]:
                raise ValueError("Checkpoint model or semantic input changed")
            vectors = json.loads(row[2])
            check_vectors(vectors, len(texts))
            if digest(vectors) != row[3] or vectors[0] != probe:
                raise ValueError("Changed embedding vectors or model drift")
        else:
            vectors = [probe]
            if len(texts) > 1:
                vectors.extend(check_vectors(encoder.encode(texts[1:]), len(texts)-1))
            check_vectors(vectors, len(texts))
            conn.execute("INSERT INTO vectors VALUES(1,?,?,?,?)",
                         (model, inputs, json.dumps(vectors), digest(vectors)))
        if fingerprint(self.path) != model:
            raise ValueError("Local model changed during embedding")
        self.identity = {"method": "mean-max-cosine-v1", "weight": self.weight,
                         "model_sha256": model, "inputs_sha256": inputs,
                         "vectors_sha256": digest(vectors), "dimensions": len(probe),
                         "vector_count": len(texts)}
        lookup = dict(zip(texts, vectors, strict=True))

        def affinities(text):
            return [max(-1.0, min(1.0, math.fsum(a*b for a, b in zip(
                lookup[text], lookup[line], strict=True)))) for line in requirements]

        self.base = [max(row) for row in zip(*(affinities(s) for s in original_lines), strict=True)]
        self.scores = {key: affinities(text) for key, text in claims.items()}

    def score(self, ids):
        matches = zip(self.base, *(self.scores[k] for k in ids), strict=True)
        return round(50 * (1 + math.fsum(max(row) for row in matches) / len(self.base)), 6)
