"""Local application materials composed from complete, scoped evidence only."""
import hashlib
import json

from .context import skill_context
from .optimizer import ACCEPTED, metrics, validate


def materials(jd, facts):
    if not jd.strip() or len(jd) > 100_000 or not isinstance(facts, list) or len(facts) > 100:
        raise ValueError("Supply a job description and up to 100 records")
    registry = validate(facts)
    if any(len(f["claim"]) > 4000 for f in registry.values()):
        raise ValueError("Claim exceeds length limit")
    rows = metrics("", jd)
    references = []
    questions = []
    roadmap = []
    for row in rows["requirements"]:
        terms = row["alternatives"]
        skill = next(t for t in terms if skill_context(row["quote"], t)["occurrences"])
        relevant = [f for f in registry.values() if f["status"] in ACCEPTED and
                    any(skill_context(f["claim"], t)["supported"] for t in terms)]
        if not relevant:
            roadmap.append({"requirement": row["quote"], "topic": skill,
                            "steps": ["Review whether existing evidence supports the requirement.",
                                      f"Complete a practice task using {skill}.",
                                      "Document the scope, result and limitations for review."]})
            continue
        for item in relevant:
            if item["id"] not in references:
                references.append(item["id"])
            supported = next(t for t in terms if skill_context(item["claim"], t)["supported"])
            questions.append({"id": item["id"], "requirement": row["quote"],
                              "question": f"How did you use {supported} in {item['scope']}? "
                                          "What was your role, and what limits applied?"})
    evidence = [{k: registry[key][k] for k in ("id", "scope", "claim", "status")}
                for key in references]
    draft = None
    if evidence:
        body = "\n".join(f"{item['scope']} — {item['claim']}" for item in evidence)
        draft = ("Dear hiring team,\n\nI am applying for the advertised role. "
                 "I would like to highlight the following experience.\n\n"
                 + body + "\n\nThank you for considering my application.")
    return {"cover_letter_draft": draft, "review_required": True, "evidence": evidence,
            "interview_questions": questions, "study_roadmap": roadmap,
            "eligibility_review": rows["eligibility_review"],
            "unclassified_lines": rows["unclassified_lines"],
            "jd_sha256": hashlib.sha256(jd.encode()).hexdigest(),
            "evidence_sha256": hashlib.sha256(json.dumps(facts, sort_keys=True).encode()).hexdigest(),
            "source_authenticity_verified": False, "external_transmissions": 0}
