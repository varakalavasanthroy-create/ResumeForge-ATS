# Local file ingestion

The dashboard and POST /extract?filename=synthetic.pdf accept native-text PDF, DOCX and UTF-8 TXT. Raw bytes stay on the local server and are passed to an owned parser subprocess. The response gives extracted text, the exact uploaded-byte SHA-256 and warnings. Review the text before optimization. Jobs store the reviewed text; the upload digest identifies the source file and does not certify edited textarea content.

The original file is neither rewritten nor retained by this endpoint. Optimized text download is TXT. Strict native PDF editing remains a separate, more restrictive verified path. Image-only files, unsupported formats, encrypted PDFs, active/form/attached PDFs and excessive archives fail closed.

Limits are 5 MB input, 200,000 extracted characters, twenty PDF pages, 500 DOCX archive entries and 20 MB total declared uncompressed archive size. Directory traversal, embedded DOCX objects and macros are rejected. One parser is allowed at a time. The subprocess has a twenty-second wall timeout. On POSIX the parser also has eight CPU seconds after trusted parser initialization, rounded to whole CPU seconds.

The extraction worker has a 512 MiB memory budget. The separate editing worker has 768 MiB. Linux applies a hard address-space limit. On macOS, where the address-space limit is unreliable, the worker checks peak resident memory before reading input, every 50 milliseconds during work and before returning output. A worker that exceeds its budget stops without returning the document. Sampling can detect an allocation after it happens and does not prevent brief overshoots. Windows retains the input bounds and wall timeout without POSIX resource limits.

The HTTP middleware counts actual incoming bytes, checks the declared length and permits only same-origin mutations. Input validation errors omit submitted content. No TeX compiler, OCR, macros, document instructions or external hyperlinks are executed. The [separate editor](EDITING.md) accepts a restricted LaTeX grammar for a cited substitution.

These bounds reduce exposure but do not establish a general-purpose malicious-document sandbox. Run locally as a nonroot user, keep dependencies updated, and inspect extraction order. PDF hidden text, arbitrary columns, headers and text boxes are not certified by the ingestion engine. The system does not rasterize documents into optimized resumes.
