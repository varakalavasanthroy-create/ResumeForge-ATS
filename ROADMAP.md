# Remaining roadmap

The ten requested priority stages have working components and explicit limits in docs/PRIORITY_DEVELOPMENT.md. The project remains an MVP.

## P0

- Bind extracted spans to an immutable full source-document registry, with reviewer-approved scope annotations and raw-file hashes. Current citation verification hashes supplied scoped source text; it does not authenticate a document.
- Broaden natural-language contradiction, numerical scope and employer/project attribution checks without relaxing hard evidence gates.
- Support additional native font encodings and independently verify complex PDFs. Embedded subsets, proportional fonts, graphics, forms and arbitrary layouts must continue to fail closed until supported.
- Integrate safe native candidate editing into automatic search, with all-page independent verification and rollback.

## P1

- Add embedding objectives to checkpointed search with explicit model/vector identity and reproducible caches. Current embedding matches are separate suggestions.
- Add evidence-constrained editable DOCX and genuine LaTeX source rewriting. No missing source is inferred.
- Validate optional cloud adapters live only with explicit authorization and spending controls. Gemini and Claude are not implemented.
- Establish permitted scoring API access before adding any live ATS provider. Manual imports remain the supported route.
- Expand JD requirement/eligibility logic beyond the current taxonomy and reviewed manifests.

## P2

- Add an accessible guided career editor and richer PDF visual comparison; current advanced career forms use JSON.
- Expand synthetic and licensed parsing/skill benchmarks, including multilingual and adversarial layouts. Existing cases are functional regressions, not hiring benchmarks.
- Add Windows/macOS CI, broader deployment hardening and optional ML/system dependency auditing.
- Configure trusted PyPI publication only after package ownership and publishing authorization are verified.
- Add supported cover-letter, interview-question and skill-roadmap generators with the same evidence boundaries.

## P3

Collect voluntary, access-controlled application outcome records over time. Compare explicitly defined cohorts with uncertainty and confounding variables. Do not fabricate conversion data, a hiring probability or a causal effect. No real-world effectiveness result has been measured.

Tracked acceptance issues: [source provenance](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/19), [broader native PDFs](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/20), [embedding objectives](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/21), [guided document UI](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/22), [authorized live interfaces](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/23), [PyPI publishing](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/24), and [observed outcome validation](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/issues/25).
