# Local dashboard and job lifecycle

Run `resumeforge serve` and open http://127.0.0.1:8000. The dashboard accepts resume text, the complete unchanged JD, scoped evidence JSON and a configuration JSON object. It uses no external scripts or fonts. The API schemas and job routes are at /docs.

The selected policy determines the displayed internal metric. Coverage and the weighted multi-objective index are shown separately. Neither is an employer ATS score. Progress reflects committed optimizer work, including candidates, rejections, history and stopping reasons. A paused request becomes paused when the optimizer acknowledges a safe checkpoint. Cancelled jobs can resume only through an explicit resume action.

The selected TXT, report JSON and exact before/after diff are downloadable. Version export checks the saved inputs and historical evidence before writing a separate file; it does not replace the current best. Local PDF/DOCX/TXT uploads extract into reviewed text. The [document editor](EDITING.md) supports single cited replacements and side-by-side PDF review. The CLI offers [native search](SOURCE_AND_PDF.md). Saved evidence profiles, manual receipt history and application outcomes are available in the career panel.

## Storage and limits

The single-user server binds to loopback by default. Do not expose it to a network without a separate authenticated deployment layer. Mutation requests with a different Origin are rejected. Inputs are untrusted data. The HTML displays input-derived text through textContent.

Jobs use a private dedicated directory (RESUMEFORGE_DATA_DIR, default private/jobs). New job directories have owner-only permissions. Files contain plaintext private data; the directory must remain access controlled. Input, configuration and output digests are checked before resume, comparison or downloads. Delete removes an inactive registered job only.

Defaults are one worker, one queued job and twenty retained jobs. A second process cannot own the same storage directory. An interrupted process restores unfinished work as paused, never as an automatically resumed job. Shutdown requests pause and waits for its own workers. This is a bounded local service, without a multi-user authentication or distributed scheduling claim.

Docker Compose uses an owned named volume for /home/forge/data with a nonroot user, read-only root, temporary /tmp, one CPU and 512 MB. Keep that volume private. Removing containers does not delete job history; explicitly deleting the named volume does.

Docker builds behind a TLS-inspecting proxy can optionally mount a trusted public CA bundle for package installation. For example, use `docker build --secret id=pip_ca,src=/etc/ssl/certs/ca-certificates.crt -t resumeforge .` on Linux. The mount exists only during installation. The non-root server runs the installed package from its home directory. Only the named data volume and temporary storage need write access.

## Measured verification

The earlier jobs-only milestone measured 137 passing tests and 85% overall coverage on Python 3.12, with Python 3.11 and 3.13 also passing. CI builds the package and container, runs the installed benchmark CLI, starts the real Uvicorn app and operates it through Chromium using synthetic data. The browser checks actual progress, selected text download, no page errors and loopback-only requests. A separate Docker test verifies that completed jobs survive a container restart with the same dedicated volume.

The dashboard-smoke CI artifact contains a screenshot, measured JSON, container restart JSON and a synthetic optimized TXT. These are actual test outputs, with no personal resume or JD. The [22 synthetic cases](BENCHMARKS.md) exercise functional behavior only. The [guided editor](EDITING.md) includes a separate document comparison panel.
