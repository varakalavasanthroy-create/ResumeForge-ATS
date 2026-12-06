"""Conservative clause-level skill context, with visible reasons for excluded hits."""
import re

from .engine import normalize

CAUTION = re.compile(
    r"\b(no|not|never|without|lack\w*|unfamiliar|interested|interest|"
    r"aspir\w*|want\w*|plan\w*|wish\w*|learn\w*|beginner|"
    r"exposure|observ\w*|shadow\w*|introduct\w*|training|coursework)\b"
)
INSTRUCTION = re.compile(
    r"\b(ignore (all |previous |prior )*instructions|system prompt|"
    r"act as|you are chatgpt|override (the )?rules)\b", re.IGNORECASE
)


def skill_context(text, phrase):
    """Classify occurrences conservatively. This cannot authenticate proficiency."""
    term = normalize(phrase)
    if not term:
        return {"supported": False, "occurrences": []}
    pattern = re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)")
    rows = []
    for clause in re.split(r"[\n;.!?]+", text):
        normalized = normalize(clause)
        if not pattern.search(normalized):
            continue
        reason = "instruction_like" if INSTRUCTION.search(normalized) else (
            "limited_or_negated" if CAUTION.search(normalized) else "affirmative"
        )
        rows.append({"text": clause.strip(), "classification": reason})
    return {"supported": any(r["classification"] == "affirmative" for r in rows),
            "occurrences": rows}


def claim_issues(fact):
    """Flag risky source claims before adding them, preserving the recorded scope."""
    issues = []
    if INSTRUCTION.search(fact["claim"]):
        issues.append("Instruction-like content in evidence")
    if fact.get("status") == "CONTRADICTED":
        issues.append("Contradicted evidence")
    return issues
