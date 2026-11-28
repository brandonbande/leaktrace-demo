# Product Brief — Leak-Tracing Demo System

**Status:** approved (2026-11-28) · **Owner:** Bee · **Updated:** 2026-11-28
**Context:** Research artefact for Sarah Shamiso Duri's dissertation (University of Zimbabwe, DSRM, 12 weeks).
**Sources (`docs/source/`):** `use-case-spec.pdf` (UC-01…13, FR9–15), `BRD.docx` (FR1–8, NFR1–5), `chapter3-methodology.docx` (algorithms, corpus, attacks, metrics). Where these disagree, the use-case PDF wins for the web demo and the BRD wins for the research prototype.

## 1. Problem
Confidential documents get edited by several people and sometimes leak. Owners can't easily prove who changed what, or which recipient's copy escaped. This demo shows a controlled editing cycle. Every downloaded copy carries an invisible whitespace fingerprint unique to that user and version. The system uses it to (a) confirm, at upload, that a replacement really came from the uploader's own copy, and (b) trace any copy found outside the system back to the person it was issued to. An auditor sees a tamper-evident, hash-chained log of every version.

## 2. Users and roles
| Role | Account | Goal | Can't |
|---|---|---|---|
| User (fictional in demo) | Self sign-up, active immediately | Download current version, upload an edited replacement, see their own change summaries and history | See others' uploads, the full log, registry or keys |
| Administrator | Seeded | Register and publish documents, reset the demo | Change or delete log entries |
| Auditor | Seeded | Full change log, compare any two versions, trace a leaked copy, verify the registry chain | Upload versions, edit the log, see keys |
| Registry + key store (system) | — | Store versions, log and records in a hash chain; hold Ko and Kf as host secrets | Appear in any file, log or result |

Editing happens outside the system (Word, Notepad, Google Docs). The system sees the file only at download and at upload.

## 3. Scope
Built in the PDF's five development cycles (they replace the template's M1/M2 labels; see D-005):

| Cycle | Build | Use cases |
|---|---|---|
| C0 | Whitespace embed/extract library (core of M4, M6); channel survival matrix incl. Word .docx round trip | — |
| C1 | M1 canonicaliser, M2 zero-watermark (F1/F2/F3), M3 versioned hash-chained registry | UC-03, UC-04, UC-12 |
| C2 | M4 payload + HMAC tag, M5 packager, M6 extractor, M7 decode/align | UC-05, UC-11 |
| C3 | Web app: accounts, download, upload replacement + checks, change summary, fingerprint strip, versions, change log, compare | UC-01, 02, 06, 07, 08, 09, 10 |
| C4 | Hardening, M8 evaluation harness, demo reset, hosting | UC-13, full scenario |

- **Non-goals:** real documents or people; concurrent editing of one version (only a "stale version" warning); recipient collusion, retyping/OCR, key compromise; admin approval of accounts.
- **Fixed rules:** an upload with no readable fingerprint is always rejected. Upload checks run in order: same document → fingerprint present → issued to this user → capacity (≥87 ordinary spaces) → current version (warn only). A saved version contains none of the special spaces.

## 4. Load and constraints
| Metric | Demo | Design for (10×) |
|---|---|---|
| Active users | ~10 (scenario: admin, auditor, Chipo, Bob) | 100 |
| Documents / versions | 1–3 docs, tens of versions | hundreds |
| Peak req/s | <5 | 50 |
| Hosting | Hosted demo deployment (was localhost-only in the BRD) | — |
Target single node: 1 vCPU / 2 GB (to confirm, Q4).

## 5. Success measures
- Main scenario passes: Chipo sees her exact changes before saving; the auditor sees v2 with her name, her note, "all checks passed" and hashes; v1↔v2 compare works; chain check passes.
- All five control cases behave as specified (wrong user, stale version, unrelated document, no fingerprint, leaked v2 traced).
- C0: extract(embed(T, P)) = P for 100% of test texts; Word keeps all five spaces after save.
- C2: correct user named for 100% of unedited downloads; zero false accusations.
- C4: seeds reproduce results.

## 6. Privacy and compliance
Fictional people only (`@example.com`). Each user gets a pseudonymous recipient index; the index→name link sits in an access-controlled table. Keys Ko and Kf live only as host secrets — never in the repo, database, files or logs (NFR4). The change log is read-only and hash-chained.

## 7. Open questions
Resolved 2026-11-28 (owner: "go with your defaults"): Postgres for the hosted demo (D-004, refined by D-008), cycles C0–C4 (D-005), CSV export (D-007), FastAPI + React + Typer CLI, product name "Leak-Tracing Demo System". BRD and Chapter 3 received.

Still open:
1. **Confirm base paper [5] = Innamark** (D-015) and its five characters. Needed before C0's oracle parity check, not before C0 starts.

Hosting resolved: Streamlit Community Cloud + managed Postgres free tier (D-014).
