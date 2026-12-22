"""Local search over immutable, separately attributed evidence statements."""

import hashlib
import json
import random
import re
import sqlite3
import time
from dataclasses import asdict, dataclass

from .context import claim_issues, skill_context
from .engine import contains
from .provenance import verify_ledger

ALIASES = [
    ("finite element analysis", "FEA"),
    ("computational fluid dynamics", "CFD"),
    ("computer aided design", "CAD"),
    ("search engine optimization", "SEO"),
    ("quality assurance", "QA"),
    ("generally accepted accounting principles", "GAAP"),
    ("electronic health records", "EHR"),
    ("project management", "project management"),
    ("Python",),
    ("SQL",),
    ("MATLAB",),
    ("SolidWorks",),
    ("Creo",),
    ("ANSYS",),
    ("Abaqus",),
    ("budgeting",),
    ("clinical research",),
    ("data analysis", "análisis de datos", "analyse de données"),
    ("communication",),
    ("risk management", "gestión de riesgos", "gestion des risques"),
    ("Excel",),
    ("leadership",),
    ("machine learning", "apprentissage automatique", "aprendizaje automático"),
    ("Amazon Web Services", "AWS"),
    ("Kubernetes", "K8s"),
    ("Docker",),
    ("TypeScript",),
    ("JavaScript",),
    ("Power BI",),
    ("Tableau",),
    ("financial modeling", "financial modelling"),
    ("patient care", "atención al paciente"),
    ("supply chain management", "gestión de la cadena de suministro"),
    ("statistical analysis", "análisis estadístico"),
    ("root cause analysis", "RCA"),
    ("Lean Six Sigma",),
]
ACCEPTED = {"VERIFIED", "DOCUMENT_SUPPORTED", "USER_CONFIRMED"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def requirements(jd):
    rows = []
    for line in re.split(r"[;\n]", jd):
        groups = [g for g in ALIASES if any(contains(line, alias) for alias in g)]
        current: list[str] = []
        last_end = None
        spans = []
        for group in groups:
            starts = [
                m.span()
                for term in group
                for m in re.finditer(
                    r"(?<!\w)" + re.escape(term) + r"(?!\w)", line, re.IGNORECASE
                )
            ]
            if starts:
                start, end = min(starts)
                spans.append((start, end, group))
        for start, end, group in sorted(spans):
            if last_end is not None and not re.fullmatch(
                r"\s*(?:or|/)\s*", line[last_end:start], re.IGNORECASE
            ):
                rows.append((line.strip(), tuple(current)))
                current = []
            current.extend(group)
            last_end = end
        if current:
            rows.append((line.strip(), tuple(current)))
    return rows


def eligibility_review(jd):
    """Surface common constraints for explicit review without inferring eligibility."""
    markers = {
        "experience": r"\b\d+\+?\s*(?:years?|yrs?)\b",
        "education": r"\b(?:bachelor|master|phd|degree|gpa|diploma)\b",
        "authorization": r"\b(?:work authori[sz]ation|visa|sponsorship|clearance)\b",
        "credential": r"\b(?:licen[cs]e|certification|certified)\b",
    }
    return [{"category": category, "quote": line.strip(), "status": "unknown"}
            for line in re.split(r"[;\n]", jd) for category, pattern in markers.items()
            if re.search(pattern, line, re.IGNORECASE)]


def metrics(text, jd):
    rows = requirements(jd)
    details = [
        {
            "quote": line,
            "alternatives": list(group),
            "match": any(skill_context(text, a)["supported"] for a in group),
            "context": {a: skill_context(text, a) for a in group},
            "literal": any(contains(text, a) and contains(line, a) for a in group),
        }
        for line, group in rows
    ]
    return {
        "internal_index": round(100 * sum(r["match"] for r in details) / len(rows), 2)
        if rows
        else None,
        "requirements": details,
        "eligibility_review": eligibility_review(jd),
        "unclassified_lines": [
            line
            for line in jd.splitlines()
            if line.strip() and not any(quote in line for quote, _ in rows)
        ],
        "external_scores": [],
        "external_target_verified": False,
    }


@dataclass(frozen=True)
class Config:
    target: float = 95
    rounds: int = 50
    variants: int = 5
    patience: int = 5
    gain: float = 0.01
    seconds: float = 60
    seed: int = 42
    cost: float = 0
    policy: str = "coverage"
    coverage_weight: float = 0.8
    readability_weight: float = 0.1
    brevity_weight: float = 0.1
    max_evaluations: int = 2500
    beam_width: int = 5

    def __post_init__(self):
        import math

        counts = (self.rounds, self.variants, self.patience, self.seed,
                  self.max_evaluations, self.beam_width)
        if any(type(v) is not int for v in counts):
            raise TypeError("Search counts and seed must be integers")
        weights = (self.coverage_weight, self.readability_weight, self.brevity_weight)
        if (self.policy not in {"coverage", "multiobjective"}
                or not 1 <= self.max_evaluations <= 10000
                or not 1 <= self.beam_width <= 50
                or any(type(w) not in (int, float) or not math.isfinite(w) or w < 0 for w in weights)
                or not math.isclose(sum(weights), 1, abs_tol=1e-9)):
            raise ValueError("Invalid optimization policy, weights or evaluation budget")
        if not (
            0 <= self.target <= 100
            and 1 <= self.rounds <= 500
            and 1 <= self.variants <= 50
            and 1 <= self.patience <= 500
            and 0 < self.gain <= 100
            and 0 < self.seconds <= 3600
            and self.cost == 0
        ):
            raise ValueError(
                "Invalid search limits. This backend only supports a zero-cost budget."
            )


def validate(facts):
    registry = {}
    for fact in facts:
        if not isinstance(fact, dict):
            raise TypeError("An evidence record must be an object")
        for key in ("id", "scope", "claim", "status", "source"):
            value = fact.get(key)
            if (
                not isinstance(value, str)
                or not value.strip()
                or not value.isprintable()
            ):
                raise ValueError(
                    "Every evidence record needs printable, single-line fields"
                )
        if fact["id"] in registry:
            raise ValueError("Duplicate evidence ID")
        issues = claim_issues(fact)
        if issues:
            raise ValueError("; ".join(issues))
        registry[fact["id"]] = dict(fact)
    verify_ledger(registry)
    return registry


def render(original, ids, registry):
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate claim")
    extra = []
    for key in ids:
        fact = registry[key]
        if fact["status"] not in ACCEPTED:
            raise ValueError("Unsupported claim")
        extra.append(f"{fact['scope']} — {fact['claim']}")
    return original + ("\n\nSelected evidence\n" + "\n".join(extra) if extra else "")


def verify(candidate, original, ids, facts):
    return candidate == render(original, ids, validate(facts))


def control_request(control):
    if control is None:
        return None
    action = control()
    if action not in (None, "pause", "cancel"):
        raise ValueError("Unknown optimizer control request")
    return {"pause": "Paused", "cancel": "Cancelled"}.get(action)


def optimize(original, jd, facts, config, db, input_hashes=None, strict=False,
             control=None, resume=False):
    if not original.strip() or not jd.strip():
        raise ValueError("Empty input")
    if config.policy == "multiobjective":
        from .multiobjective import optimize_multi
        return optimize_multi(original, jd, facts, config, db, input_hashes, strict, control, resume)
    registry = validate(facts)
    legacy_config = {key: value for key, value in asdict(config).items()
                     if key in {"target", "rounds", "variants", "patience", "gain", "seconds", "seed", "cost"}}
    identity = sha(
        json.dumps(
            [original, jd, facts, legacy_config, input_hashes, strict], sort_keys=True
        ).encode()
    )
    conn = sqlite3.connect(db, timeout=2)
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK(id=1), state TEXT)"
        )
        conn.commit()
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT state FROM snapshot WHERE id=1").fetchone()
        if row:
            state = json.loads(row[0])
            if state["identity"] != identity:
                raise ValueError(
                    "Checkpoint belongs to different inputs or configuration"
                )
        else:
            state = {
                "identity": identity,
                "hashes": input_hashes,
                "ids": [],
                "round": 0,
                "stagnant": 0,
                "history": [],
                "baseline": metrics(original, jd),
                "versions": [[]],
                "seen": [],
                "stop": None,
                "elapsed": 0,
            }

        if row:
            baseline = metrics(original, jd)
            if (state["baseline"]["requirements"] != baseline["requirements"]
                    or state["ids"] != state["versions"][-1]):
                raise ValueError("Checkpoint requirements changed. Start a new run")
            for item in state["history"]:
                if item["improvement"] and item["evidence"] not in registry:
                    raise ValueError("Missing checkpoint evidence")
            for ids in state["versions"]:
                render(original, ids, registry)
        if resume and state["stop"] in {"Paused", "Cancelled"}:
            state["stop"] = None

        def save():
            conn.execute(
                "INSERT OR REPLACE INTO snapshot VALUES(1,?)", (json.dumps(state),)
            )
            conn.commit()

        def score(ids):
            return metrics(render(original, ids, registry), jd)["internal_index"]

        clock = time.monotonic()
        elapsed_before = state["elapsed"]
        while not state["stop"]:
            requested = control_request(control)
            if requested:
                state["stop"] = requested
                break
            ids = state["ids"]
            best = score(ids)
            if best is None:
                state["stop"] = "No recognized requirements"
            elif best >= config.target:
                state["stop"] = "Internal target reached"
            elif strict:
                state["stop"] = "Strict preservation permits byte-identical output only"
            elif state["round"] >= config.rounds:
                state["stop"] = "Round limit"
            elif state["stagnant"] >= config.patience:
                state["stop"] = "No meaningful improvement"
            elif elapsed_before + time.monotonic() - clock >= config.seconds:
                state["stop"] = "Time limit"
            if state["stop"]:
                break
            candidates = [
                k
                for k, f in registry.items()
                if k not in ids and f["status"] in ACCEPTED and score(ids + [k]) > best
            ]
            if not candidates:
                state["stop"] = "Evidence-supported improvement ceiling"
                break
            state["round"] += 1
            random.Random(config.seed + state["round"]).shuffle(candidates)
            winner = None
            for key in candidates[: config.variants]:
                if elapsed_before + time.monotonic() - clock >= config.seconds:
                    state["stop"] = "Time limit"
                    break
                proposal = ids + [key]
                text = render(original, proposal, registry)
                digest = sha(text.encode())
                if digest in state["seen"]:
                    continue
                state["seen"].append(digest)
                passed = (
                    verify(text, original, proposal, facts)
                    and text.encode().decode() == text
                )
                value = score(proposal)
                accepted = passed and value - best >= config.gain
                state["history"].append(
                    {
                        "round": state["round"],
                        "evidence": key,
                        "sha256": digest,
                        "score": value,
                        "gate_passed": passed,
                        "improvement": accepted,
                    }
                )
                if accepted and (winner is None or value > winner[0]):
                    winner = (value, proposal)
            if winner:
                state["ids"] = winner[1]
                state["versions"].append(winner[1])
                state["stagnant"] = 0
            else:
                state["stagnant"] += 1
            state["elapsed"] = elapsed_before + time.monotonic() - clock
            save()
            conn.execute("BEGIN IMMEDIATE")
            latest = json.loads(
                conn.execute("SELECT state FROM snapshot WHERE id=1").fetchone()[0]
            )
            if latest != state:
                raise ValueError("Another process advanced the checkpoint")
        save()
        text = render(original, state["ids"], registry)
        return dict(state, best=metrics(text, jd), text=text)
    finally:
        conn.close()
