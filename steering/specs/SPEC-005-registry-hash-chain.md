# SPEC-005: Registry, versions and hash chain (M3)

**Status:** done · **Milestone:** C1 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** BRD FR7, NFR4 · UC-04, UC-12 · D-008, D-009, D-013

## Problem / user story
As the auditor, I want every event stored in a signed hash chain so that I can prove the log hasn't been altered.

## Scope
- In: the tables in `architecture.md` §4 (SQLAlchemy Core, one schema), Alembic migrations, `append_event(tx, type, actor, subject)`, `register_document(file, actor)` (creates document + v1 with a unique random doc_id16, F1/F2/F3 and its log entry in one transaction), `verify_chain() -> Pass | BrokenAt(seq, reason)`. CLI `leaktrace register <file>` and `leaktrace verify-chain` on SQLite.
- Out: web pages (SPEC-010, SPEC-013).

## Acceptance criteria
- [ ] AC1: Each `change_log` row stores prev_hash, record_hash = SHA-256 of canonical JSON, and signature = HMAC-SHA256(Ko, record_hash).
- [ ] AC2: `verify_chain` passes on an untouched registry and returns the first broken seq when any field of any row is edited, a row is deleted, or rows are reordered (one test each).
- [ ] AC3: UPDATE/DELETE on `change_log` is refused by the database (SQLite trigger, Postgres grants), with a test for each dialect.
- [ ] AC4: Registering a document with < 87 spaces fails with "insufficient capacity" and writes nothing.
- [ ] AC5: A version, its upload row and its log entry are written in one transaction. A failure injected after the version insert leaves no version and no log entry.
- [ ] AC6: The full M3 test suite passes on SQLite and on Postgres 16.
- [ ] AC7: With Ko missing or set to the placeholder, the CLI and app refuse to start. Ko never appears in the DB, logs or output (grep test over a test run's DB dump and logs).

## Contract
- Migrations in `migrations/`; tables `users, recipients, documents, versions, downloads, uploads, trace_cases, change_log, rate_events`.

## Affected modules
M3, CLI.
