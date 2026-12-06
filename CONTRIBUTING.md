# Contributing

Use synthetic documents and evidence in every public issue, test and screenshot. Never upload a real resume, private job description, receipt, transcript, research report, key or browser session.

Install with python -m pip install -e '.[dev,quality]'. Run python -m pytest --cov=resumeforge and ruff check . before opening a pull request. Run python scripts/quality_audit.py in a complete Git checkout for the advisory, type and source/history checks. These tools may query public package advisory services; they do not transmit resumes.

Explain the concrete behavior, factual/document gates and meaningful validation in the pull request. Keep provider mocks explicitly synthetic. A model similarity or user-confirmed claim must never become independent factual verification. Preserve old checkpoint compatibility or document a deliberate schema transition with recovery tests.

Native PDF changes need independent extraction and rendering on valid synthetic fixtures, with unsafe features rejected and no fallback that rebuilds or rasterizes the document. New live provider adapters need documented permitted access, explicit request consent, quotas/cost controls and actual measurement provenance.

The secret review registry permits exact immutable public blob/line/type findings only. Its current entries are public hashes and synthetic rejected credentials. Do not add an entry to suppress a real secret. Rotate an exposed credential privately and contact the maintainer.

Routine CI uses no private API keys or model downloads. Live local inference QA is separate and opt-in. Maintainers should merge reviewed branches only after both Verify and Quality audit pass for the exact revision.
