# Prepare an application locally

Generate three review aids from a job description and your scoped evidence.

```sh
resumeforge prepare --jd examples/optimization-jd.txt \
  --evidence examples/evidence.json --output private/preparation.json
```

- **Cover letter draft** quotes relevant approved claims in their original scope. The draft is empty when no supported claim matches a recognized requirement. Review self-attested entries and supply your own greeting and sign-off.
- **Interview questions** link each prompt to an evidence ID and the original job requirement. Review your actual contribution and limitations before answering.
- **Study roadmap** lists topics for which the supplied ledger has no supporting claim. A gap may reflect an incomplete ledger. A practice suggestion cannot be used as evidence.

The example ledger supplies a beam project. Python and SQL are absent from that ledger. The command reads only the description and ledger, so the resume's separate Python entry has no effect on this packet. Add `--require-sources` to require [complete-file reviews](SOURCES.md). Each packet includes input digests and a review flag. It never sends an application.

## Scope and eligibility

Analysis flags common degree, grade, experience, work authorization and credential wording for manual review. These flags stay unknown until a human checks the underlying criteria using the eligibility manifest. Scope labels alone cannot earn skill credit. Matching excludes limited or negated clauses, and the evidence ledger flags opposite actions and incompatible numbers for narrowly matched phrases in the same normalized scope. These rules can miss paraphrases and qualifiers elsewhere in a document. Inspect the original file before approving a claim.
