# Ten-stage acceptance record

This development branch covers the local implementation tasks. The external evidence for stages 4, 6, 9 and 10 is pending. No user data, paid model calls or live checker submissions were used for this work.

| Stage | Implemented and tested locally | Boundary |
| --- | --- | --- |
| 1 · Factual claims | [Full-source registry](SOURCES.md) stores original bytes, extracted text and immutable review receipts. Complete-line claims, qualifiers, scoped conflicts and changed evidence are checked on reuse. | Authenticity and human review quality remain outside mechanical verification. |
| 2 · Native PDF | [Native search](SOURCE_AND_PDF.md) handles one to five simple Courier pages, named encodings, Tj and single-string TJ, with all-page extraction, pixel checks, crash recovery and version export. | Complex layouts, embedded subsets, proportional fonts and graphics fail closed. |
| 3 · Embeddings | [Semantic text search](LOCAL_MODELS.md) uses an explicit local directory, file and vector digests, a bounded SQLite cache and a restart probe. Tests cover drift, input limits, score comparison and restart. | This objective was tested with offline fixtures. Real CPU inference for the earlier standalone adapter is documented separately. |
| 4 · Local and cloud models | Structured local evidence selection and consent-bound OpenAI requests have offline coverage. [Previous synthetic runs](LIVE_MODEL_VALIDATION.md) cover the standalone local adapters. | New live inference and paid cloud verification are deferred. |
| 5 · Iteration | [Pareto search](MULTIOBJECTIVE.md), deterministic evidence gates, optional semantic weighting, coverage checks, committed rounds, pause, cancel, resume and verified version exports. | Scores are internal heuristics. Timing checks occur at bounded work boundaries. |
| 6 · External ATS | [Manual checkers](EXTERNAL_CHECKERS.md) retain provider, label, unchanged JD, hashes, quota status and measurement provenance. | No authorized live scoring interface or verified provider measurement is available. |
| 7 · Dashboard | [Guided profile and document editing](EDITING.md), protected citations, PDF page pairs, DOCX and LaTeX substitutions, exact diff, private jobs and download checks. | Single-user loopback only. DOCX and LaTeX layout require visual review. |
| 8 · Benchmarks | [22 synthetic cases](BENCHMARKS.md) across seven fields include multilingual terms, negative clauses, instruction-like input, alternatives and eligibility. | Fixtures measure regressions. No licensed real-world evaluation corpus was used. |
| 9 · Packaging | Wheel and sdist build, fresh installation, installed optimizer and native PDF smoke, dependency audit, type checks, CI definitions for Linux, Windows and macOS. | PyPI ownership, availability and authorization are unverified. No new release or tag. |
| 10 · Outcomes | [Private journal](OUTCOME_ANALYTICS.md) records revisions, cohorts, context counts, known and unknown denominators, observed rates and Wilson intervals. | Voluntary real-world data is absent. No causal effect or hiring estimate. |

## Reproduce the local checks

Use Python 3.13, Poppler and a complete Git checkout. Follow [CONTRIBUTING.md](../CONTRIBUTING.md) for setup. The browser check needs Chromium and the browser extra. The container restart test needs a local Docker daemon.

```sh
python -m pytest -q --cov=resumeforge
ruff check .
python scripts/quality_audit.py
resumeforge benchmark --cases examples/industry_benchmarks.json
python -m build
python scripts/installed_smoke.py
python scripts/dashboard_smoke.py
docker build -t resumeforge .
python scripts/docker_smoke.py
```

See [the development checkpoint](../PROGRESS.md) for measured results and [the roadmap](../ROADMAP.md) for the outstanding evidence.
