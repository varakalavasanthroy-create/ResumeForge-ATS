"""Exact source-span support. Sources are supplied by the user and are not authenticated."""
import hashlib


def bind_source(scope, claim):
    """Build an explicit source record from synthetic or user-reviewed text."""
    text = scope + "\n" + claim
    return {"text": text, "sha256": hashlib.sha256(text.encode()).hexdigest(),
            "scope": scope, "start": len(scope) + 1, "end": len(text)}


def verify_source(fact):
    citation = fact.get("citation")
    if not isinstance(citation, dict):
        raise ValueError("Document-supported claims require a citation")
    text = citation.get("text")
    if not isinstance(text, str) or len(text) > 1_000_000:
        raise ValueError("Invalid source text")
    if citation.get("sha256") != hashlib.sha256(text.encode()).hexdigest():
        raise ValueError("Source hash mismatch")
    scope = fact["scope"]
    if citation.get("scope") != scope or not text.startswith(scope + "\n"):
        raise ValueError("Source scope mismatch")
    start, end = citation.get("start"), citation.get("end")
    if type(start) is not int or type(end) is not int:
        raise ValueError("Source offsets must be integers")
    if not len(scope) < start < end <= len(text):
        raise ValueError("Invalid source span")
    if text[start:end] != fact["claim"]:
        raise ValueError("Claim differs from cited source span")
    return {"support": "exact_source_span", "sha256": citation["sha256"],
            "scope": scope, "start": start, "end": end,
            "source_authenticity_verified": False}


def verify_ledger(registry):
    accepted = {"VERIFIED", "DOCUMENT_SUPPORTED", "USER_CONFIRMED"}
    for fact in registry.values():
        if fact["status"] in {"VERIFIED", "DOCUMENT_SUPPORTED"}:
            verify_source(fact)
        contradictions = fact.get("contradicts", [])
        if not isinstance(contradictions, list) or any(
            not isinstance(key, str) or key not in registry for key in contradictions
        ):
            raise ValueError("Contradiction references must name evidence IDs")
        if fact["status"] in accepted and any(
            registry[key]["status"] in accepted for key in contradictions
        ):
            raise ValueError("Conflicting accepted evidence records")
    values = {}
    for fact in registry.values():
        if fact["status"] not in accepted or "fact_key" not in fact:
            continue
        key = (fact["scope"], fact["fact_key"])
        if not isinstance(key[1], str) or not isinstance(fact.get("value"), str):
            raise ValueError("Structured facts require string keys and values")
        if key in values and values[key] != fact["value"]:
            raise ValueError("Contradictory values within the same scope")
        values[key] = fact["value"]
