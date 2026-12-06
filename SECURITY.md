# Security and privacy

This is a prerelease single-user local workbench. Bind to loopback. The application has no multi-user authentication, encrypted database or public-hosting security claim. Do not expose it directly to a network.

Inputs are untrusted data. Document parsing uses an owned subprocess, bounded input/output, archive/page checks, one parser slot and wall limits. POSIX adds an address-space limit and a bounded additional processing CPU budget after trusted dependency initialization. These controls reduce risk but are not a general-purpose hostile-document sandbox. Windows lacks the POSIX hard limits and has not been validated by the Linux CI matrix.

Local job inputs, evidence, reports and career records are plaintext. Protect the private directory or Docker volume. Profile/journal deletion does not remove historical evidence snapshots inside saved jobs; delete those separately. Logical deletion and unlink do not promise secure erasure or removal from backups.

The cloud adapter is disabled by default, requires a matching request digest and an explicit attempt budget, and uses a fixed HTTPS endpoint. store=false does not establish zero provider retention. The optimizer performs no paid calls. Manual checker imports make no network request and cannot authenticate provider receipts.

CI reports full-package type checks, installed-package known-advisory scans, Bandit static findings, and current/reachable-history secret heuristics with a synthetic positive control. Exact reviewed public hashes and synthetic rejected Basic Auth examples are recorded in security/reviewed-secrets.json. Novel findings block the audit. Zero known advisories or high-severity static findings do not prove that the application is vulnerability-free. Optional ML packages and deployment-system packages require their own environment audit.

Do not post private documents, credentials or exploitable personal data in a public issue. Use a maintainer's private contact channel shown on their GitHub profile. If no private route is available, open a sanitized issue requesting a private channel without including the sensitive material. Private vulnerability reporting and branch protection require repository administration settings; this release does not claim those settings were enabled.

Supported security fixes target the current source and latest prerelease. Review dependencies and third-party terms before deploying.
