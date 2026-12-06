# ResumeForge ATS

A local resume workbench with evidence gates, reproducible optimization and separate internal and external measurements. It supports candidates across industries through scoped evidence records and an extensible skill taxonomy.

**Status: verified MVP / prerelease.** A high internal index does not establish eligibility, an employer's ATS score or a hiring probability. Source support is checked mechanically; document authenticity and factual truth still require human review.

## Install and run

Use Python 3.11–3.13 in a virtual environment. From a source checkout:

~~~sh
python -m venv .venv
# Activate .venv using your shell's activation command.
python -m pip install -e '.[dev]'
python -m pytest --cov=resumeforge
resumeforge serve
~~~

Open http://127.0.0.1:8000 for the dashboard and http://127.0.0.1:8000/docs for OpenAPI. The server is intended for one local user. No paid service is needed for the core workflow.

The [GitHub release](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/releases/tag/v0.3.0) supplies a wheel, sdist, checksums, measured reports, screenshot and synthetic PDF examples. PyPI publication has not been authorized or configured.

## What works

| Area | Implemented behavior |
| --- | --- |
| Ingestion | Local PDF, DOCX and UTF-8 TXT extraction with byte, archive, page, memory and time bounds |
| Evidence | Scoped immutable candidate reconstruction, exact source-text spans/hashes, qualification context and explicit contradiction gates |
| Eligibility | Reviewed unchanged-JD quotes with pass/fail/unknown gates; unknown is separate from failure |
| Matching | Literal groups, supported alternatives, context exclusions, optional embedding cosine suggestions |
| Optimization | Seeded coverage search or explicit weighted multi-objective/Pareto search, deduplication, budgets, best retention and checkpoints |
| Local AI | Existing local Sentence Transformers models and loopback Ollama embeddings/evidence-ID selection; real synthetic inference verified |
| Cloud AI | Separate disabled-by-default OpenAI adapter, exact-request consent and bounded attempts; mocked only |
| PDF preservation | Separate native editor for restricted one-to-five-page Courier-family PDFs with independent all-page text/render checks |
| Dashboard | Local file upload, actual progress, pause/cancel/resume, comparisons, downloads and verified version export |
| Career records | Revision-checked evidence profile, application events, hash-bound manual checker receipts and observed outcome analytics |
| Release QA | Python matrix, branch/subprocess coverage, lint, types, advisory/static/secret scans, browser and container restart tests |

The automatic optimizer appends verbatim attributed evidence. It does not invent achievements or freely rewrite factual claims. Similarity and model selections remain suggestions and cannot promote unverified evidence into professional experience.

## Try a synthetic optimization

~~~sh
resumeforge analyze --resume examples/resume.txt --jd examples/jd.txt --manifest examples/manifest.json
resumeforge optimize --resume examples/resume.txt --jd examples/optimization-jd.txt --evidence examples/evidence.json --policy multiobjective --output private/demo
resumeforge verify --resume examples/resume.txt --jd examples/optimization-jd.txt --evidence examples/evidence.json --policy multiobjective --output private/demo
resumeforge progress --checkpoint private/demo/checkpoint.sqlite
~~~

The synthetic example improves recognized requirement coverage from **1/3 (33.33%)** to **2/3 (66.67%)** by adding an existing scoped FEA statement. SQL remains unsupported. The search stops at its evidence ceiling, below the configured target. [Before/after report](examples/optimization-report.json) · [selected text](examples/optimized.txt).

The default CLI policy is coverage. The dashboard's editable settings initially select multi-objective search. Its index combines coverage, a line-length readability heuristic and a brevity heuristic. These metrics are shown separately. Defaults are target 95, fifty rounds, five variants, patience five, seed 42 and zero paid calls. Limits and weights are configurable through flags, JSON and dashboard settings. See [formulas and checkpoint compatibility](docs/MULTIOBJECTIVE.md).

Use the original inputs and configuration with resume-run to continue a paused/interrupted checkpoint. Use rollback --version N to export a verified historical version separately. The dashboard's controls distinguish a requested pause/cancel from an acknowledged checkpoint.

## Architecture

~~~mermaid
flowchart LR
    D[Untrusted local documents] --> I[Bounded ingestion worker]
    J[Complete unchanged JD] --> M[Requirement matching]
    I --> M
    E[Scoped evidence and source spans] --> G[Factual gates]
    M --> C[Python optimization controller]
    G --> C
    C --> V[Candidate verification]
    V --> S[Separate objectives and Pareto selection]
    S --> H[SQLite checkpoints and versions]
    H --> C
    H --> U[CLI / FastAPI / local dashboard]
    U --> A[Private applications and manual receipts]
