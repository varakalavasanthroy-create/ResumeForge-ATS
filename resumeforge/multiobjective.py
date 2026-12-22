"""Deterministic bounded Pareto search over source-gated evidence additions."""
import hashlib
import json
import random
import re
import sqlite3
import time
from dataclasses import asdict

from .optimizer import ACCEPTED, control_request, metrics, render, validate, verify

SCHEMA = 1


def objectives(text, jd, baseline_words, config):
    measured = metrics(text, jd)
    coverage = measured["internal_index"]
    lines = [line.split() for line in text.splitlines() if line.strip()]
    readability = 100 * sum(min(1, 30 / len(line)) for line in lines) / len(lines)
    words = len(re.findall(r"\w+", text))
    brevity = 100 * min(1, max(1, baseline_words) / max(1, words))
    values = {"coverage": coverage, "readability": round(readability, 6),
              "brevity": round(brevity, 6)}
    weighted = None if coverage is None else (
        config.coverage_weight * coverage + config.readability_weight * readability
        + config.brevity_weight * brevity
    )
    return values, None if weighted is None else round(weighted, 6)


def dominates(a, b):
    keys = tuple(a)
    return all(a[k] >= b[k] for k in keys) and any(a[k] > b[k] for k in keys)


def frontier(entries):
    unique = {entry["sha256"]: entry for entry in entries}
    return sorted(
        [entry for entry in unique.values() if not any(
            other["sha256"] != entry["sha256"] and dominates(other["objectives"], entry["objectives"])
            for other in unique.values()
        )], key=lambda entry: entry["sha256"],
    )


def rank(entry):
    return (entry["optimization_index"], entry["objectives"]["coverage"],
            entry["objectives"]["readability"], entry["objectives"]["brevity"],
            entry["sha256"])


