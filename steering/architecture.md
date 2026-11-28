# System Design — Leak-Tracing Demo System

**Status:** approved (2026-11-28) · **Updated:** 2026-11-28 · Decisions: see `decisions.md`
**Sources:** use-case PDF (UC-01…13), BRD (`University_of_Zimbabwe_Leak_Tracing_BRD_015942.docx`, FR1–8, NFR1–5), Chapter 3 methodology (Algorithms 3.1–3.3). FR9–FR15 come from the use-case PDF.

## 1. System at a glance
Two ways to drive one algorithm library:

```
                       ┌──────────── leaktrace (pure Python library, M1–M7) ────────────┐
 researcher ── CLI ───▶│ canonicalise · zero-watermark · registry · payload/embed ·     │──▶ SQLite file (research runs)
 harness (M8) ────────▶│ packager · extractor · attribution                              │
                       └───────────────────────────────▲─────────────────────────────────┘
                                                        │ import
                                        leaktrace.services (RBAC + use cases UC-01…13)
                                                        ▲
 browser ──HTTPS──▶ Streamlit app (M9, Streamlit Community Cloud) ──▶ managed PostgreSQL (hosted demo)
```

| Component | Responsibility | Tech | Runs on | Port (local) |
|---|---|---|---|---|
| `leaktrace` | M1–M7 algorithm + registry port | Python 3.12, stdlib, rapidfuzz, python-docx, PyMuPDF | — | — |
| `leaktrace.services` | One function per use case. Enforces roles and object checks, writes the change log | plain Python, SQLAlchemy 2 Core | — | — |
| `leaktrace_eval` | M8 corpus, attacks, metrics, stats | NumPy, pandas, SciPy, Faker, Jinja2, Pillow, scikit-image | researcher's laptop | — |
| CLI | `register`, `distribute`, `trace`, `evaluate` (FR8) | Typer | laptop | — |
| Streamlit app | User, Administrator and Auditor pages (M9) | Streamlit | Community Cloud (hosted); compose service `app` locally (1.0 / 1G) | 7125 |
| db | Hosted-demo system of record | Neon free-tier Postgres (hosted); `postgres:16` locally (0.5 / 512M) | Neon | 7120 |

There's no separate API, frontend, worker or Redis (D-014, D-010). Every operation stays under 1 s (BRD §3.1), so it runs inside the Streamlit script.

## 2. Module map (BRD M1–M9 → code)
| Module | Package path | Built in | Pure? |
|---|---|---|---|
| M1 Canonicaliser | `leaktrace/canonical.py` | C1 | yes |
| M2 Zero-watermark (F1, F2, F3) | `leaktrace/zerowm/` | C1 | yes |
| M3 Registry (hash chain, versions, logs) | `leaktrace/registry/` (port + SQLAlchemy Core adapter) | C1 | adapter does I/O |
| M4 Payload + embedder | `leaktrace/fingerprint/` | C0 (embed), C2 (payload+HMAC) | yes |
| M5 Packager (.txt, .docx, .pdf) | `leaktrace/packager/` | C2 | file I/O |
| M6 Extractor | `leaktrace/extract.py` | C0 | yes |
| M7 Attribution (ownership cascade, decode, align, upload checks, diff) | `leaktrace/attribution/` | C2, C3 (checks + diff) | yes |
| M8 Evaluation harness | `leaktrace_eval/` | C4 | — |
| M9 Interface | `leaktrace/cli.py`, `app/` (Streamlit pages) | C1 CLI → C3 web | — |

Domain modules import no web or DB framework. Keys come in as arguments, never from globals.

## 3. Algorithm parameters (one config file: `config/leaktrace.toml`)
| Parameter | Value | Source |
|---|---|---|
| Alphabet profile | Innamark DefaultTranscoding (D-025): data U+2008, U+2009, U+202F, U+205F = 0–3, LSB-first; separator U+2004 before each copy; fallback from the 17 candidates in [5] | BRD §3.1, Ch3 A1/A4 |
| Symbol ↔ 2-bit mapping, bit order | **from base paper [5]**; reproduced in C0 against the reference oracle | Ch3 A2 |
| Payload | version(1) ‖ docID16(2) ‖ recipientIndex(2) ‖ tag(2); tag = HMAC-SHA256(Kf, version‖docID‖index)[0:2] | BRD §2.2, Ch3 |
| Block | 28 data symbols + 1 separator = 29; cyclic over every U+0020 | Ch3 Alg 3.2 |
| Capacity floor | ≥ 87 ordinary spaces (3 blocks) | NFR3 |
| Canonical form | NFC → all space-like chars to U+0020 → collapse whitespace runs → normalise line endings → trim | BRD §2.2 |
| F3 | SHA-256 of canonical text | Ch3 |
| F1 | Neighbour word-length profile around a frequent keyword (Jalil et al. [14]); match by accuracy rate | Ch3 |
| F2 | Hashed 5-word shingles, winnowed; match by containment | Ch3 |
| F1/F2 match thresholds, winnow window, t1, t2 | fitted on the 30% tuning split in C4; provisional values in config until then | Ch3 §3.4.4 |
| Seeds | one master seed in config | NFR5 |

