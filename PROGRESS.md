# Development checkpoint

## Current branch

The [stage record](docs/PRIORITY_DEVELOPMENT.md) links each of the ten priorities to implementation, tests and remaining constraints. This work builds on the v0.3.0 prerelease. Existing releases and tags are unchanged.

- Reviewed claims can reference complete private source files. Strict source mode requires matching approvals. The legacy inline format remains supported.
- The native optimizer evaluates authorized PDF substitutions, verifies every page, replays committed versions and exports the original bytes for version zero.
- Optional CPU semantic scoring records model, input and vector fingerprints in a local checkpoint. No model download runs during normal tests.
- The dashboard provides a guided profile editor, protected cited records, a before-and-after PDF comparison and single-line DOCX and LaTeX edits. Existing text jobs retain their own controls and version history.
- Application drafts, interview questions and study prompts use the scoped ledger. The journal reports cohort context without exporting employer or role names.

## Local QA

The final Linux runs passed **284 tests each on Python 3.11, 3.12 and 3.13**. Branch and subprocess coverage on Python 3.13 measured **86.14% combined coverage**. Ruff, mypy, the package advisory check, the Bandit high-severity gate and the current and historical source checks passed. The scanners identified no unreviewed secrets or runtime license entries. Local runs have a deprecation warning from the FastAPI and Starlette test client.

The synthetic benchmark runner passed 22 of 22 cases spanning seven industries. A Chromium run exercised profile creation, unchanged citations, a two-page PDF comparison, its download and mobile sizing. The installed-wheel check reproduced the synthetic 33.33% to 66.67% coverage example and verified native PDF editing. These are internal regression results.

Run branch and subprocess coverage on Python 3.13. The Python 3.12 tracing run in this environment exceeded the document worker timeout while importing the PDF library’s large glyph table. Ordinary tests use the same document limits on each supported Python version. CI collects coverage on 3.13 and runs the full suite on 3.11 and 3.12 without instrumentation. The separate Windows and macOS workflow exercises portable paths.

## Deferred evidence

- **Live providers** require approved interfaces, exact-input consent, quotas and cost controls. The standalone local adapters have previous synthetic results. The new objective has offline validation. No private uploads, paid calls or provider measurements were made.
- **PyPI publication** requires verified package ownership, name availability and explicit authorization. A local wheel or GitHub tag cannot establish those conditions.
- **Real outcomes** need voluntary observations in private storage. Cohort summaries and uncertainty estimates describe the recorded sample. They cannot predict hiring or establish causality.

See the [remaining roadmap](ROADMAP.md) for acceptance criteria and the [changelog](CHANGELOG.md) for release history.
