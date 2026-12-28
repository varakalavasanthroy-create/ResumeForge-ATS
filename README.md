<h1 align="center">
  <img src="docs/images/resumeforge.svg" width="100%" alt="ResumeForge ATS — local resume workbench">
</h1>

<p align="center">
  <a href="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/tests.yml?query=branch%3Amain"><img src="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/tests.yml/badge.svg?branch=main&amp;event=push" alt="Linux tests, browser and Docker checks on main"></a>
  <a href="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/streamlit.yml?query=branch%3Amain"><img src="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/streamlit.yml/badge.svg?branch=main&amp;event=push" alt="Streamlit comparison, downloads and session isolation on main"></a>
  <a href="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/pages.yml?query=branch%3Amain"><img src="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/pages.yml/badge.svg?branch=main&amp;event=push" alt="Browser build and checks for GitHub Pages on main"></a>
  <a href="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/desktop.yml?query=branch%3Amain"><img src="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/desktop.yml/badge.svg?branch=main&amp;event=push" alt="macOS and Windows compatibility on main"></a>
  <a href="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/quality.yml?query=branch%3Amain"><img src="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/quality.yml/badge.svg?branch=main&amp;event=push" alt="Quality and security audit on main"></a>
  <a href="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/release.yml?query=branch%3Amain"><img src="https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/workflows/release.yml/badge.svg?branch=main&amp;event=workflow_run" alt="Package verification and release workflow on main"></a>
</p>

<p align="center">
  <a href="https://varakalavasanthroy-create.github.io/ResumeForge-ATS/"><strong>Open ResumeForge ATS ↗</strong></a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#streamlit-app">Streamlit app</a> ·
  <a href="#features">Features</a> ·
  <a href="#compatibility-and-test-results">Test results</a> ·
  <a href="#run-the-example">CLI example</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#development-roadmap">Roadmap</a>
</p>

**ResumeForge ATS** compares a resume with a job description, finds missing requirements and suggests wording from evidence you supply. Review each change alongside its source, keep the version you prefer and see which gaps remain. The core workflow runs locally without an API key.

## One project, one new match

The [sample job](examples/optimization-jd.txt) asks for Python and finite element analysis (FEA), with SQL preferred. The [resume](examples/resume.txt) already lists Python. A [project record](examples/evidence.json) supplies the missing FEA experience.

![Dashboard comparison of the synthetic resume before and after adding the beam project’s finite element analysis statement](docs/images/comparison.png)

**Coverage goes from 1 of 3 to 2 of 3.** SQL stays unmatched because there’s no evidence for it. The optimizer stops there, even with a target of 95. [Inspect the report](examples/optimization-report.json) · [Read the selected text](examples/optimized.txt)

> [!IMPORTANT]
> Coverage measures the share of recognized requirements that match. It cannot predict an employer’s ATS score or a hiring decision. Eligibility checks run separately. Review the original sources for accuracy and authenticity.

## Streamlit app