## 4. Domain model
One schema in SQLAlchemy Core serves both SQLite and Postgres (D-008). UTC timestamps, UUID primary keys, plus the 16-bit IDs the payload needs.

| Table | Key fields | Notes |
|---|---|---|
| `users` | id, name, email, password_hash, role (user/admin/auditor), token_version, created_at | name/email are the only personal data |
| `recipients` | index16 (unique, random), user_id | the pseudonymous link; auditor reads it, users can't (BRD "access-controlled table") |
| `documents` | id, title, published (bool), current_version_id | logical document |
| `versions` | id, document_id, number (1,2,…), doc_id16 (unique), canonical_text, F1, F2, F3, base_version_id, created_by, ownership_entry_id | = BRD ownership_records; one per version (FR11) |
| `downloads` | id, version_id, user_id, format, copy_sha256, at | = BRD distributions (FR3) |
| `uploads` | id, document_id, user_id, status (accepted/rejected/cancelled), reason, check_results (json), base_version_id, new_version_id, counts (json), note, at | every attempt kept |
| `trace_cases` | id, auditor_id, input_sha256, matched_version_id, ownership_feature, score, status (identified/inconclusive), recipient_index?, evidence (json), at | UC-11 |
| `change_log` | seq, at, event_type, actor_id, subject (json), prev_hash, record_hash, signature | **the only hash chain**; append-only |
| `rate_events` | key, at | rate-limit counters; pruned after 24 h; not chained |

**Invariants**
- Every write to `versions`, `downloads`, `uploads`, `trace_cases`, and every sign-up, appends one `change_log` entry **in the same transaction** (Flow 3 step 11).
- `record_hash = SHA-256(canonical JSON of {seq, at, event_type, actor_id, subject, prev_hash})`; `signature = HMAC-SHA256(Ko, record_hash)`. UC-12 recomputes both for every row and reports the first broken one.
- No row in `change_log` is ever updated or deleted. The DB role the app uses has no UPDATE/DELETE grant on that table (Postgres), and a trigger enforces the same in SQLite.
- Stored versions contain no alphabet spaces (canonical text only), so the master copy carries no fingerprint (FR12).
- Ko and Kf never appear in the DB, files, logs, API responses or evaluation output (NFR4).
- Inconclusive traces show exactly "Attributed leaker not found" with no scores or candidates (BRD §3.2).

## 5. Key flows
**Register (UC-04):** admin uploads .txt/.docx → extract text → capacity ≥ 87 spaces else "insufficient capacity" → M1 → M2 F1/F2/F3 → allocate doc_id16 → write version v1 + change_log entry in one transaction.

**Publish (UC-03):** admin toggles `published` → change_log entry.

**Download (UC-05):** user picks .docx/.pdf/.txt (PDF: own line layout that wraps at any space, SPEC-017) → M4 payload(version's doc_id16, user's index16, Kf) → embed in the **original** text of that version → M5 package → write `downloads` + log entry → stream the file. No copy is kept on the server; only its hash is.

**Upload replacement (UC-06/07/08), in this order (Flow 2):**
1. Extract text, keeping Unicode spaces (M5/M6; PDF via MuPDF `TEXT_PRESERVE_WHITESPACE`, paragraphs rebuilt from line geometry, D-026).
2. **Same document?** M7 F3 → F1 → F2 cascade against this document's versions. Fail → reject "This does not match the document".
3. **Fingerprint found?** Majority-vote block decode with HMAC check, else t1/t2 alignment over the closed set (users who downloaded a version of this document). Fail → hard reject "No fingerprint found. Download the current version and edit that copy.", flagged.
4. **Issued to this user?** Decoded index16 = the logged-in user's. Fail → reject "Copy issued to another user", flagged.
5. **Capacity?** ≥ 87 ordinary spaces after editing. Fail → reject.
6. **Current version?** Decoded doc_id16 = current version's. Fail → **warn** "You edited vN; current is vM" and diff against both.
7. M7 diff (canonical upload vs the version downloaded): word and paragraph counts, changed numbers/dates, full highlighted text.
8. User enters a required note → Confirm, or Cancel (logged as "cancelled", nothing stored).
9. M1 strips the fingerprint → M2 F1/F2/F3 → one transaction: new version (new doc_id16, base_version_id) + upload row + change_log entry → "vN saved".

Each reject writes an `uploads` row (status rejected, reason, check results) + log entry. Only the server-side session decides who the user is.

**Trace (UC-11):** auditor uploads/pastes text → M1 → cascade finds the version → M6/M7 decode or align over that version's downloaders → identified (name via `recipients`) or "Attributed leaker not found" → `trace_cases` + log entry.

