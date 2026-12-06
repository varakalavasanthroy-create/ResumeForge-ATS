# External checker support

Only manual import is implemented. ResumeForge has no authorized live scoring credentials, browser automation agreement or paid subscription, and performs no checker uploads. Manual import binds a user-reported receipt to the SHA-256 of the complete unchanged JD and exact resume file bytes. It cannot authenticate the receipt or certify an employer's ATS score.

Run python -m resumeforge.checkers catalogue to see current provider status. Use import with --provider, --record, --resume, --jd and --db to validate and store a receipt locally. Use compare with --before and --record to compare two receipt JSON files. The existing records module also accepts generic manual measurements.

Comparisons require the same provider, score label and JD hash, with both measurements completed. Keyword counts are compared only when both denominators match. Provider scores are never averaged. Error and quota records have a null score. An evidence reference, timezone timestamp and uploaded filename are required. Keep evidence references and receipts private.

## Primary-source review, 6 December 2026

| Provider | Observed interface | Implemented support |
| --- | --- | --- |
| [Jobstack AI](https://jobstack.ai/resume-checker) | Public checker with its own rubric; no permitted scoring API verified | Manual receipt |
| [MakePerfectResume](https://makeperfectresume.com/ats-checker) | Checker page exists, while its [builder page](https://makeperfectresume.com/ats-resume-builder) gives conflicting feature descriptions | Manual receipt; confirm current feature in provider UI |
| [Enhancv](https://developers.enhancv.com/) | Documented business API manages resumes and exports; this review did not verify a scoring endpoint | Manual receipt |
| [Jobscan](https://www.jobscan.co/partnerships) | Partner relationship requires direct agreement; no authorized scoring interface configured | Manual receipt |

Read each provider's current terms before use. Enhancv API availability does not authorize scraping its checker. Jobscan's [SaaS agreement](https://www.jobscan.co/saas-agreement) contains restrictions on competing services and benchmarking, so this project performs neither live comparative scans nor automated access there. This catalogue is an implementation availability record, not permission to use any third-party service.

The manual-only adapter rejects measure calls even when passed a consent flag. A future live adapter must establish permitted access, request-specific consent, provider rate/cost limits, completed measurement evidence and failure handling before connecting to optimization. Offline tests use explicitly synthetic receipts and never pretend they were live provider measurements.