def optimize_multi(original, jd, facts, config, db, input_hashes=None, strict=False,
                   control=None, resume=False, semantic=None):
    if not original.strip() or not jd.strip():
        raise ValueError("Empty input")
    if len(original) > 200_000 or len(jd) > 100_000 or len(facts) > 500:
        raise ValueError("Multi-objective input budget exceeded")
    registry = validate(facts)
    if any(len(f["claim"]) > 4000 for f in registry.values()):
        raise ValueError("Evidence claim exceeds input budget")
    started = time.monotonic()
    words = len(re.findall(r"\w+", original))
    identity = hashlib.sha256(json.dumps(
        [original, jd, facts, asdict(config), input_hashes, strict], sort_keys=True
    ).encode()).hexdigest()

    def entry(ids):
        ids = sorted(ids)
        text = render(original, ids, registry)
        if not verify(text, original, ids, facts):
            raise ValueError("Candidate failed factual reconstruction")
        values, utility = objectives(text, jd, words, config)
        if semantic is not None:
            values["semantic"] = semantic.score(ids)
            if utility is not None:
                utility = round((1 - semantic.weight) * utility
                                + semantic.weight * values["semantic"], 6)
        return {"ids": ids, "sha256": hashlib.sha256(text.encode()).hexdigest(),
                "objectives": values, "optimization_index": utility}

    conn = sqlite3.connect(db, timeout=2)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY CHECK(id=1), state TEXT)")
        conn.commit()
        conn.execute("BEGIN IMMEDIATE")
        if semantic is not None:
            semantic.prepare(conn, original, jd, registry)
            identity = hashlib.sha256(json.dumps([identity, semantic.identity],
                                                  sort_keys=True).encode()).hexdigest()
        baseline = entry([])
        row = conn.execute("SELECT state FROM snapshot WHERE id=1").fetchone()
        if row:
            state = json.loads(row[0])
            if state.get("identity") != identity or state.get("schema") != SCHEMA:
                raise ValueError("Checkpoint belongs to different inputs, policy or schema")
            if (state["baseline"]["requirements"] != metrics(original, jd)["requirements"]
                    or state["ids"] != state["selected"]["ids"]
                    or state["ids"] != state["versions"][-1]
                    or state.get("semantic") != getattr(semantic, "identity", None)):
                raise ValueError("Checkpoint selection or semantic identity changed")
            if semantic is not None:
                for item in state["history"]:
                    candidate = entry(item["ids"])
                    if any(candidate[k] != item[k] for k in candidate):
                        raise ValueError("Checkpoint semantic comparison changed")
            for record in state["pareto"] + [state["selected"]]:
                if entry(record["ids"]) != record:
                    raise ValueError("Checkpoint candidate verification failed")
            for version in state["versions"]:
                entry(version)
        else:
            state = {"schema": SCHEMA, "identity": identity, "hashes": input_hashes,
                     "policy": "multiobjective", "limits": asdict(config), "selected": baseline, "pareto": [baseline],
                     "ids": [], "round": 0, "stagnant": 0, "history": [], "versions": [[]],
                     "seen": [baseline["sha256"]], "evaluations": 1,
                     "baseline": metrics(original, jd), "stop": None, "elapsed": 0}
            if semantic is not None:
                state["semantic"] = semantic.identity
        if resume and state["stop"] in {"Paused", "Cancelled"}:
            state["stop"] = None
        prior_elapsed = state["elapsed"]
        was_finished = bool(state["stop"])

        def save():
            conn.execute("INSERT OR REPLACE INTO snapshot VALUES(1,?)", (json.dumps(state),))
            conn.commit()

        def stop_reason():
            if baseline["optimization_index"] is None:
                return "No recognized requirements"
            if state["selected"]["optimization_index"] >= config.target:
                return "Configured internal multi-objective target reached"
            if strict:
                return "Strict preservation permits byte-identical output only"
            if state["round"] >= config.rounds:
                return "Round limit"
            if state["stagnant"] >= config.patience:
                return "No meaningful improvement"
            if state["evaluations"] >= config.max_evaluations:
                return "Evaluation budget reached"
            if prior_elapsed + time.monotonic() - started >= config.seconds:
                return "Time limit"
            return None

        while not state["stop"]:
            state["stop"] = control_request(control) or stop_reason()
            if state["stop"]:
                break
            selected_before = state["selected"]
            parents = sorted(state["pareto"], key=rank, reverse=True)[:config.beam_width]
            proposals = [(parent, key) for parent in parents for key in sorted(registry)
                         if key not in parent["ids"] and registry[key]["status"] in ACCEPTED]
            random.Random(config.seed + state["round"] + 1).shuffle(proposals)
            state["round"] += 1
            round_entries = []
            evaluated = 0
            for parent, key in proposals:
                requested = control_request(control)
                if requested:
                    state["stop"] = requested
                    break
                if evaluated >= config.variants:
                    break
                if state["evaluations"] >= config.max_evaluations:
                    state["stop"] = "Evaluation budget reached"
                    break
                if prior_elapsed + time.monotonic() - started >= config.seconds:
                    state["stop"] = "Time limit"
                    break
                candidate_ids = sorted(parent["ids"] + [key])
                text = render(original, candidate_ids, registry)
                digest = hashlib.sha256(text.encode()).hexdigest()
                if digest in state["seen"]:
                    continue
                candidate = entry(candidate_ids)
                state["seen"].append(digest)
                state["evaluations"] += 1
                evaluated += 1
                coverage = candidate["objectives"]["coverage"]
                eligible = coverage > parent["objectives"]["coverage"]
                nonregression = coverage >= state["selected"]["objectives"]["coverage"]
                gain = candidate["optimization_index"] - state["selected"]["optimization_index"]
                improves = eligible and nonregression and gain >= config.gain
                state["history"].append({
                    "round": state["round"], "ids": candidate_ids, "sha256": digest,
                    "score": coverage, "optimization_index": candidate["optimization_index"],
                    "objectives": candidate["objectives"], "gate_passed": True,
                    "improvement": improves, "coverage_nonregression": nonregression,
                    "weighted_gain": gain, "minimum_gain": config.gain,
                    "reason": "Supported requirement gain" if eligible else "No new requirement coverage",
                })
                if eligible:
                    round_entries.append(candidate)
                    if improves:
                        state["selected"] = candidate
                        state["ids"] = candidate_ids
                        state["versions"].append(candidate_ids)
            if round_entries:
                state["pareto"] = frontier(state["pareto"] + round_entries)
            if state["selected"]["sha256"] != selected_before["sha256"]:
                state["stagnant"] = 0
            else:
                state["stagnant"] += 1
            if evaluated == 0 and not state["stop"]:
                state["stop"] = "Evidence-supported improvement ceiling"
            state["elapsed"] = prior_elapsed + time.monotonic() - started
            save()
            conn.execute("BEGIN IMMEDIATE")
            recorded = json.loads(conn.execute("SELECT state FROM snapshot WHERE id=1").fetchone()[0])
            if recorded != state:
                raise ValueError("Another process advanced the checkpoint")
        if not was_finished:
            state["elapsed"] = prior_elapsed + time.monotonic() - started
        save()
        text = render(original, state["ids"], registry)
        result = metrics(text, jd)
        result["optimization_index"] = state["selected"]["optimization_index"]
        result["objectives"] = state["selected"]["objectives"]
        result["optimization_index_label"] = "Weighted internal heuristic"
        return dict(state, best=result, text=text)
    finally:
        conn.close()
