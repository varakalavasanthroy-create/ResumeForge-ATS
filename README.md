<h1 align="center">
  <img src="docs/images/resumeforge.svg" width="100%" alt="ResumeForge ATS — local resume workbench">
</h1>

<p align="center">
  <a href="#quick-start"><strong>Quick start</strong></a> ·
  <a href="#run-the-example">CLI</a> ·
  <a href="docs/DASHBOARD.md">Dashboard</a> ·
  <a href="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/releases/tag/v0.3.0">v0.3.0</a> ·
  <a href="LICENSE">MIT</a>
</p>

**ResumeForge ATS** helps you tailor a resume to a job description using facts you can back up. Run it locally, see which requirements match, and review the exact text the optimizer adds. The core workflow needs no API key or paid service.

## One project, one new match

The [sample job](examples/optimization-jd.txt) asks for Python and finite element analysis (FEA), with SQL preferred. The [resume](examples/resume.txt) already lists Python. A [project record](examples/evidence.json) supplies the missing FEA experience.

![Dashboard comparison of the synthetic resume before and after adding the beam project’s finite element analysis statement](docs/images/comparison.png)

**Coverage goes from 1 of 3 to 2 of 3.** SQL stays unmatched because there’s no evidence for it. The optimizer stops there, even with a target of 95. [Inspect the report](examples/optimization-report.json) · [Read the selected text](examples/optimized.txt)

> [!IMPORTANT]
> Coverage measures the share of recognized requirements that match. It cannot predict an employer’s ATS score or a hiring decision. Eligibility checks run separately. Review the original sources for accuracy and authenticity.

## Quick start

Use **Python 3.11–3.13** and Git. The [v0.3.0 prerelease](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/releases/tag/v0.3.0) includes a wheel, source archive, checksums and test reports. To run from source on macOS or Linux, use the following commands.

```sh
git clone https://github.com/varakalavasanthroy-create/ResumeForge-ATS.git
cd ResumeForge-ATS
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
resumeforge serve
```

On Windows, use `py -3.12 -m venv .venv` and `.\.venv\Scripts\Activate.ps1` in PowerShell for the two environment steps.

**Keep the dashboard on loopback.** This single-user service stores jobs and career records in plaintext. Protect the `private/` directory, Docker volume and backups.

