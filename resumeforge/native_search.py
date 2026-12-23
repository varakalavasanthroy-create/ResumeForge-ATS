"""Reproducible greedy search over explicitly approved, same-width PDF line edits."""

import hashlib
import json
import math
import re
import sqlite3
import tempfile
import time
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

from .engine import extract
from .multiobjective import objectives
from .optimizer import metrics, validate
from .pdf_native import native_edit


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _score(text, jd, config, words):
    values, weighted = objectives(text, jd, words, config)
    result = metrics(text, jd)
    result["objectives"] = values
    result["optimization_index"] = (
        weighted if config.policy == "multiobjective" else values["coverage"]
    )
    return result


def _better(old, new, gain):
    # A new skill cannot buy the loss of a previously supported requirement.
    return (
        old["internal_index"] is not None
        and new["internal_index"] > old["internal_index"]
        and new["optimization_index"] - old["optimization_index"] >= gain
        and all(
            not a["match"] or b["match"]
            for a, b in zip(old["requirements"], new["requirements"], strict=True)
        )
    )


def _options(facts):
    items = validate(facts)
    options = {}
    for key, fact in items.items():
        if "replaces" not in fact:
            continue
        old = fact["replaces"]
        new = fact["claim"]
        if (
            fact["status"] not in {"DOCUMENT_SUPPORTED", "VERIFIED"}
            or not isinstance(old, str)
            or not old.isascii()
            or not old.isprintable()
            or not new.isascii()
            or len(old) != len(new)
            or old == new
        ):
            raise ValueError(
                "Each native substitution requires distinct equal-width supported text"
            )
        options[key] = fact
    if not 1 <= len(options) <= 50:
        raise ValueError("Native PDF search needs 1–50 explicit replaces entries")
    return options


def _next(text, jd, best, choices, used, config, words, budget):
    count = 0
    ranked = []
    for key, fact in sorted(choices.items()):
        if count >= budget:
            break
        old = fact["replaces"]
        if old in used:
            continue
        if text.splitlines().count(old) != 1:
            raise ValueError("Expected one complete original line for each replacement")
        changed = "".join(
            fact["claim"] + row[len(old) :] if row.rstrip("\r\n") == old else row
            for row in text.splitlines(keepends=True)
        )
        count += 1
        score = _score(changed, jd, config, words)
        if _better(best, score, config.gain):
            ranked.append((-score["optimization_index"], key, changed, score))
    return count, min(ranked) if ranked else None


