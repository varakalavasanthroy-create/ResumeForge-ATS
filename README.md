# ResumeForge ATS
A local workbench for comparing a resume with the full job description and adding relevant, attributed evidence. The internal index measures coverage of recognized requirement groups. It cannot establish hiring probability, general eligibility or the score an employer uses.

## Install and try it
Use Python 3.11+ in a virtual environment. Run these commands from the extracted source directory.

```sh
python -m pip install -e '.[dev]'
python -m pytest --cov=resumeforge
resumeforge analyze --resume examples/resume.txt --jd examples/jd.txt --manifest examples/manifest.json
resumeforge optimize --resume examples/resume.txt --jd examples/optimization-jd.txt --evidence examples/evidence.json --output private/demo
resumeforge verify --resume examples/resume.txt --jd examples/optimization-jd.txt --evidence examples/evidence.json --output private/demo
resumeforge serve
```

Open http://127.0.0.1:8000 for the text dashboard, or /docs for the POST /analyze and /optimize schemas. Docker users can run `docker compose up --build`. Synchronous analysis uses temporary storage. Background dashboard jobs keep private local checkpoints and reports. See [dashboard controls, storage and measured browser checks](docs/DASHBOARD.md).

## Optimization
```mermaid
flowchart LR
  R[Resume] --> P[Extract text]
  J[Unchanged job description] --> A[Identify requirement groups]
  P --> S[Score coverage]
  A --> S
  E[Scoped evidence records] --> C[Select candidate statements]
  S --> C
  C --> V[Reconstruct and check candidate]
  V --> H[Keep best and checkpoint]
  H --> C
  H --> O[Resume and report]
```

A local seeded search appends verbatim evidence in a separate section with its scope. It can select a project statement about finite element analysis when a job requests FEA. It cannot certify the truth of an original resume or authenticate a supporting document. Review the ledger yourself. An unsupported status cannot supply a new claim. Inspect unclassified JD language and use a reviewed manifest for hard eligibility gates. A line can contain both recognized skills and unrecognized qualifications. A keyword hit can reflect interest or negation.

The synthetic engineering case starts at one of three groups and ends at two of three. SQL has no backing evidence. See [iteration history](examples/optimization-report.json) and [result](examples/optimized.txt). Zero external measurements were performed.

Run `resumeforge optimize --help` for limits and `--config` for JSON overrides. Use the same inputs and config with `resume-run` after interruption. Use `rollback --version 0` with the same arguments to export the baseline into the output directory. Defaults are 95 internal points, 50 rounds, five variants, five stagnant rounds, one worker and zero API spend.

## Worked example: what actually increases the score

Compare the same [synthetic resume](examples/resume.txt) with the same [synthetic job description](examples/optimization-jd.txt), before and after adding a statement from the [evidence ledger](examples/evidence.json).

| Recognized requirement group | Before | After |
| --- | --- | --- |
| Python | Matched | Matched |
| FEA (finite element analysis) | Unmatched | Matched by a scoped project statement |
| SQL | Unmatched | Unmatched; no supporting evidence |

The internal index for this example is **100 × matched recognized groups ÷ total recognized groups**. Coverage went from **1/3 (33.33%)** to **2/3 (66.67%)**. The added project statement already existed in the evidence ledger; the optimizer made that evidence visible on the resume. Repeating keywords does not add a second match for the same group. Review matches for context: a hit is not proof of proficiency, and the index excludes unsupported or unrecognized job-description language from its scoring model. See the [optimized resume](examples/optimized.txt) and [before/after report](examples/optimization-report.json).

This is an **internal coverage index**, not a score from a third-party checker or an employer. To measure an external change, scan the original and revised resumes against the **same unchanged job description**, using the **same checker and score category**; record both results and input hashes. Compare academic and other hard eligibility requirements separately. Keep real resumes, confidential job descriptions, and private score evidence out of the public repository.

## Source citations and restricted native PDF editing

Document-supported and verified claims require a scoped citation with exact text offsets and a SHA-256 of the source text. User-confirmed claims retain their self-attested status. Explicit contradictory records prevent optimization. See [source checks and native PDF usage](docs/SOURCE_AND_PDF.md).

The separate `python -m resumeforge.pdf_native` CLI supports narrow, text-only standard-Courier PDFs with equal-length ASCII replacements. It checks unchanged text origins and non-target operators, independent Poppler extraction, and rendered pixels outside the approved region. Other layouts are rejected. Automatic optimization in strict mode still returns the original bytes.

## Opt-in local semantic and model suggestions

Use `python -m resumeforge.intelligence semantic` with an explicitly installed local embedding model, or `select` with an installed local Ollama chat model and your evidence ledger. See [local model setup and boundaries](docs/LOCAL_MODELS.md). Sentence Transformers is an optional dependency and loads existing local model directories. Similarity scores and model selections are suggestions. Evidence validation remains authoritative. Default tests use offline mocks and perform no model downloads.

## Multi-objective search and progress

Use `resumeforge optimize --policy multiobjective` with your normal resume, JD, evidence and output arguments to enable weighted coverage, readability and brevity objectives. Inspect the separate metrics and Pareto history in the report. Read committed progress with `resumeforge progress --checkpoint private/multi/checkpoint.sqlite`. See [objective formulas, budgets and checkpoint compatibility](docs/MULTIOBJECTIVE.md). Coverage-only search stays the default.

## Synthetic industry benchmarks

Run `resumeforge benchmark --cases examples/industry_benchmarks.json --output private/benchmark.json` from the current source checkout. Eleven functional cases cover seven industries, alternatives, interest-only wording and unknown/failed eligibility. CI records actual results and preserves JSON artifacts. See [benchmark definitions and limits](docs/BENCHMARKS.md). These fixtures establish regression behavior only.

## Documents and privacy
TXT, native text PDF and DOCX are supported CLI inputs. Image-only files require separate review. Strict binary mode returns the identical original file, with no native text-stream edits. Explicit text mode produces TXT. Keep confidential inputs and outputs in your own access-controlled directory. CLI databases and reports contain plaintext. Delete the private run directory when you finish. The app sends no resumes to third-party services. Run it as a single-user loopback service.

## Measurements and outcomes
Use `python -m resumeforge.records measurement --db private/journal.sqlite --record measurement.json` for a manually observed provider result. Required fields include both input hashes, provider, label, score, status, timestamp with timezone, filename and evidence reference. Successful measurements use status completed. Error and quota events use a null score. The application command accepts a dated application with employer, role, outcome, both hashes and an optional explicit shortlisted flag. The summary command reports known outcomes and their denominator. Observational conversion rates have confounding variables.

See [progress and limitations](PROGRESS.md) and [third-party notices](THIRD_PARTY_NOTICES.md). Contributions should include a synthetic regression case and pass the tests and Ruff. Report security concerns privately to the maintainer. The source is distributed under the [MIT license](LICENSE).