Open the [dashboard](http://127.0.0.1:8000) or [API docs](http://127.0.0.1:8000/docs). To try the example above, load `examples/resume.txt`, wait for extraction, then load `examples/optimization-jd.txt`. Paste the contents of `examples/evidence.json` into **Career evidence** and select **Start optimization**.

<details>
<summary><strong>Docker and local storage</strong></summary>

From the repository root, run `docker compose up --build` and open the same dashboard URL. Compose binds to loopback and runs as a nonroot user with a read-only root filesystem, one CPU, a 512 MB limit and a persistent data volume.

Deleting inactive jobs or records from the dashboard does not securely erase copies. See [storage and controls](docs/DASHBOARD.md).

</details>

## Run the example

![A beam with a finite element mesh connects to a highlighted line on a resume](docs/images/beam-project.webp)

*AI illustration of the [beam project](examples/evidence.json). The optimizer copies the project’s exact statement into the resume.*

From the activated environment, use a fresh output directory for each new run.

```sh
resumeforge optimize \
  --resume examples/resume.txt \
  --jd examples/optimization-jd.txt \
  --evidence examples/evidence.json \
  --policy multiobjective \
  --output private/demo
```

| Output in `private/demo/` | What to inspect |
| --- | --- |
| `best.txt` | Original resume plus the selected claim, attributed to its project |
| `report.json` | Matched requirements, candidate history and stopping reason |
| `checkpoint.sqlite` | Committed rounds and saved versions for recovery |

<details>
<summary><strong>Verify the result, inspect progress or resume a run</strong></summary>

```sh
resumeforge verify \
  --resume examples/resume.txt \
  --jd examples/optimization-jd.txt \
  --evidence examples/evidence.json \
  --policy multiobjective \
  --output private/demo

resumeforge progress --checkpoint private/demo/checkpoint.sqlite
```

Verification should print `Verified against inputs and scoped evidence`. Use the same inputs, policy and output path with `resume-run` to continue an interrupted search. Use `rollback --version 0` with those arguments to export the baseline separately. [Checkpoint rules](docs/MULTIOBJECTIVE.md)

To try a separate eligibility review, run the example with its reviewed manifest.

```sh
resumeforge analyze --resume examples/resume.txt --jd examples/jd.txt --manifest examples/manifest.json
```

A missing answer stays `unknown`. The sample’s grade requirement fails because one reported GPA is below the stated minimum.

</details>

## How selection works

![The sample has two gaps. Project evidence supports FEA, so the optimizer adds that statement and leaves SQL unmatched.](docs/images/evidence-flow.svg)

1. **Review the inputs.** Extract text from a PDF, DOCX or UTF-8 TXT file and compare it with the complete job description. Confirm the reading order and any qualifications in the source.
2. **Check each claim.** Document-supported records must match the cited source span and scope. The optimizer rejects explicit contradictions and appends selected claims verbatim. User-confirmed claims remain self-attested.
3. **Compare versions.** The CLI defaults to requirement coverage. The dashboard starts with a weighted index of 80% coverage, 10% line readability and 10% brevity. [See the formulas and search limits](docs/MULTIOBJECTIVE.md).
4. **Keep the best result.** Pause, resume or cancel a job, compare the exact diff, then download the selected text and report. You can export an earlier version separately.

<details>
<summary><strong>Architecture and search defaults</strong></summary>

```mermaid
flowchart TD
    A[Local documents] --> B[Bounded text extraction]
    B --> C[Requirement matching]
    J[Unchanged job description] --> C
    D[Scoped evidence] --> E[Citation and contradiction checks]
    C --> F[Candidate search]
    E --> F
    F --> G[Verify and rank candidates]
    G --> H[(SQLite checkpoints)]
    H -->|Next round| F
    H --> I[CLI and local dashboard]
```

The search starts with seed 42, up to 50 rounds, five variants per round, patience of five rounds and zero paid calls. The multi-objective policy tracks the Pareto frontier and keeps coverage from regressing. [Search configuration](docs/MULTIOBJECTIVE.md) · [Job lifecycle](docs/LIVE_JOBS.md)

</details>

<details>
<summary><strong>Document formats, optional models and external scores</strong></summary>

| Area | Scope |
| --- | --- |
| [File extraction](docs/INGESTION.md) | The dashboard accepts up to 5 MB per file and exports TXT. Image-only documents require separate OCR. |
| [Native PDF editing](docs/SOURCE_AND_PDF.md) | Strict CLI optimization preserves original PDF/DOCX bytes. Use `--preserve-layout text` for TXT. A separate editor supports equal-width edits in restricted one-to-five-page Courier PDFs. It checks every page using Poppler’s `pdftotext` and `pdftoppm`. Editable DOCX and LaTeX rewriting remain open. |
| [Local models](docs/LOCAL_MODELS.md) | Optional Sentence Transformers and loopback Ollama offer suggestions using models you install. See [synthetic model checks](docs/LIVE_MODEL_VALIDATION.md). |
| [Cloud models](docs/CLOUD_MODELS.md) | The OpenAI adapter defaults to zero calls, requires consent for the exact request and has mock-only test coverage. |
| [External checkers](docs/EXTERNAL_CHECKERS.md) | Import receipts manually. Comparisons require the same provider, score label and unchanged job description. No live checker upload runs here. |
| [Application history](docs/CAREER_DASHBOARD.md) | Record outcomes and review cohort counts, missing data and [observational statistics](docs/OUTCOME_ANALYTICS.md). |

</details>

## Development and support

Install Poppler for the PDF tests. In the activated environment, run the following checks.

```sh
python -m pip install -e '.[dev,quality]'
python -m pytest --cov=resumeforge
ruff check .
```

[Verify](.github/workflows/tests.yml) also exercises the installed CLI, Chromium dashboard and Docker restart behavior. The [synthetic benchmarks](docs/BENCHMARKS.md) cover eleven cases across seven industries. See the [acceptance record](docs/PRIORITY_DEVELOPMENT.md), [quality audit](.github/workflows/quality.yml) and [roadmap](ROADMAP.md).

**Use synthetic examples in [issues](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues) and [contributions](CONTRIBUTING.md).** Keep real resumes, job descriptions, receipts and keys private. Follow the [security policy](SECURITY.md) for sensitive reports.

[MIT license](LICENSE) · [Dependency licenses](DEPENDENCIES.md) · [Third-party notices](THIRD_PARTY_NOTICES.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md)
