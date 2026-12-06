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

Open http://127.0.0.1:8000 for the text dashboard, or /docs for the POST /analyze and /optimize schemas. Docker users can run `docker compose up --build`. API requests use temporary storage. CLI runs keep local reports and checkpoints.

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

## Documents and privacy
TXT, native text PDF and DOCX are supported CLI inputs. Image-only files require separate review. Strict binary mode returns the identical original file, with no native text-stream edits. Explicit text mode produces TXT. Keep confidential inputs and outputs in your own access-controlled directory. CLI databases and reports contain plaintext. Delete the private run directory when you finish. The app sends no resumes to third-party services. Run it as a single-user loopback service.

## Measurements and outcomes
Use `python -m resumeforge.records measurement --db private/journal.sqlite --record measurement.json` for a manually observed provider result. Required fields include both input hashes, provider, label, score, status, timestamp with timezone, filename and evidence reference. Successful measurements use status completed. Error and quota events use a null score. The application command accepts a dated application with employer, role, outcome, both hashes and an optional explicit shortlisted flag. The summary command reports known outcomes and their denominator. Observational conversion rates have confounding variables.

See [progress and limitations](PROGRESS.md) and [third-party notices](THIRD_PARTY_NOTICES.md). Contributions should include a synthetic regression case and pass the tests and Ruff. Report security concerns privately to the maintainer. The source is distributed under the [MIT license](LICENSE).
