<h1 align="center">
  <img src="docs/images/resumeforge.svg" width="100%" alt="ResumeForge ATS — local resume workbench">
</h1>

<p align="center">
  <a href="#quick-start"><strong>Quick start</strong></a> ·
  <a href="#run-the-example">CLI</a> ·
  <a href="docs/DASHBOARD.md">Dashboard</a><br>
  <a href="#architecture">Architecture</a> ·
  <a href="#how-selection-works">Selection</a> ·
  <a href="#development-roadmap">Roadmap</a>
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

Open `private/demo/` to inspect the result.

- `best.txt` contains the original resume and the selected claim with its project name.
- `report.json` lists matches, candidate history and the reason the search stopped.
- `checkpoint.sqlite` stores committed rounds and saved versions for recovery.

<details>
<summary><strong>Verify the result, inspect progress or export the baseline</strong></summary>

```sh
resumeforge verify \
  --resume examples/resume.txt \
  --jd examples/optimization-jd.txt \
  --evidence examples/evidence.json \
  --policy multiobjective \
  --output private/demo

resumeforge progress --checkpoint private/demo/checkpoint.sqlite
```

Verification should print `Verified against inputs and scoped evidence`. To export the baseline separately, replace `verify` with `rollback --version 0` and keep the other arguments. [Checkpoint rules](docs/MULTIOBJECTIVE.md)

To try a separate eligibility review, run the example with its reviewed manifest.

```sh
resumeforge analyze --resume examples/resume.txt --jd examples/jd.txt --manifest examples/manifest.json
```

A missing answer stays `unknown`. The sample’s grade requirement fails because one reported GPA is below the stated minimum.

</details>

## Architecture

The [command line](resumeforge/cli.py) calls the same Python optimizer as the [dashboard API](resumeforge/api.py). The dashboard sends each job to a [local worker](resumeforge/jobs.py), so you can watch progress, pause a search or compare versions in the browser.

![The CLI and FastAPI dashboard feed a Python optimizer that checks evidence, builds versions and ranks candidates. It saves SQLite checkpoints and exports the resume and report locally.](docs/images/architecture.svg)

| Component | What happens during a run |
| --- | --- |
| [Evidence checks](resumeforge/provenance.py) | The verifier checks the source hash, scope and exact quoted line for each document-supported claim. |
| [Candidate search](resumeforge/optimizer.py) | The optimizer rebuilds each candidate from the original resume and exact claims, then compares it with the same job description. |
| [Multi-objective ranking](resumeforge/multiobjective.py) | The search tracks a Pareto frontier across coverage, readability and brevity. A new version must improve the weighted score without losing coverage. |
| [Progress and recovery](docs/LIVE_JOBS.md) | SQLite stores rounds and versions. The dashboard reads committed progress and checks exported files before download. |

### How to resume an interrupted search

A dashboard restart leaves an interrupted search paused until you choose **Resume**. On the CLI, replace `optimize` with `resume-run` in the example above and keep the same arguments.

![Matching inputs and settings let you resume from the verified checkpoint. Changed inputs or settings require a new run in a fresh directory.](docs/images/resume-flow.svg)

Adding a documented SQL project to `evidence.json` changes the inputs. Run `optimize` with a new output directory to keep the original two-match result available for comparison. [Recovery tests](tests/test_multiobjective.py) · [Dashboard restart tests](tests/test_jobs.py)

## How selection works

![The sample has two gaps. Project evidence supports FEA, so the optimizer adds that statement and leaves SQL unmatched.](docs/images/evidence-flow.svg)

1. **Review the inputs.** Extract text from a PDF, DOCX or UTF-8 TXT file and compare it with the complete job description. Confirm the reading order and any qualifications in the source.
2. **Check each claim.** Document-supported records must match the cited source span and scope. The optimizer rejects explicit contradictions and appends selected claims verbatim. User-confirmed claims remain self-attested.
3. **Compare versions.** The CLI defaults to requirement coverage. The dashboard starts with a weighted index of 80% coverage, 10% line readability and 10% brevity. [See the formulas and search limits](docs/MULTIOBJECTIVE.md).
4. **Keep the best result.** Pause, resume or cancel a job, compare the exact diff, then download the selected text and report. You can export an earlier version separately.

By default, the search uses seed 42 and tries up to five variants per round for at most 50 rounds. It makes no paid calls. It stops after five rounds without meaningful improvement or when it reaches another [search limit](docs/MULTIOBJECTIVE.md).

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

## Development roadmap

The [full roadmap](ROADMAP.md) puts source verification and PDF fidelity first. The linked issues track what remains to be built and tested.

| Priority | Next milestone |
| --- | --- |
| **P0 · Evidence and PDFs** | [Link claims to complete source files](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/19) with reviewed scope and file hashes. [Expand native PDF editing](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/20) only where independent checks can verify text and layout on every page. |
| **P1 · Search and scoring** | [Record which embedding model and vectors were used](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/21) to reproduce scores after a restart. [Test live integrations](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/23) only with provider permission, explicit consent and spending limits. |
| **P2 · Editor and releases** | [Add guided evidence entry and visual PDF comparisons](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/22). [Confirm PyPI ownership](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/24) and publishing authorization before distributing packages there. |
| **P3 · Outcome research** | [Compare voluntary application records](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/25) across defined groups. Report missing outcomes and uncertainty without claiming the optimizer caused a hiring decision. |

## Development and support

Install Poppler for the PDF tests. In the activated environment, run the following checks.

```sh
python -m pip install -e '.[dev,quality]'
python -m pytest --cov=resumeforge
ruff check .
```

[Verify](.github/workflows/tests.yml) also exercises the installed CLI, Chromium dashboard and Docker restart behavior. The [synthetic benchmarks](docs/BENCHMARKS.md) cover eleven cases across seven industries. See the [acceptance record](docs/PRIORITY_DEVELOPMENT.md) and [quality audit](.github/workflows/quality.yml).

**Use synthetic examples in [issues](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues) and [contributions](CONTRIBUTING.md).** Keep real resumes, job descriptions, receipts and keys private. Follow the [security policy](SECURITY.md) for sensitive reports.

[MIT license](LICENSE) · [Dependency licenses](DEPENDENCIES.md) · [Third-party notices](THIRD_PARTY_NOTICES.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md)
