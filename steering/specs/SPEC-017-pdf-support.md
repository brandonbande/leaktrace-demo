# SPEC-017: PDF copies in the web demo

**Status:** done · **Milestone:** C4 · **Owner:** Bee
**Kind:** change
**Traces to:** Owner request 2026-11-28 ("make this work for pdfs") · BRD FR3, NFR1 · UC-04, UC-05, UC-06, UC-11 · D-026 · F1

## Problem / user story
As a user, I want my fingerprinted copy as a PDF, and to upload a PDF back, so that the demo covers the format people most often forward.
As an auditor, I want to trace a leaked PDF file so that a PDF leak names the recipient.

## Scope
- In: M5 PDF writer that wraps lines at any space (no word is split) and keeps the fingerprint spaces; PDF reader that keeps
  the code points and rebuilds paragraphs from line geometry; PDF in admin register, user download/upload and auditor
  trace; plain messages for password-protected, damaged, text-less and over-long PDFs; PyMuPDF and a font on the hosts.
- Out: text copied out of a PDF viewer (a channel, measured by SPEC-002); scanned PDFs (OCR, F7); PDF form fields,
  annotations, headers/footers of third-party PDFs (read as body text).

## Acceptance criteria
- [x] AC1: `read_text(package(text, payload, "pdf"))` returns the fingerprinted text exactly (code-point equality), for
  multi-page documents and paragraphs with manual line breaks (property test).
- [x] AC2: No word is split across lines in the PDF copy.
- [x] AC3: A .docx copy converted to PDF by LibreOffice still identifies its recipient (survival matrix row, SER 0).
- [x] AC4: A user can download a .pdf copy; uploading it unchanged passes all checks with 0 changes; another user
  uploading it is rejected with "Copy issued to another user."; tracing it names the recipient.
- [x] AC5: An admin can register a document from a PDF.
- [x] AC6: Password-protected, damaged, text-less PDFs and PDFs over `max_pdf_pages` are rejected with a plain message.
- [x] AC7: The hosted app and the compose image can build PDFs (PyMuPDF pinned; DejaVu font installed).

## Contract
- `MIME` gains `pdf`; `downloads.format` already free text. No migration.
- `read_text(..., allow_pdf=...)` keyword removed: every surface accepts PDF.
- Config: `[limits] max_pdf_pages`.

## Non-functional
- Limits: 2 MB, 50k words, 200 pages. Rate limits unchanged.
- Security: PDFs are parsed by MuPDF in-process; size/page caps bound the work. Password-protected files are not opened.
- Licence: PyMuPDF is AGPL-3.0; the hosted demo must keep its source public (see D-026).

## Affected modules
M5 (`packager/pdf_io.py`, `files.py`), services `documents`, app views (user, admin, trace), CLI, survival, infra.