def search(source, original, jd, facts, config, db, hashes, action, version=None):
    """Reprove each committed decision from the original. Never trust saved PDF bytes."""
    if source.suffix.lower() != ".pdf" or not jd.strip() or not original.strip():
        raise ValueError("Native search requires a PDF and job description")
    options = _options(facts)
    identity = _sha(
        json.dumps(
            ["native-v1", hashes, original, jd, facts, asdict(config)], sort_keys=True
        ).encode()
    )
    words = len(re.findall(r"\w+", original))
    best = _score(original, jd, config, words)
    started = time.monotonic()
    with (
        tempfile.TemporaryDirectory() as tmp,
        closing(sqlite3.connect(db, timeout=2)) as conn,
    ):
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS snapshot(id INTEGER PRIMARY KEY, state TEXT)"
        )
        row = conn.execute("SELECT state FROM snapshot WHERE id=1").fetchone()
        saved = json.loads(row[0]) if row else None
        if saved is None and action != "optimize":
            raise ValueError("Native checkpoint missing")
        if row and (
            not isinstance(saved, dict)
            or saved.get("identity") != identity
            or action == "optimize"
            or type(saved.get("elapsed")) not in {int, float}
            or not math.isfinite(saved["elapsed"])
            or saved["elapsed"] < 0
        ):
            raise ValueError(
                "Native checkpoint belongs to different inputs or configuration"
            )

        def commit():
            conn.execute(
                "INSERT OR REPLACE INTO snapshot VALUES(1,?)", (json.dumps(state),)
            )
            conn.commit()
            conn.execute("BEGIN IMMEDIATE")
            if load() != state:
                raise ValueError("Native checkpoint changed concurrently")

        def load():
            return json.loads(
                conn.execute("SELECT state FROM snapshot WHERE id=1").fetchone()[0]
            )

        state = {
            "identity": identity,
            "policy": "native",
            "limits": asdict(config),
            "hashes": hashes,
            "baseline": best,
            "selected": best,
            "round": 0,
            "evaluations": 1,
            "versions": [[]],
            "history": [],
            "stop": None,
            "elapsed": 0.0,
            "ids": [],
        }
        if saved is None:
            commit()
        elif action in {"verify", "rollback"} and not saved.get("stop"):
            raise ValueError("Resume the incomplete native search before exporting")
        filename = Path(tmp) / "0.pdf"
        with source.open("rb") as src:
            payload = src.read(5_000_001)
        if _sha(payload) != hashes["resume"]:
            raise ValueError("Source changed")
        filename.write_bytes(payload)
        text = original
        used: set[str] = set()
        if saved is not None and (
            not isinstance(saved.get("round"), int)
            or not 0 <= saved["round"] <= len(options)
        ):
            raise ValueError("Invalid native checkpoint round")
        replay = saved["round"] if saved else 0
        while True:
            n = state["round"]
            if saved is not None and n == replay:
                state["elapsed"] = saved["elapsed"]
                if state != {**saved, "stop": None}:
                    raise ValueError("Native checkpoint reconstruction failed")
                started = time.monotonic()
            elapsed = (saved["elapsed"] if saved else 0) + time.monotonic() - started
            candidate = None
            completed = n == replay and saved is not None and saved["stop"] is not None
            if completed and saved is not None:
                elapsed = saved["elapsed"]
            if best["optimization_index"] is None:
                state["stop"] = "No recognized requirements"
            elif best["optimization_index"] >= config.target:
                state["stop"] = "Internal target reached"
            elif n >= config.rounds or state["evaluations"] >= config.max_evaluations:
                state["stop"] = "Evaluation or round limit"
            elif (
                n >= replay
                and elapsed >= config.seconds
                and (not completed or (saved is not None and saved["stop"] == "Time limit"))
            ):
                state["stop"] = "Time limit"
            else:
                count, candidate = _next(
                    text,
                    jd,
                    best,
                    options,
                    used,
                    config,
                    words,
                    config.max_evaluations - state["evaluations"],
                )
                if candidate is None:
                    state["stop"] = "No eligible native improvements"
            if completed and saved is not None:
                if not state["stop"] or state["stop"] != saved["stop"]:
                    raise ValueError("Invalid checkpoint stop reason")
                break
            if state["stop"]:
                if n < replay:
                    raise ValueError("Native checkpoint contains unsupported edits")
                state["elapsed"] = elapsed
                commit()
                break
            if candidate is None:
                raise ValueError("Missing selected candidate")
            _, key, predicted, score = candidate
            fact = options[key]
            destination = Path(tmp) / f"{n + 1}.pdf"
            evidence = native_edit(filename, destination, fact["replaces"], fact)
            text = extract(destination)
            if text != predicted:
                raise ValueError(
                    "Native extraction differs from the selected candidate"
                )
            used.add(fact["replaces"])
            filename, best = destination, score
            state["round"] += 1
            state["evaluations"] += count
            state["selected"] = score
            state["ids"].append(key)
            state["versions"].append(list(state["ids"]))
            state["history"].append(
                {
                    "round": n + 1,
                    "evidence": key,
                    "improvement": True,
                    "score": best["internal_index"],
                    "verification": evidence,
                }
            )
            if n >= replay:
                state["elapsed"] = (
                    (saved["elapsed"] if saved else 0) + time.monotonic() - started
                )
                commit()
        if action == "rollback":
            if type(version) is not int or not 0 <= version < len(state["versions"]):
                raise ValueError("Unknown native version")
            filename = Path(tmp) / f"{version}.pdf"
        return dict(state, best=best, text=text), filename.read_bytes()