**Change log, compare, verify (UC-09/10/12):** read-only queries. Filter by document, user, status and date; paginate; CSV export (D-007). Compare uses the same diff as step 7, run on two stored versions.

**Reset (UC-13):** admin only, behind a confirm dialog. Truncate all tables, re-seed from the seed file (admin, auditor, "Council Budget Memo" v1 published), start a fresh chain whose genesis entry records the reset.

## 6. Contracts (service layer, `leaktrace/services/`)
The Streamlit pages call these functions and nothing else. Each one takes the session's `Actor` (user id + role) first and checks it against the permission table before doing anything. Each returns a result object or raises a `ServiceError(code, message)`, which the page shows as a plain-language alert.

| Service function | Roles | Page |
|---|---|---|
| `sign_up`, `log_in`, `log_out` | public | Sign in |
| `list_documents`, `get_document` | user (published only), admin, auditor | Documents |
| `download(doc, format)` → bytes for `st.download_button` | user | Documents |
| `check_upload(doc, file)` → pending upload + summary | user | Upload replacement |
| `confirm_upload(upload, note)`, `cancel_upload(upload)` | user, own upload only | Upload replacement |
| `my_uploads` | user, own only | My history |
| `register_document`, `publish`, `reset_demo` | admin | Admin |
| `change_log(filters)`, `change_log_csv`, `compare(a, b)`, `trace(file_or_text)`, `verify_chain` | auditor | Auditor |

A pending upload keeps its canonical text and check results in the database (`uploads.status = pending`, expires in 15 min), not in `st.session_state`, so a page rerun or reconnect can't lose it.

## 7. Security
- Own email + password auth (self sign-up per UC-01): Argon2id hashes. After login, `st.session_state` holds only user id, role and `token_version`, re-checked against the DB on every rerun.
- One permission table (`leaktrace/services/permissions.py`) maps role → service functions. Deny by default; a test calls every service function as every role and asserts the denials. Pages hide controls, but the service layer enforces. Object checks: users see only their own uploads and history.
- Rate limits are counted in a DB table (`rate_events`), since there's no Redis: sign-up 5/h per session, login 10 failures/15 min per email plus backoff, uploads 20/h/user, trace 30/h, CSV export 10/h. Over the limit, the page shows "Too many attempts, try again in N minutes".
- Uploads: .txt/.docx only, ≤ 2 MB (`server.maxUploadSize`), docx parsed with python-docx (no macros run), text ≤ 50k words.
- Ko and Kf live in Streamlit secrets (hosted) or env vars (local, CLI), validated at startup; production refuses defaults or missing keys. Never in the repo, DB, files or logs.
- The diff view escapes all document text before adding highlight markup, so no raw HTML from uploads is ever rendered.
- 2FA is skipped for the seeded admin/auditor (D-011, proposed).

## 8. Resource and scaling plan
- Demo load is ~10 users and design load is 100 (10×). Community Cloud gives about 1 GB RAM per app, and the app sleeps when idle. That's acceptable for a demo; a cold start takes ~30 s.
- DB pool 2 + overflow 3 per app process (free-tier Postgres connection caps).
- Hot queries and their indexes: `change_log(at desc)`, `uploads(user_id, at)`, `downloads(version_id)`, `versions(document_id, number)`, unique `versions(doc_id16)`, unique `recipients(index16)`.
- Alignment cost grows with the number of downloaders × stream length. That's fine for ≤ 100 users; it's the first thing to profile if it grows.

## 9. Deployment and operations
- Dev: `docker compose up --build` runs `app` (Streamlit) + `db` (Postgres). Project name `leaktrace`, ports 7120 and 7125.
- Research runs: `pip install -e .[eval]` locally → `leaktrace …` CLI on a SQLite file. Results go to `results/` as CSV stamped with config + commit (gitignored).
- Hosted demo (C4): Streamlit Community Cloud deploys `app/Home.py` from a GitHub repo, with `requirements.txt` pinned and Python 3.12. Secrets (`DATABASE_URL`, `LEAKTRACE_KO`, `LEAKTRACE_KF`, seed passwords) go in the app's Secrets settings. The DB is Neon's free-tier Postgres (D-016), because Community Cloud's disk is wiped on every restart and a SQLite file there would lose the chain.
- Migrations: Alembic, run from the laptop against the managed DB before each deploy.
- Health: a sidebar status check (DB reachable, keys loaded). Logs never contain keys or document text.

## 10. Known limits
- Out of scope per the BRD: collusion, OCR/retyping, key compromise, cryptanalysis.
- Concurrent edits of one version only get the stale-version warning.
- The five-space alphabet may not survive some channels (risk R1). The C0 survival matrix decides the profile.
- Symbol mapping and bit order wait on the base paper [5] (blocks C0).
