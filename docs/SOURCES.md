# Review evidence from a complete document

Use the private registry when you need to trace a resume line to a particular file. The registry stores the original bytes, the parser's full text output and a reviewer-approved pairing of a heading with a complete claim line. An approval establishes the file and the text you reviewed. It cannot establish the document's authenticity or the truth of a claim.

## Walkthrough

Run these commands from the repository root. Keep the terminal private. The first command prints the complete extracted text, including any personal information it contains.

```sh
resumeforge source-add --file examples/project-source.txt
```

Review the original file alongside the numbered lines. Make sure the heading applies to the claim, including the surrounding dates, units, negations and qualifiers. Reject a line that depends on a qualification elsewhere or an extraction that loses the reading order. Use the printed `document` ID for the next command.

```sh
resumeforge source-approve --document DOCUMENT_ID --heading 1 --line 2 \
  --id beam --reviewer local-reviewer --reviewed --output private/beam.json

resumeforge optimize --resume examples/resume.txt --jd examples/optimization-jd.txt \
  --evidence private/beam.json --require-sources --output private/registered-run
```

The approval command creates a new JSON list and refuses to replace an existing file. For multiple claims, combine the records into one list with unique IDs. To verify, resume or roll back a run, keep all the same arguments including `--require-sources`. Use the same data directory when loading this evidence into the dashboard.

## Storage and compatibility

- The local registry lives in `sources/registry.sqlite` under `RESUMEFORGE_DATA_DIR` (default `private/jobs`). It is plaintext. Keep this directory and backups private. Removing a job or a career profile leaves the source registry intact. Removing the registry invalidates dependent claims and checkpoints.
- PDF, DOCX and UTF-8 TXT use the [bounded extraction worker](INGESTION.md). PDF layout, DOCX headers and hidden content need visual review. One-based line numbers identify the scope heading and statement. The receipt also records character offsets into the exact extraction, the reviewer label and both file and text hashes.
- The application only appends. Re-registering identical bytes with the same format and extraction reuses the document. Changing the file, extraction or review creates a different identity. The local machine owner still controls the database. Reviewer labels are self-reported.
- Every registered claim requires a matching approval and intact document. The optimizer, native editor and saved profiles reject missing links and altered claims. Strict mode also rejects self-attestations and older excerpt-only citations. Without the flag, existing scoped citations and explicit self-attestations remain usable under their [original rules](SOURCE_AND_PDF.md).
