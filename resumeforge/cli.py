import argparse
import json
import sys
from dataclasses import fields
from pathlib import Path

from . import sources
from .engine import audit, digest, extract
from .optimizer import Config, metrics, optimize, render, validate, verify


def main(argv=None):
    parser = argparse.ArgumentParser(prog="resumeforge")
    sub = parser.add_subparsers(dest="action", required=True)
    sources.add_commands(sub)
    sub.add_parser("serve")
    prep = sub.add_parser("prepare", help="Draft evidence-based application materials")
    for name in ("jd", "evidence", "output"):
        prep.add_argument("--" + name, type=Path, required=True)
    prep.add_argument("--require-sources", action="store_true")
    analytics = sub.add_parser("analytics")
    analytics.add_argument("--db", type=Path, required=True)
    benchmark = sub.add_parser("benchmark")
    benchmark.add_argument("--cases", type=Path, required=True)
    benchmark.add_argument("--output", type=Path)
    progress = sub.add_parser("progress")
    progress.add_argument("--checkpoint", type=Path, required=True)
    for action in (
        "analyze",
        "eligibility",
        "optimize",
        "resume-run",
        "verify",
        "rollback",
    ):
        cmd = sub.add_parser(action)
        cmd.add_argument("--resume", type=Path, required=True)
        cmd.add_argument("--jd", type=Path, required=True)
        cmd.add_argument("--manifest", type=Path)
        cmd.add_argument("--evidence", type=Path)
        cmd.add_argument("--output", "--out", type=Path)
        if action in ("optimize", "resume-run", "verify", "rollback"):
            cmd.add_argument("--config", type=Path)
            cmd.add_argument("--semantic-model", type=Path)
            cmd.add_argument("--semantic-weight", type=float)
            cmd.add_argument("--require-sources", action="store_true")
            cmd.add_argument(
                "--preserve-layout",
                choices=("strict", "text", "native"),
                default="strict",
            )
            for field, flag in zip(
                fields(Config),
                (
                    "target-score",
                    "max-iterations",
                    "candidates-per-round",
                    "patience",
                    "min-gain",
                    "max-seconds",
                    "seed",
                    "max-cost",
                    "policy",
                    "coverage-weight",
                    "readability-weight",
                    "brevity-weight",
                    "max-evaluations",
                    "beam-width",
                ),
                strict=True,
            ):
                cmd.add_argument("--" + flag, dest=field.name, type=field.type)
            if action == "rollback":
                cmd.add_argument("--version", type=int, required=True)
    args = list(sys.argv[1:] if argv is None else argv)
    if "--resume" in args and args[0].startswith("--"):
        args.insert(0, "analyze")
    a = parser.parse_args(args)
    if a.action == "serve":
        import uvicorn

        uvicorn.run(
            "resumeforge.api:app", host="127.0.0.1", port=8000, access_log=False
        )
        return
    try:
        if a.action in {"source-add", "source-approve"}:
            sources.command(a)
            return
        if a.action == "prepare":
            from .preparation import materials

            facts = json.loads(a.evidence.read_text(encoding="utf-8"))
            if a.require_sources and any(not sources.registered(item) for item in facts):
                raise ValueError("Every claim requires a registered source")
            packet = materials(extract(a.jd), facts)
            a.output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with a.output.open("x", encoding="utf-8") as file:
                json.dump(packet, file, indent=2, ensure_ascii=False)
            return
        if a.action == "analytics":
            from .analytics import read_analytics

            print(json.dumps(read_analytics(a.db), indent=2))
            return
        if a.action == "benchmark":
            from .benchmark import run_benchmark

            result = run_benchmark(a.cases)
            if a.output:
                a.output.parent.mkdir(parents=True, exist_ok=True)
                with a.output.open("x") as target:
                    json.dump(result, target, indent=2)
            print(json.dumps(result, indent=2))
            if result["passed"] != result["case_count"]:
                parser.exit(1, "Synthetic benchmark expectations failed\\n")
            return
        if a.action == "progress":
            from .progress import read_progress

            print(json.dumps(read_progress(a.checkpoint), indent=2))
            return
        original, jd = extract(a.resume), extract(a.jd)
        hashes = {"resume": digest(a.resume), "jd": digest(a.jd)}
        if a.action in ("analyze", "eligibility"):
            result = (
                audit(original, jd, json.loads(a.manifest.read_text()))
                if a.manifest
                else metrics(original, jd)
            )
            result.setdefault("eligibility_status_for_configured_gates", "unknown")
            result["sha256"] = hashes
            if a.output:
                a.output.parent.mkdir(parents=True, exist_ok=True)
                with a.output.open("x") as f:
                    json.dump(result, f, indent=2)
            print(json.dumps(result, indent=2))
            return
        if not a.output:
            raise ValueError("--output directory required")
        config = json.loads(a.config.read_text()) if a.config else {}
        config.update(
            {
                f.name: getattr(a, f.name)
                for f in fields(Config)
                if getattr(a, f.name) is not None
            }
        )
        cfg = Config(**config)
        facts = json.loads(a.evidence.read_text()) if a.evidence else []
        if a.require_sources:
            if any(not sources.registered(item) for item in facts):
                raise ValueError("Every claim requires a registered source")
            hashes["sources"] = sources.SCHEME
        a.output.mkdir(parents=True, exist_ok=True)
        strict = a.resume.suffix.lower() != ".txt" and a.preserve_layout == "strict"
        native = a.preserve_layout == "native"
        suffix = ".pdf" if native else (a.resume.suffix.lower() if strict else ".txt")
        best = a.output / ("best" + suffix)
        db = a.output / "checkpoint.sqlite"
        report = a.output / "report.json"
        protected = {
            p.resolve() for p in (a.resume, a.jd, a.evidence, a.config, a.manifest) if p
        }
        destinations = [best, db, report]
        if a.action == "rollback":
            destinations.append(a.output / f"version-{a.version}{suffix}")
        if any(p.resolve() in protected or p.is_symlink() for p in destinations):
            raise ValueError("Output conflicts with an input or symbolic link")
        if a.action != "optimize" and not db.is_file():
            raise ValueError("Checkpoint missing")
        if a.action == "optimize" and any(p.exists() for p in destinations):
            raise ValueError("Choose a fresh output directory or use resume-run")
        if a.semantic_model is not None or a.semantic_weight is not None:
            from .multiobjective import optimize_multi
            from .semantic_search import SemanticObjective

            if not a.semantic_model or cfg.policy != "multiobjective" or native or strict:
                raise ValueError("Semantic scoring requires --semantic-model, "
                                 "--policy multiobjective and text output")
            result = optimize_multi(
                original, jd, facts, cfg, db, hashes, resume=a.action == "resume-run",
                semantic=SemanticObjective(a.semantic_model, a.semantic_weight),
            )
            payload = result["text"].encode()
        elif native:
            from .native_search import search

            result, payload = search(
                a.resume,
                original,
                jd,
                facts,
                cfg,
                db,
                hashes,
                a.action,
                getattr(a, "version", None),
            )
        else:
            result = optimize(
                original,
                jd,
                facts,
                cfg,
                db,
                hashes,
                strict,
                resume=a.action == "resume-run",
            )
            payload = a.resume.read_bytes() if strict else result["text"].encode()
        if digest(a.resume) != hashes["resume"] or digest(a.jd) != hashes["jd"]:
            raise ValueError("Input changed")
        if a.action == "verify":
            if best.read_bytes() != payload or (
                not native
                and not verify(result["text"], original, result["ids"], facts)
            ):
                raise ValueError("Artifact verification failed")
            print("Verified against inputs and scoped evidence")
            return
        if a.action == "rollback":
            if not 0 <= a.version < len(result["versions"]):
                raise ValueError("Unknown version")
            payload = (
                payload
                if native
                else (
                    a.resume.read_bytes()
                    if strict
                    else render(
                        original, result["versions"][a.version], validate(facts)
                    ).encode()
                )
            )
            with destinations[-1].open("xb") as f:
                f.write(payload)
            return
        best.write_bytes(payload)
        if extract(best) != result["text"]:
            raise ValueError("Output parsing changed")
        report.write_text(json.dumps(result, indent=2))
        print(
            json.dumps(
                {
                    "baseline": result["baseline"]["internal_index"],
                    "best": result["best"]["internal_index"],
                    "stop": result["stop"],
                    "externally_verified": False,
                }
            )
        )
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(2, f"ResumeForge: {exc}\n")


if __name__ == "__main__":
    main()
