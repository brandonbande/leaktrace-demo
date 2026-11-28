# SPEC-007: Distribution packager and file reader (M5)

**Status:** done · **Milestone:** C2 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** BRD FR3, NFR1 · UC-05 · Ch3 M5

## Problem / user story
As a user, I want my fingerprinted copy as .docx or .txt (and the researcher as .pdf too) so that I can edit it in my usual tools.

## Scope
- In: `package(original_file, fingerprinted_text, format)` for .txt (UTF-8, no BOM), .docx (spaces replaced inside existing runs; formatting, styles and paragraphs kept) and .pdf (PyMuPDF; CLI only — superseded by SPEC-017: PDF in the web demo too). `read_text(file)` for .txt/.docx/.pdf that keeps every Unicode space. CLI `leaktrace distribute <doc> --recipients N --format docx|txt|pdf` writes one copy per recipient and logs each copy's SHA-256 in `downloads`.
- Out: web download page (SPEC-010).

## Acceptance criteria
- [ ] AC1: For .txt and .docx, `read_text(package(...))` gives back exactly the fingerprinted text (code-point equality).
- [ ] AC2: The .docx copy has the same paragraphs, runs and run formatting as the original (structural compare); only space characters differ.
- [ ] AC3: Character count difference between original and copy is 0, and canonical edit distance is 0 (NFR1).
- [ ] AC4: Every copy's SHA-256 is written to `downloads` with version, recipient and UTC time, and a log entry is added.
- [ ] AC5: .pdf output is produced. Whether the spaces survive text extraction is reported by SPEC-002, not asserted here.
- [ ] AC6: A .docx with macros or > 2 MB is rejected with a plain message.

## Affected modules
M5, M3, CLI.
