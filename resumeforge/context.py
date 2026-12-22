"""Conservative clause-level skill context, with visible reasons for excluded hits."""
import re

from .engine import normalize

CAUTION = re.compile(
    r"\b(no|not|never|without|lack\w*|unfamiliar|interested|interest|"
    r"aspir\w*|want\w*|plan\w*|wish\w*|(?<!machine )learn\w*|beginner|"
    r"sin|nunca|sans|aucune?|kein[e]?|ohne|didn['’]t|haven['’]t|hasn['’]t|"
    r"target(?:ed)?|expected|projected|hypothetical|proposed|exposure|observ\w*|shadow\w*|introduct\w*|training|coursework)\b"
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
    # Scope labels provide attribution, never skill credit.
    original, marker, evidence = text.partition("\n\nSelected evidence\n")
    if marker:
        claims = [line.partition(" — ")[2] for line in evidence.splitlines()]
        text = original + "\n" + "\n".join(claims)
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
    if INSTRUCTION.search(fact["claim"]) or INSTRUCTION.search(fact["scope"]):
        issues.append("Instruction-like content in evidence")
    return issues


def scope_conflicts(registry, accepted):
    """Catch explicit opposite actions and numeric mismatches on the same measure."""
    signed: dict[tuple, bool] = {}
    amounts: dict[tuple, str] = {}
    for fact in registry.values():
        if fact["status"] not in accepted:
            continue
        scope = normalize(fact["scope"])
        claim = normalize(fact["claim"]).strip(".")
        # Keep the full object and time qualification as part of the key.
        action = re.fullmatch(
            r"(?:i |we )?(?:(never |did not |didn't )?(?:used?|applied|apply|built|build)) (.+)",
            claim)
        if action:
            verb = claim[:action.start(2)].strip().split()[-1]
            family = {"used": "use", "applied": "apply", "built": "build"}.get(verb, verb)
            key = (scope, family, action[2])
            negative = bool(action[1])
            if signed.setdefault(key, negative) != negative:
                raise ValueError("Contradictory actions in the same scope")
        amount = re.fullmatch(
            r"((?:reduced|increased|improved|decreased|cut) .+ by )([0-9]+(?:[.][0-9]+)?)"
            r"(%| hours?| days?| mm| kg)(.*)", claim)
        if amount:
            amount_key = (scope, amount[1], amount[3], amount[4])
            value = amount[2].rstrip("0").rstrip(".") if "." in amount[2] else amount[2]
            if amounts.setdefault(amount_key, value) != value:
                raise ValueError("Contradictory measurement in the same scope")
