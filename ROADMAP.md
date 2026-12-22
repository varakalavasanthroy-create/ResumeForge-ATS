# Development roadmap

The [ten-stage acceptance record](docs/PRIORITY_DEVELOPMENT.md) lists implementation and verification separately. The current branch adds local workflows. It has no new public package release or measured hiring outcomes.

## Local implementation

| Issue | Available on this branch | Boundaries |
| --- | --- | --- |
| [#19 · Full sources](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/19) | [Private registry](docs/SOURCES.md), content hashes, scope approvals, complete claim lines and required-source mode | A reviewer checks context and authenticity. The SQLite registry is append-only within the application. |
| [#20 · Native PDFs](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/20) | [Verified search](docs/SOURCE_AND_PDF.md), all-page comparison, restart and version export | Up to five simple Courier-family pages. Complex PDFs remain rejected. |
| [#21 · Semantic search](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/21) | [Explicit local model](docs/LOCAL_MODELS.md), bounded persistent vectors, drift detection and comparison replay | Offline fixtures cover the objective. A fresh real-model run needs separate opt-in. |
| [#22 · Guided editor](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/22) | [Profile form and comparisons](docs/EDITING.md), scoped DOCX and LaTeX edits, PDF previews and exact text diff | Single user, local server, restricted source grammar. Review DOCX and LaTeX layout separately. |

The branch also adds [application preparation](docs/PREPARATION.md), contextual checks, [multilingual synthetic cases](docs/BENCHMARKS.md), desktop CI and descriptive cohort context.

## External verification left pending

| Issue | Evidence required before completion |
| --- | --- |
| [#23 · Provider checks](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/23) | A permitted interface, provider-specific consent, exact request hashes, quotas, cost limits and completed receipts. Keep each score label and provider separate. |
| [#24 · PyPI](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/24) | Maintainer ownership, project availability, explicit authorization and a trusted publishing configuration. Verify source, tag and installation before announcing a release. |
| [#25 · Outcome research](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/25) | Voluntary private observations, reviewed cohort assignments, known and unknown denominators, follow-up windows and confounder review. Synthetic examples cannot establish real-world effectiveness. |

## Further research

Extend document support only where font metrics, attribution and independent rendering can be verified. Expand language coverage and add appropriately licensed parsing benchmarks. Broader deployment requires separate authentication and isolation work. Additional cloud providers need a permitted interface and consent before live testing.
