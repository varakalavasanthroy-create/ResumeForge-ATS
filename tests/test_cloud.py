import json

import pytest

from resumeforge.cloud import OpenAISelection, main, prepared


def facts():
    return [{"id": "one", "scope": "Academic project", "claim": "Used Python.",
             "status": "USER_CONFIRMED", "source": "Synthetic attestation"},
            {"id": "interest", "scope": "Interest", "claim": "Learning SQL.",
             "status": "TRAINING_INTEREST", "source": "Synthetic interest"}]


def response(ids=None):
    return {"status": "completed", "output": [
        {"type": "message", "role": "assistant", "content": [
            {"type": "output_text", "text": json.dumps({
                "evidence_ids": ["one"] if ids is None else ids
            })}
        ]}
    ], "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}}


def test_default_disabled_and_exact_request_consent():
    calls = []
    adapter = OpenAISelection("explicit-model", transport=lambda p: calls.append(p))
    digest = prepared("Original", "Python", facts(), "explicit-model")[1]
    with pytest.raises(ValueError, match="disabled"):
        adapter.select("Original", "Python", facts(), consent_sha256=digest)
    adapter = OpenAISelection("explicit-model", max_calls=1, transport=lambda p: response())
    with pytest.raises(ValueError, match="Consent"):
        adapter.select("Original", "Changed JD", facts(), consent_sha256=digest)
    assert adapter.attempts == 0
    assert not calls


def test_mock_cloud_selection_preserves_scope_and_verbatim_claims():
    calls = []

    def transport(payload):
        calls.append(payload)
        return response()

    adapter = OpenAISelection("explicit-model", max_calls=1, transport=transport)
    digest = prepared("Original", "Python", facts(), "explicit-model")[1]
    result = adapter.select("Original", "Python", facts(), consent_sha256=digest)
    assert result["text"].endswith("Academic project — Used Python.")
    assert result["external_scores"] == []
    assert result["usage"]["total_tokens"] == 15
    assert calls[0]["store"] is False
    assert "tools" not in calls[0]
    assert calls[0]["text"]["format"]["strict"] is True
    assert "Learning SQL" not in calls[0]["input"][1]["content"]
    with pytest.raises(ValueError, match="budget"):
        adapter.select("Original", "Python", facts(), consent_sha256=digest)


@pytest.mark.parametrize("ids", [["invented"], ["interest"], ["one", "one"], "one", [1]])
def test_unsupported_cloud_ids_rejected(ids):
    adapter = OpenAISelection("explicit-model", max_calls=1, transport=lambda p: response(ids))
    digest = prepared("Original", "Python", facts(), "explicit-model")[1]
    with pytest.raises(ValueError):
        adapter.select("Original", "Python", facts(), consent_sha256=digest)


@pytest.mark.parametrize("kind", ["refusal", "incomplete", "tool", "usage"])
def test_refusal_incomplete_tools_and_invalid_usage_fail_closed(kind):
    result = response()
    if kind == "refusal":
        result["output"][0]["content"][0] = {"type": "refusal", "refusal": "No"}
    elif kind == "incomplete":
        result["status"] = "incomplete"
    elif kind == "tool":
        result["output"].append({"type": "function_call"})
    else:
        result["usage"]["total_tokens"] = True
    adapter = OpenAISelection("explicit-model", max_calls=1, transport=lambda p: result)
    digest = prepared("Original", "Python", facts(), "explicit-model")[1]
    with pytest.raises(ValueError):
        adapter.select("Original", "Python", facts(), consent_sha256=digest)


def test_attempt_is_charged_to_budget_even_on_failure():
    def failed(payload):
        raise TimeoutError("Synthetic transport failure")

    adapter = OpenAISelection("explicit-model", max_calls=1, transport=failed)
    digest = prepared("Original", "Python", facts(), "explicit-model")[1]
    with pytest.raises(TimeoutError):
        adapter.select("Original", "Python", facts(), consent_sha256=digest)
    assert adapter.attempts == 1
    with pytest.raises(ValueError, match="budget"):
        adapter.select("Original", "Python", facts(), consent_sha256=digest)


@pytest.mark.parametrize("status", [200, 302, 429])
def test_fixed_https_endpoint_and_no_redirects(monkeypatch, status):
    observed = []

    class Response:
        def __init__(self):
            self.status = status

        def read(self, limit):
            assert limit == 4_000_001
            return json.dumps(response()).encode()

    class Connection:
        def __init__(self, host, timeout):
            observed.append((host, timeout))

        def request(self, method, route, body, headers):
            assert headers["Authorization"] == "Bearer synthetic-key"
            observed.append((method, route))

        def getresponse(self):
            return Response()

        def close(self):
            observed.append("closed")

    monkeypatch.setattr("resumeforge.cloud.http.client.HTTPSConnection", Connection)
    adapter = OpenAISelection("explicit-model", "synthetic-key", 1)
    digest = prepared("Original", "Python", facts(), "explicit-model")[1]
    if status == 200:
        assert adapter.select("Original", "Python", facts(), consent_sha256=digest)["evidence_ids"] == ["one"]
    else:
        with pytest.raises(ValueError, match="request failed"):
            adapter.select("Original", "Python", facts(), consent_sha256=digest)
    assert observed == [("api.openai.com", 30), ("POST", "/v1/responses"), "closed"]


def test_cli_prepare_never_transmits(tmp_path, monkeypatch, capsys):
    resume, jd, evidence = (tmp_path / name for name in ("r.txt", "j.txt", "e.json"))
    resume.write_text("Synthetic candidate")
    jd.write_text("Python")
    evidence.write_text(json.dumps(facts()))
    monkeypatch.setattr("sys.argv", ["cloud", "prepare", "--resume", str(resume),
                        "--jd", str(jd), "--evidence", str(evidence), "--model", "explicit-model"])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["transmitted"] is False
    assert len(result["consent_sha256"]) == 64
