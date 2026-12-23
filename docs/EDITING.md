# Guided editing on your computer

Start `resumeforge serve` and open http://127.0.0.1:8000 on the same computer. The workbench is for one local user. Never expose it on a shared network.

1. Open **Career evidence**. Load the saved profile, or choose **New self-attestation**. Enter a unique ID, an employer or project, a complete claim with its limitations, and its basis. Confirm the wording and add it to the draft.
2. Review the draft, then save the profile. A concurrent change requires a reload. A self-attestation retains its own status. Cited records and records with structured constraints are read-only in this form. The advanced JSON field remains available for importing [reviewed claims](SOURCES.md).
3. Open **Compare and edit a source document**. Supply the original file, select one cited replacement and enter the exact existing line. It must occur once directly under the matching heading. The server rechecks the citation before editing.
4. Choose **Verify and compare**. Read the diff and receipt. For PDFs compare each original and edited page. Download the revised file separately. Changing the file, record or original line clears the old result. This one-off edit leaves optimization jobs and their versions untouched.

| File | Accepted source | What to check |
| --- | --- | --- |
| PDF | [Verified Courier subset](SOURCE_AND_PDF.md), equal-width ASCII | Independent text and RGB verification covers every page. PNGs are previews. The downloaded PDF retains editable text operators. |
| DOCX | Simple paragraph body, heading and claim each in one visible text run | A reopened document must contain exactly the expected text. Recheck pagination in Word. Complex runs, tables, external relationships and macros are refused. |
| LaTeX | Original UTF-8 article or report with literal lines and section or subsection headings | The editor escapes dollar, percent, ampersand, hash and underscore. Supply the actual source. No compilation or layout check runs. |

A minimal supported source for a record scoped to “Academic project” and an original line of “Used CFD.” follows.

```tex
\documentclass{article}
\begin{document}
\section*{Academic project}
Used CFD.
\end{document}
```

Each request accepts a document up to 5 MB and runs in a separate, time-limited process. Treat the comparison, downloads and receipts as private. The one-off editor makes no attempt to sanitize unrelated content in the original file. Open only trusted documents.
