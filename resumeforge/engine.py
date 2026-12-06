import hashlib
import re
import unicodedata
from pathlib import Path

STATUSES = {"verified", "exposure", "interest", "unverified", "absent"}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def extract(path):
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        return "\n".join(page.extract_text() or "" for page in PdfReader(p).pages)
    if p.suffix.lower() == ".docx":
        from docx import Document

        doc = Document(str(p))
        blocks = []
        for block in doc.iter_inner_content():
            if hasattr(block, "text"):
                blocks.append(block.text)
            elif hasattr(block, "rows"):
                blocks.extend(
                    " | ".join(c.text for c in row.cells) for row in block.rows
                )
        return "\n".join(blocks)
    if p.suffix.lower() == ".txt":
        return p.read_text(encoding="utf-8-sig")
    raise ValueError("Supported formats: PDF, DOCX and TXT")


def normalize(s):
    s = unicodedata.normalize("NFKC", s).casefold().replace("\u00ad", "")
    s = re.sub(r"[\u2010-\u2015]", "-", s)
    return re.sub(r"\s+", " ", s).strip()


def contains(text, phrase):
    p = normalize(phrase)
    if not p:
        return False
    return bool(re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", normalize(text)))


def audit(resume, jd, config):
    if not resume.strip() or not jd.strip():
        raise ValueError(
            "Empty extracted resume or JD; inspect parser output before scoring"
        )
    seen = set()
    rows = []
    for r in config["requirements"]:
        ident = r["id"]
        if ident in seen:
            raise ValueError(f"Duplicate requirement: {ident}")
        seen.add(ident)
        weight = r.get("weight", 1)
        if not isinstance(weight, int) or isinstance(weight, bool) or weight <= 0:
            raise ValueError(f"Invalid positive integer weight: {ident}")
        quote = r["jd_quote"]
        if not contains(jd, quote):
            raise ValueError(f"JD quote not found for {ident}; revise manifest, not JD")
        aliases = r["aliases"]
        if not aliases or any(not isinstance(a, str) or not a.strip() for a in aliases):
            raise ValueError(f"Invalid aliases: {ident}")
        found = [a for a in aliases if contains(resume, a)]
        status = r.get("evidence_status", "unverified")
        if status not in STATUSES:
            raise ValueError(f"Unknown evidence status: {ident}")
        evidence = r.get("evidence_note", "").strip()
        if status in {"verified", "exposure", "interest"} and not evidence:
            raise ValueError(f"Evidence note required for {ident}")
        accepted = r.get("accepted_evidence", ["verified"])
        if not accepted or any(
            a not in {"verified", "exposure", "interest"} for a in accepted
        ):
            raise ValueError(f"Invalid accepted evidence statuses: {ident}")
        qualified = bool(found) and status in accepted
        if qualified:
            action = "retain; review context manually"
        elif not found and status in accepted:
            action = "consider visible wording supported by evidence; human approval required"
        elif found:
            action = "review wording: literal match is not sufficient evidence"
        else:
            action = "gap: do not fabricate; seek evidence or training"
        rows.append(
            {
                "id": ident,
                "jd_quote": quote,
                "aliases_found": found,
                "weight": weight,
                "evidence_status": status,
                "evidence_note": evidence,
                "accepted_evidence": accepted,
                "evidence_supported_match": qualified,
                "recommendation": action,
            }
        )
    total = sum(r["weight"] for r in rows)
    if not total:
        raise ValueError("At least one reviewed requirement is needed")
    literal = sum(r["weight"] for r in rows if r["aliases_found"])
    supported = sum(r["weight"] for r in rows if r["evidence_supported_match"])
    gates = []
    for g in config.get("eligibility", []):
        status = g.get("status", "unknown")
        if status not in {"pass", "fail", "unknown"}:
            raise ValueError("Eligibility must be pass, fail or unknown")
        if not contains(jd, g["jd_quote"]):
            raise ValueError(f"Eligibility quote not found: {g['id']}")
        if status != "unknown" and not g.get("evidence_note", "").strip():
            raise ValueError("Eligibility decision requires evidence note")
        gates.append(dict(g, status=status))
    gate_status = (
        "fail"
        if any(g["status"] == "fail" for g in gates)
        else "unknown"
        if not gates or any(g["status"] == "unknown" for g in gates)
        else "pass"
    )
    return {
        "metric_label": "Reviewed requirement coverage (internal, not an ATS score)",
        "requirement_count": len(rows),
        "weight_denominator": total,
        "literal_weight_matched": literal,
        "evidence_supported_weight_matched": supported,
        "literal_coverage_percent": round(100 * literal / total, 2),
        "evidence_supported_coverage_percent": round(100 * supported / total, 2),
        "eligibility_status_for_configured_gates": gate_status,
        "eligibility": gates,
        "requirements": rows,
        "external_scores": [],
        "limitations": [
            "Manifest is human-curated and may omit JD requirements.",
            "Evidence status is user/reviewer asserted; not independently verified by this program.",
            "Literal matching does not detect negation, context, invisible text, or false claims.",
            "No employer ATS score, shortlist probability, or automatic PDF edits.",
        ],
    }
