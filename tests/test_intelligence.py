import json

import pytest

from resumeforge.intelligence import (
    Ollama,
    SemanticMatcher,
    SentenceEmbeddings,
    check_vectors,
    main,
)


class Encoder:
    calls = 0

    def encode(self, texts):
        self.calls += 1
        vectors = {"FEA required": [1, 0], "Finite element beam study": [1, 0],
                   "Budget planning": [0, 1]}
        return [vectors[t] for t in texts]


def test_offline_semantic_ranking_and_cache():
    encoder = Encoder()
    matcher = SemanticMatcher(encoder)
    result = matcher.compare(["Budget planning", "Finite element beam study"], ["FEA required"])
    assert result["matches"][0]["statement"] == "Finite element beam study"
    assert result["matches"][0]["cosine_similarity"] == 1
    assert not result["matches"][0]["factual_support_verified"]
    assert result["suggestion_only"]
    matcher.compare(["Finite element beam study"], ["FEA required"])
    assert encoder.calls == 1


@pytest.mark.parametrize("vectors", [
    [[0, 0]], [[float("nan"), 1]], [[True, 1]], [[float("inf")]],
    [[1], [1, 0]], [], ["invalid"],
])
def test_bad_vectors(vectors):
    with pytest.raises(ValueError):
        check_vectors(vectors, 1)


@pytest.mark.parametrize("endpoint", [
    "https://example.com", "http://127.0.0.1.example.com",
    "http://localhost", "http://127.0.0.1/path",
    "http://user:password@127.0.0.1", "http://127.0.0.1?redirect=remote",
])
def test_remote_or_ambiguous_endpoints_rejected(endpoint):
    with pytest.raises(ValueError):
        Ollama("local-model", endpoint)


def test_mock_ollama_embeddings_and_limits():
    calls = []

    def transport(route, payload):
        calls.append((route, payload))
        return {} if route == "/api/show" else {"embeddings": [[3, 4]]}

    adapter = Ollama("local-model", transport=transport)
    assert adapter.encode(["Synthetic skill"]) == [[0.6, 0.8]]
    assert calls[-1][1]["truncate"] is False
    assert calls[-1][1]["keep_alive"] == 0
    with pytest.raises(ValueError):
        adapter.encode(["x" * 2001])


def test_cloud_model_rejected_before_input_transmission():
    calls = []

    def transport(route, payload):
        calls.append(route)
        return {"remote_model": "cloud-backend"}

    adapter = Ollama("model", transport=transport)
    with pytest.raises(ValueError):
        adapter.encode(["Private input never reaches embed"])
    assert calls == ["/api/show"]
    with pytest.raises(ValueError):
        Ollama("model:cloud")


def selection(ids):
    def transport(route, payload):
        if route == "/api/show":
            return {}
        assert payload["stream"] is False
        assert payload["options"]["num_predict"] == 512
        return {"done": True, "message": {"content": json.dumps({"evidence_ids": ids})}}
    return Ollama("local-model", transport=transport)


def facts():
    return [{"id": "one", "scope": "Academic project", "claim": "Used Python.",
             "status": "USER_CONFIRMED", "source": "Synthetic attestation"},
            {"id": "two", "scope": "Interest", "claim": "Learning SQL.",
             "status": "TRAINING_INTEREST", "source": "Synthetic interest"}]


def test_llm_selection_preserves_claim_and_scope():
    result = selection(["one"]).select("Original", "Python role", facts())
    assert result["text"] == "Original\n\nSelected evidence\nAcademic project — Used Python."
    assert result["suggestion_only"]


@pytest.mark.parametrize("ids", [["invented"], ["two"], ["one", "one"], "one", [7]])
def test_llm_fabrication_or_schema_rejected(ids):
    with pytest.raises(ValueError):
        selection(ids).select("Original", "Role", facts())


def test_provider_failure_is_not_silently_replaced():
    def broken(route, payload):
        raise TimeoutError("Synthetic timeout")
    with pytest.raises(TimeoutError):
        Ollama("local-model", transport=broken).encode(["FEA"])