**[Launch the browser app](https://varakalavasanthroy-create.github.io/ResumeForge-ATS/)** · No sign-in required. Your resume and job description stay in this tab. Download the version you want to keep before refreshing.

**Try the same comparison in three steps.** Choose **Try the example** and **Compare requirements**. Review the gaps, confirm the synthetic beam statement and select **Optimize resume**. Compare the exact addition with the original and download either version as UTF-8 text.

| Compare | Optimize | Review |
| --- | --- | --- |
| Paste the job and paste or upload a TXT, DOCX or text-based PDF resume. Check the extracted text. | Enter up to five complete statements from one project. The search balances coverage, readability and brevity. | See which lines changed, which gaps remain and which eligibility conditions still need review. |

> [!IMPORTANT]
> **Browser and server privacy** · The GitHub Pages app uses [stlite](https://github.com/whitphx/stlite) to run Python in your browser. The first visit downloads the runtime and packages. If you run the server version, the Streamlit server receives your inputs. Use a local server for sensitive work.
>
> Both versions keep checkpoints in memory and create downloads in your browser. **Clear session** resets the form and results. Neither version opens the local dashboard’s job store. You confirm your own statements. Use the local tools below for full-file citations and layout-preserving edits.

### Run or redeploy Streamlit

**GitHub Pages** · The [Pages workflow](.github/workflows/pages.yml) builds the same Streamlit interface for visitors without an account. The repository owner selects **Settings → Pages → Build and deployment → Source → GitHub Actions** once. Choose **Actions → Streamlit Pages → Run workflow → main** to publish or retry. When Pages is enabled, pushes to `main` rebuild and publish automatically. Check the workflow’s final job for the signed-out HTTPS test.

**Local server** · From the [cloned repository](#quick-start), activate a fresh Python 3.13 environment and run the following commands.

```sh
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

Open [Streamlit on localhost](http://127.0.0.1:8501). The [browser check](scripts/streamlit_smoke.py) exercises two sessions and compares exact downloads with synthetic inputs.

<details>
<summary><strong>Verify a local or deployed app</strong></summary>

```sh
python -m pip install "playwright>=1.50,<2"
python -m playwright install chromium
python scripts/streamlit_smoke.py
```

That command starts and stops a local Streamlit server. To test the browser build with Python 3.13 and Node.js 22, run these additional commands from the repository root.

```sh
npm ci --prefix pages --ignore-scripts
python pages/build.py
python scripts/streamlit_smoke.py --pages
```

The [builder](pages/build.py) copies a fixed list of source files and synthetic examples into `dist/pages` with the browser runtime. Publish only that directory. To check the live app without signing in, run the following command. It uses synthetic documents in two fresh browser contexts, verifies exact download contents and flags traffic outside the static site.

```sh
python scripts/streamlit_smoke.py --pages --url https://varakalavasanthroy-create.github.io/ResumeForge-ATS/
```

</details>

## Features

| Task | What you can do |
| --- | --- |
| [Check a job description](docs/PREPARATION.md) | Match skills and alternatives, flag negated or limited experience, and review degree, work authorization and other eligibility requirements separately. |
| [Trace a claim to its source](docs/SOURCES.md) | Register a complete PDF, DOCX or TXT file. Approve a heading and full claim line, then use `--require-sources` to reject missing or changed records. |
| [Edit a career profile](docs/EDITING.md) | Add self-attested claims in a guided form. Cited records stay read-only in the form so their original scope and qualifiers remain intact. |
| [Compare and recover versions](docs/LIVE_JOBS.md) | Watch a search, pause or resume it, compare the exact text diff, download a report or roll back to an earlier version. |
| [Review document edits](docs/SOURCE_AND_PDF.md) | Compare PDF pages side by side and verify text and pixels on every page. The [document editor](docs/EDITING.md) also supports cited replacements in simple DOCX paragraphs and supplied LaTeX source. |
| [Rank supported changes](docs/MULTIOBJECTIVE.md) | Balance coverage, readability and brevity. Optional [local semantic scoring](docs/LOCAL_MODELS.md#checkpointed-semantic-scoring) records model and vector hashes so a restart can detect drift. |
| [Prepare an application](docs/PREPARATION.md) | Draft a cover letter from relevant claims, practice interview questions tied to evidence IDs and build a study plan for gaps. |
| [Track applications](docs/CAREER_DASHBOARD.md) | Import manual checker receipts and compare observed shortlist, interview and offer rates across cohorts. [Outcome reports](docs/OUTCOME_ANALYTICS.md) show missing data and confidence intervals. |

## Compatibility and test results

The badges above track `main` live. The results below come from [commit `15d851b`](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/commit/15d851b), which includes the [macOS document worker fix](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/pull/35). Each test count is for one environment.

| GitHub Actions runner | Python | Tests passed | Synthetic benchmarks |
| --- | --- | --- | --- |
| [macOS 26 · Apple silicon](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/runs/51249024560/job/158303569979) | 3.13 | **96** desktop tests | **22/22** |
| [Windows Server 2025](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/runs/51249024560/job/158303569487) | 3.13 | **96** desktop tests | **22/22** |
| [Ubuntu 26.04](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/runs/51249023263) | [3.11](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/runs/51249023263/job/158303565443), [3.12](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/runs/51249023263/job/158303566043), [3.13](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/runs/51249023263/job/158303565827) | **289** full-suite tests per version | **22/22** per version |

- **Desktop compatibility** covers PDF, DOCX and TXT extraction, DOCX and LaTeX editing, evidence checks, CLI workflows and analytics. macOS workers now [monitor peak resident memory](docs/INGESTION.md) during extraction and editing.
- **Linux verification** includes native PDF checks with Poppler. Python 3.13 recorded **86% combined line and branch coverage** and passed Chromium dashboard, Docker restart and fresh wheel installation checks.
- **Quality and packaging** passed the [dependency, type and source audits](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/runs/51249023002) and [package verification](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/runs/51249350597). The [22 synthetic cases](docs/BENCHMARKS.md) cover seven industries and include multilingual terms, negation and eligibility decisions.

## Quick start

Use Git and **Python 3.13** to follow the tested desktop setup. Clone `main` for the latest features. The [v0.3.0 prerelease](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/releases/tag/v0.3.0) predates the latest edits and compatibility fixes.

```sh
git clone https://github.com/varakalavasanthroy-create/ResumeForge-ATS.git
cd ResumeForge-ATS
```

**macOS and Linux**

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
resumeforge serve
```

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
resumeforge serve
```

Open the [dashboard](http://127.0.0.1:8000) or [API docs](http://127.0.0.1:8000/docs). To reproduce the example, load `examples/resume.txt`, then `examples/optimization-jd.txt`. In **Career evidence**, paste the contents of [`examples/evidence.json`](examples/evidence.json) into **Evidence records in JSON**. Select **Start optimization** and compare the two versions.

> [!CAUTION]
> Keep the dashboard on loopback. The single-user service stores jobs, source documents and career records in plaintext. Protect `private/`, the Docker volume and your backups.

<details>
<summary><strong>File formats and Poppler requirements</strong></summary>

[Text extraction](docs/INGESTION.md) accepts native-text PDF, DOCX and UTF-8 TXT files up to 5 MB. Image-only documents need a separate OCR step. Standard dashboard jobs export TXT.

- **PDF and DOCX on the CLI** default to strict preservation of the input bytes. Choose `--preserve-layout text` to export tailored text.
- **Native PDF search** requires Poppler’s `pdftotext` and `pdftoppm` on your PATH. Use `--preserve-layout native` with [approved, equal-width replacements](docs/SOURCE_AND_PDF.md#automatic-native-search) in simple Courier-family PDFs of one to five pages. Unsupported layouts stop the edit.
- **DOCX and LaTeX** require the original editable document or source. The [guided editor](docs/EDITING.md) verifies the text change. Review pagination and layout in your editor.

</details>

<details>
<summary><strong>Docker and local storage</strong></summary>

From the repository root, run `docker compose up --build` and open the same dashboard URL. Compose binds to loopback and runs as a nonroot user with a read-only root filesystem, one CPU, a 512 MB limit and a persistent data volume.

Deleting inactive jobs or records from the dashboard does not securely erase copies. See [storage and controls](docs/DASHBOARD.md).

</details>

## Run the example

![A beam with a finite element mesh connects to a highlighted line on a resume](docs/images/beam-project.webp)

*AI illustration of the [beam project](examples/evidence.json). The optimizer copies the project’s exact statement into the resume.*

In a second terminal, activate the same environment and run these commands from the repository root. Choose a fresh output directory for each new search.

```sh
resumeforge optimize --resume examples/resume.txt --jd examples/optimization-jd.txt --evidence examples/evidence.json --policy multiobjective --output private/demo
```

Open `private/demo/` to inspect the result.

- `best.txt` contains the original resume and the selected claim with its project name.
- `report.json` lists matches, candidate history and the reason the search stopped.
- `checkpoint.sqlite` stores committed rounds and saved versions for recovery.

<details>
<summary><strong>Verify the result, inspect progress or export the baseline</strong></summary>

```sh
resumeforge verify --resume examples/resume.txt --jd examples/optimization-jd.txt --evidence examples/evidence.json --policy multiobjective --output private/demo

resumeforge progress --checkpoint private/demo/checkpoint.sqlite
```

Verification should print `Verified against inputs and scoped evidence`. To export the baseline separately, replace `verify` with `rollback --version 0` and keep the other arguments. [Checkpoint rules](docs/MULTIOBJECTIVE.md)

To try a separate eligibility review, run the example with its reviewed manifest.

```sh
resumeforge analyze --resume examples/resume.txt --jd examples/jd.txt --manifest examples/manifest.json
```

A missing answer stays `unknown`. The sample’s grade requirement fails because one reported GPA is below the stated minimum.

</details>

### Prepare a letter and interview questions

```sh
resumeforge prepare --jd examples/optimization-jd.txt --evidence examples/evidence.json --output private/preparation.json
```

This command reads the evidence ledger and job description only. In the sample, the letter includes the beam project. Python appears in the study plan because it is on the resume but absent from the ledger. Review the [draft and study prompts](docs/PREPARATION.md) before using them.

## Architecture

The [command line](resumeforge/cli.py) calls the same Python optimizer as the [dashboard API](resumeforge/api.py). The dashboard sends each job to a [local worker](resumeforge/jobs.py), so you can watch progress, pause a search or compare versions in the browser.

![The CLI and FastAPI dashboard feed a Python optimizer that checks evidence, builds versions and ranks candidates. It saves SQLite checkpoints and exports the resume and report locally.](docs/images/architecture.svg)

| Component | What happens during a run |
| --- | --- |
| [Streamlit](streamlit_app.py) | Each session calls the optimizer directly with a fresh in-memory SQLite connection. The browser creates the download from the selected text. |
| [Evidence checks](resumeforge/provenance.py) | The verifier checks source hashes, scope and exact lines. [Register complete files](docs/SOURCES.md) for stricter checks. |
| [Candidate search](resumeforge/optimizer.py) | The optimizer rebuilds each candidate from the original resume and exact claims, then compares it with the same job description. |
| [Multi-objective ranking](resumeforge/multiobjective.py) | The search tracks a Pareto frontier across coverage, readability, brevity and optional [semantic similarity](docs/LOCAL_MODELS.md). A new version must improve the weighted score without losing coverage. |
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

### Optional models and external scores

- [Sentence Transformers and Ollama](docs/LOCAL_MODELS.md) use models you install. The optimizer can use an explicit local Sentence Transformers directory and weight. Similarity alone cannot verify a claim. [Local model test results](docs/LIVE_MODEL_VALIDATION.md)
- The [OpenAI adapter](docs/CLOUD_MODELS.md) defaults to zero calls and requires consent for the exact request. Tests use mock responses.
- [External checker results](docs/EXTERNAL_CHECKERS.md) come from manually imported receipts. Comparisons require the same provider, score label and unchanged job description.

## Development roadmap

**Streamlit deployment** · The [Streamlit app](#streamlit-app) supports comparison, evidence review and text downloads. The [Pages workflow](.github/workflows/pages.yml) checks these steps and session isolation before publication and again at the deployed address.

The [ten-stage record](docs/PRIORITY_DEVELOPMENT.md) and [issue tracker](ROADMAP.md) separate local features from external checks.

| Priority | Available locally | Further verification |
| --- | --- | --- |
| **P0 · Evidence and PDFs** | [Complete-file citations](docs/SOURCES.md) and [native search](docs/SOURCE_AND_PDF.md) | Broader fonts and complex layouts require independent checks. |
| **P1 · Search and scoring** | [Replayable local embeddings](docs/LOCAL_MODELS.md) | [Live provider tests](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/23) need authorization and cost limits. |
| **P2 · Editing and packaging** | [Guided profiles and document comparison](docs/EDITING.md) | [PyPI publication](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/24) needs verified ownership and authorization. |
| **P3 · Outcome research** | [Cohort summaries and uncertainty](docs/OUTCOME_ANALYTICS.md) | [Real-world validation](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/25) requires voluntary observations. |

## Development and support

Use Python 3.13 for subprocess coverage and install Poppler for the PDF tests. In the activated environment, run the following checks.

```sh
python -m pip install -e '.[dev,quality]'
python -m pytest --cov=resumeforge
ruff check .
resumeforge benchmark --cases examples/industry_benchmarks.json
```

See the workflow definitions for [GitHub Pages](.github/workflows/pages.yml), [Streamlit](.github/workflows/streamlit.yml), [Linux verification](.github/workflows/tests.yml), [desktop compatibility](.github/workflows/desktop.yml), [quality audit](.github/workflows/quality.yml) and [package verification](.github/workflows/release.yml).

**Use synthetic examples in [issues](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues) and [contributions](CONTRIBUTING.md).** Keep real resumes, job descriptions, receipts and keys private. Follow the [security policy](SECURITY.md) for sensitive reports.

[MIT license](LICENSE) · [Dependency licenses](DEPENDENCIES.md) · [Third-party notices](THIRD_PARTY_NOTICES.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md)
