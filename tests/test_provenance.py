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


@pytest.mark.parametrize("source,fragment", [
    ("No Python experience.", "Python"),
    ("Target 20% reduction in simulation only.", "20% reduction"),
    ("Exposure to ANSYS only.", "ANSYS"),
])
def test_source_fragment_cannot_erase_qualifiers(source, fragment):
    scope = "Academic project"
    text = scope + "\n" + source
    start = text.index(fragment)
    record = {"id": "one", "scope": scope, "claim": fragment,
              "status": "DOCUMENT_SUPPORTED", "source": "Synthetic context fixture",
              "citation": {"text": text, "sha256": hashlib.sha256(text.encode()).hexdigest(),
                           "scope": scope, "start": start, "end": start + len(fragment)}}
    with pytest.raises(ValueError, match="complete cited source line"):
        validate([record])


def test_complete_negated_source_does_not_supply_skill(tmp_path):
    record = {"id": "one", "scope": "Academic project", "claim": "No Python experience.",
              "status": "DOCUMENT_SUPPORTED", "source": "Synthetic context fixture"}
    record["citation"] = bind_source(record["scope"], record["claim"])
    result = optimize("Resume", "Python", [record], Config(), tmp_path / "db")
    assert result["ids"] == []
    assert result["best"]["internal_index"] == 0


def test_complete_later_source_line_can_be_cited():
    scope = "Academic project"
    text = scope + "\nNo Python experience.\nUsed SQL."
    claim = "Used SQL."
    start = text.index(claim)
    record = {"id": "one", "scope": scope, "claim": claim,
              "status": "DOCUMENT_SUPPORTED", "source": "Synthetic context fixture",
              "citation": {"text": text, "sha256": hashlib.sha256(text.encode()).hexdigest(),
                           "scope": scope, "start": start, "end": start + len(claim)}}
    assert verify_source(record)["support"] == "exact_source_span"


@pytest.mark.parametrize("a,b", [
    ("Used Python.", "I did not use Python."),
    ("Built pipelines.", "Never built pipelines."),
    ("Reduced cost by 10% in April.", "Reduced cost by 20% in April."),
])
def test_scoped_conflicts(a, b):
    x = {"id": "x", "scope": "Lab", "source": "Synthetic note",
         "status": "USER_CONFIRMED", "claim": a}
    y = {**x, "id": "y", "scope": " LAB ", "claim": b}
    with pytest.raises(ValueError, match="Contradictory"):
        validate([x, y])
    assert len(validate([x, {**y, "scope": "Other project"}])) == 2
