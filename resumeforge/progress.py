"""Read a committed optimizer snapshot without opening input documents."""
import argparse
import json
import sqlite3
from pathlib import Path


def read_progress(db):
    try:
        connection = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True, timeout=2)
    except sqlite3.Error as exc:
        raise ValueError("Cannot read optimizer checkpoint") from exc
    try:
        row = connection.execute("SELECT state FROM snapshot WHERE id=1").fetchone()
        if row is None:
            raise ValueError("Checkpoint contains no optimizer snapshot")
        state = json.loads(row[0])
    except sqlite3.Error as exc:
        raise ValueError("Invalid optimizer checkpoint database") from exc
    finally:
        connection.close()
    history = state["history"]
    accepted = sum(bool(item.get("improvement")) for item in history)
    policy = state.get("policy", "coverage")
    limits = state.get("limits", {})
    best = state.get("selected", {}).get("optimization_index")
    if policy == "coverage":
        scores = [state["baseline"].get("internal_index")]
        scores.extend(item.get("score") for item in history if item.get("improvement"))
        best = max((score for score in scores if score is not None), default=None)
    status = {"Paused": "paused", "Cancelled": "cancelled"}.get(
        state.get("stop"), "completed" if state.get("stop") else "checkpointed")
    return {"status": status,
            "policy": policy, "round": state["round"], "candidates": len(history),
            "accepted_improvements": accepted, "other_candidates": len(history) - accepted,
            "best_optimization_index": best,
            "baseline_coverage": state["baseline"].get("internal_index"),
            "best_coverage": state.get("selected", {}).get("objectives", {}).get("coverage", best),
            "target": limits.get("target"),
            "evaluations": state.get("evaluations"), "pareto_size": len(state.get("pareto", [])),
            "elapsed_seconds": state.get("elapsed"), "stop_reason": state.get("stop"),
            "external_target_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(read_progress(args.checkpoint), indent=2))


if __name__ == "__main__":
    main()