~~~

~~~mermaid
flowchart TD
    B[Hash and assess baseline] --> O[Find supported deficiencies]
    O --> R[Generate distinct evidence selections]
    R --> F{Factual and document gates pass?}
    F -- No --> X[Reject and record]
    F -- Yes --> Q[Measure separate internal objectives]
    Q --> K{Defensible improvement?}
    K -- Yes --> P[Retain best and checkpoint]
    K -- No --> X
    P --> T{Target, ceiling or budget reached?}
    X --> T
    T -- No --> O
    T -- Yes --> Z[Report actual best and stopping reason]
~~~

## Document and model boundaries

CLI strict mode returns identical original PDF/DOCX bytes when an automatic edit cannot be proved safe. Explicit --preserve-layout text produces TXT. The separate native PDF editor clones the source and changes one complete Tj or single-string TJ operand. It requires equal ASCII length/width, source-backed scope, supported font resources and geometry, independent Poppler extraction and zero changed pixels outside the approved region on every page. Embedded subsets, proportional fonts, graphics, annotations and arbitrary layouts are rejected. It never rasterizes an optimized resume.

Poppler's pdftotext and pdftoppm must be installed for native verification. See [source and PDF limits](docs/SOURCE_AND_PDF.md), [ingestion limits](docs/INGESTION.md), and scripts/pdf_demo.py for a synthetic demonstration. Genuine LaTeX optimization and editable DOCX rewriting remain unimplemented.

Optional semantic dependencies are installed with python -m pip install -e '.[semantic]'. Supply an existing local model directory; runtime loading does not download a model or trust remote code. Ollama requires an explicitly installed local model and a numeric loopback endpoint. See [local setup](docs/LOCAL_MODELS.md) and [actual live validation](docs/LIVE_MODEL_VALIDATION.md). The opt-in QA workflow records public model revisions and digests. [Cloud consent and limitations](docs/CLOUD_MODELS.md) are separate from the zero-cost optimizer.

## External measurements and outcomes

No live ATS checker integration or private upload was performed. [Manual adapters](docs/EXTERNAL_CHECKERS.md) bind receipts to exact resume and unchanged JD hashes. Comparisons require the same provider, score label and JD; keyword count comparisons also require an identical denominator. Errors/quotas retain null scores. Receipt authenticity is user attested.

The career dashboard records actual user-entered outcomes and displays known/unknown denominators, cohort summaries and Wilson intervals. These are observational, with confounding variables and no estimated causal effect. [Career dashboard](docs/CAREER_DASHBOARD.md) · [analytics definitions](docs/OUTCOME_ANALYTICS.md).

## Verification and screenshot

CI runs real synthetic entry points, including the installed CLI, Chromium file upload/optimization/profile/outcome controls and Docker job persistence across restart. It reports measured coverage and eleven synthetic cases across seven industries. These are functional regression benchmarks, not recruiting effectiveness or model accuracy benchmarks. [Ten-stage status and remaining work](docs/PRIORITY_DEVELOPMENT.md) · [benchmark definitions](docs/BENCHMARKS.md).

![Actual dashboard using synthetic inputs](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/releases/download/v0.3.0/dashboard.png)

Release assets contain the exact tested commit, test counts, line/branch coverage, benchmark outputs, security findings and dependency inventory. No illustrative metric is presented as a live provider result.

## Docker and privacy

~~~sh
docker compose up --build
~~~

Compose binds port 8000 to loopback, uses a nonroot user, read-only root, temporary /tmp, one CPU, a 512 MB container limit and a persistent named data volume. Job/career files are plaintext. Keep the private directory and volume access controlled. Delete individual inactive jobs and career records through the dashboard as needed. Logical deletion is not secure erasure, and backups may retain copies. [Detailed storage and controls](docs/DASHBOARD.md).

Resume/JD content is untrusted data, never executable instructions. Cloud and external checker transmission require separate deliberate action. Never commit resumes, receipts, keys or confidential job descriptions. See [security](SECURITY.md), [contributing](CONTRIBUTING.md), [roadmap](ROADMAP.md), [dependency licenses](DEPENDENCIES.md) and [third-party notices](THIRD_PARTY_NOTICES.md). ResumeForge source is [MIT licensed](LICENSE).
