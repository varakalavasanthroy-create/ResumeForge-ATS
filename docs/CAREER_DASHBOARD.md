# Private career dashboard

The dashboard can save/load its scoped evidence ledger, record application outcomes and import a manual checker receipt for a selected run. The career JSON forms require actual values; they do not create example observations. A source-supported claim still requires the original citation. The profile has an optimistic revision check, SHA-256 integrity check and twenty retained logical revisions.

The journal is a fixed career.sqlite file within the owned private job directory, under the same process lease and local request protections. It closes SQLite connections and has conservative event and file-size admission limits. The browser sends no data to providers. Manual receipts must match both the verified downloaded TXT bytes and full unchanged UTF-8 JD from the selected saved run. This endpoint does not bind receipts to the original uploaded PDF/DOCX bytes; the separate manual CLI can check those exact files.

Application events preserve updates under the same application_id. Unknown shortlist/interview/offer flags stay outside known-outcome denominators. Cohort rates and Wilson intervals describe self-reported observations only. Existing analytics tests establish denominator and conflict behavior; they do not measure real recruitment effectiveness.

Deleting career data removes its saved profile and journal, after an explicit local checkbox in the UI. Existing optimization runs retain their immutable evidence snapshots. Delete those runs separately if needed. Logical deletion and filesystem unlink are not secure erasure guarantees; operating-system backups may retain copies. The server remains a single-user local tool, with no encrypted database or multi-user authentication.

Tests use synthetic profiles, applications and receipts. The browser smoke saves a profile and records one explicitly synthetic shortlist observation after running actual optimization. That observed rate is a functional control check with one test record, not a measured hiring outcome for a real person.
