import hashlib

import pytest

from resumeforge.optimizer import Config, optimize, validate
from resumeforge.provenance import bind_source, verify_source


def fact():
    return {"id": "beam", "scope": "Academic project", "claim": "Measured 5 mm.",
            "status": "DOCUMENT_SUPPORTED", "source": "Synthetic test record",
            "citation": bind_source("Academic project", "Measured 5 mm.")}


def test_exact_source():
    assert verify_source(fact())["source_authenticity_verified"] is False


@pytest.mark.parametrize("field,value", [
    ("sha256", "0" * 64), ("scope", "Employer"), ("start", True),
    ("end", 500), ("text", "Changed source"),
])
def test_citation_tampering(field, value):
    item = fact()
    item["citation"][field] = value
    with pytest.raises((ValueError, TypeError)):
        validate([item])


def test_fabricated_metric_and_misattribution():
    for changes in ({"claim": "Measured 50 mm."}, {"scope": "Employer"}, {"citation": None}):
        with pytest.raises((ValueError, TypeError)):
            validate([dict(fact(), **changes)])


def test_cited_offsets_must_match_even_with_valid_hash():
    item = fact()
    item["citation"]["text"] += " Extra"
    item["citation"]["sha256"] = hashlib.sha256(item["citation"]["text"].encode()).hexdigest()
    item["citation"]["start"] += 1
    with pytest.raises((ValueError, TypeError)):
        validate([item])


def test_conflicting_accepted_sources(tmp_path):
    a = fact()
    b = dict(fact(), id="other", contradicts=["beam"])
    with pytest.raises(ValueError, match="Conflicting"):
        optimize("Resume", "FEA", [a, b], Config(), tmp_path / "db")
    b = dict(fact(), id="other", fact_key="deflection", value="6")
    a.update(fact_key="deflection", value="5")
    with pytest.raises(ValueError, match="Contradictory"):
        validate([a, b])


def test_self_attestation_is_explicit():
    item = fact()
    item.pop("citation")
    item["status"] = "USER_CONFIRMED"
    assert validate([item])["beam"]["status"] == "USER_CONFIRMED"