def test_sentence_model_is_explicit_and_offline(tmp_path):
    captured = {}

    class Values:
        def tolist(self):
            return [[1, 0]]

    class Model:
        max_seq_length = 256

        def tokenizer(self, texts, **kwargs):
            assert kwargs["truncation"] is False
            return {"input_ids": [[1, 2] for _ in texts]}

        def encode(self, texts, **kwargs):
            assert kwargs["batch_size"] == 8
            return Values()

    def factory(path, **kwargs):
        captured.update(kwargs)
        return Model()

    model = SentenceEmbeddings(tmp_path, factory=factory)
    assert model.encode(["FEA"]) == [[1, 0]]
    assert captured == {"local_files_only": True, "trust_remote_code": False, "device": "cpu"}
    with pytest.raises(ValueError):
        SentenceEmbeddings(tmp_path / "missing", factory=factory)


def test_semantic_cli_entry_point_offline(tmp_path, monkeypatch, capsys):
    resume, jd = tmp_path / "resume.txt", tmp_path / "jd.txt"
    resume.write_text("Finite element beam study")
    jd.write_text("FEA required")
    monkeypatch.setattr("resumeforge.intelligence.Ollama", lambda *args: Encoder())
    monkeypatch.setattr("sys.argv", ["intelligence", "semantic", "--resume", str(resume),
                       "--jd", str(jd), "--model", "mock-only"])
    main()
    assert json.loads(capsys.readouterr().out)["matches"][0]["cosine_similarity"] == 1


def test_cache_eviction_preserves_active_old_inputs():
    class ConstantEncoder:
        def encode(self, texts):
            return [[1, 0] for _ in texts]

    matcher = SemanticMatcher(ConstantEncoder())
    for batch in range(4):
        statements = [f"Statement {batch}-{i}" for i in range(100)]
        result = matcher.compare(statements, ["Anchor requirement"])
        assert result["matches"][0]["cosine_similarity"] == 1
        assert len(matcher.cache) <= 256


@pytest.mark.parametrize("status", [200, 302, 500])
def test_direct_http_transport_and_no_redirects(monkeypatch, status):
    observed = []

    class Response:
        def __init__(self):
            self.status = status

        def read(self, limit):
            assert limit == 4_000_001
            return b'{"embeddings": [[1, 0]]}'

    class Connection:
        def __init__(self, host, port, timeout):
            observed.append((host, port, timeout))

        def request(self, method, route, body, headers):
            observed.append((method, route, json.loads(body)))

        def getresponse(self):
            return Response()

        def close(self):
            observed.append("closed")

    monkeypatch.setattr("resumeforge.intelligence.http.client.HTTPConnection", Connection)
    adapter = Ollama("local-model")
    if status == 200:
        assert adapter._post("/api/embed", {"input": ["Synthetic"]})["embeddings"] == [[1, 0]]
    else:
        with pytest.raises(ValueError):
            adapter._post("/api/embed", {"input": ["Synthetic"]})
    assert observed[0] == ("127.0.0.1", 11434, 30)
    assert observed[-1] == "closed"
    assert len(observed) == 3


def test_sentence_input_truncation_is_rejected_before_embedding(tmp_path):
    class Model:
        max_seq_length = 2

        def tokenizer(self, texts, **kwargs):
            return {"input_ids": [[1, 2, 3] for _ in texts]}

        def encode(self, *args, **kwargs):
            raise AssertionError("Oversized source must never be silently truncated")

    adapter = SentenceEmbeddings(tmp_path, factory=lambda *args, **kwargs: Model())
    with pytest.raises(ValueError, match="token limit"):
        adapter.encode(["Synthetic input"])


def test_ollama_selection_requests_validated_structured_schema():
    def transport(route, payload):
        if route == "/api/show":
            return {}
        assert payload["format"]["additionalProperties"] is False
        assert payload["format"]["required"] == ["evidence_ids"]
        return {"done": True, "message": {"content": '{"evidence_ids": ["one"]}'}}

    assert Ollama("local-model", transport=transport).select("Original", "Python", facts())[
        "evidence_ids"
    ] == ["one"]
