# Priority development checkpoint

P0 source support now checks exact cited spans, UTF-8 source text SHA-256, scope and explicit contradiction references or structured conflicting values. Self-attested records retain their status. Arbitrary natural-language contradiction detection and source authenticity verification remain open.

P0 native PDF support now includes a separate CLI for text-only, single-page standard-Courier Tj and single-string TJ content. Equal-width replacements require source citations and the correct preceding scope. Independent Poppler text and render comparisons plus operator/origin checks reject regressions. Embedded subsets, graphical layouts, arbitrary fonts and automatic optimizer integration remain open. See SOURCE_AND_PDF.md for usage and limits.

P1 embedding inference, local/cloud model adapters, multi-objective search and live authorized checker interfaces remain pending. Manual checker measurements remain available.

P2 live dashboard, broader benchmark datasets, tagged release and package publication remain pending. P3 real-world evaluation and controlled conversion analytics remain pending.

The execution session provides read-only filesystem access and disallows escalation. GitHub connector edits and GitHub Actions support remote implementation and synthetic validation. Private resumes and job descriptions were not accessed. The next verification gate is the full Python 3.11–3.13 CI matrix, package build and Docker build for this branch.

P1 local intelligence slice adds opt-in cosine similarity, a bounded in-memory embedding cache, explicit offline Sentence Transformers loading, and a loopback-only injectable Ollama embedding/chat adapter. Chat output is restricted to existing accepted evidence IDs and reconstructed scoped text. Unit and CLI tests use offline mocks. Live model inference, quality benchmarks and optimizer/dashboard integration remain pending. No cloud provider was configured.

P1 multi-objective slice adds explicit weighted coverage/readability/brevity objectives, deterministic Pareto tracking, coverage nonregression, bounded search and round-boundary checkpoints. Legacy coverage checkpoint hashes are preserved. The CLI/API accept policy configuration. A read-only progress command reports committed summaries without input documents. CI measured 101 passing tests and 87% overall coverage after progress regressions were added. Python 3.11–3.13 tests, lint, package builds and Docker builds passed for the implementation. Existing v0.2.0 GitHub package release is complete. PyPI publication remains blocked by unverified ownership and publishing authorization.
