# SPEC-002: Channel survival matrix

**Status:** building · **Milestone:** C0 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** BRD §3.1, NFR2 · Ch3 A4, A6, decision gate · risk R1

## Problem / user story
As the researcher, I want to know which of the five spaces survive each real channel so that the alphabet profile is chosen on evidence.

## Scope
- In: CLI `leaktrace survival make` (writes known-payload test files: .txt, .docx, .pdf); `leaktrace survival check <file> --channel <name>` (extracts, compares, appends a row); automated round trips for python-docx save and LibreOffice headless (.docx → .docx, .docx → .pdf → text); `results/survival.csv`; failure-mode catalogue `docs/failure-modes.md`.
- Out: carrying out the manual channel steps (Sarah does those with her own test accounts).

## Acceptance criteria
- [ ] AC1: `survival make` writes files whose embedded payload and per-space positions are recorded in a manifest (JSON next to the files).
- [ ] AC2: `survival check` records per channel: survival rate of each of the five spaces, which character replaced each lost space, and the symbol error rate.
- [ ] AC3: The automated Word round trip (python-docx save, LibreOffice re-save) shows all five spaces kept, or the test fails and names the lost ones.
- [ ] AC4: The CSV lists every channel in BRD §3.1 (plain editor, VS Code, Word, LibreOffice, 2 PDF viewers, 2 e-mail clients, Teams, WhatsApp Web, Google Docs) with a status: measured / not yet run.
- [ ] AC5: A channel that loses a space flags that space in the alphabet profile; if no profile works for a channel, it's written as a limitation in `docs/failure-modes.md`.
- [ ] AC6: The file is the input for M8 baseline B1 (SPEC-014).

## Non-functional
- Uses only the researcher's own test accounts; no test document is posted publicly.

## Affected modules
M4, M5 (basic writers), M6, CLI.
