# Decision Log

Each decision records **what**, **why**, what it **costs**, and what was **rejected**.

**Rules**
- **Append only.** To change a decision, add a new entry and mark the old one `Superseded by D-xxx`.
- **Status:** Accepted (in force) · Proposed (default until the owner confirms; agents follow it) · Superseded · Rejected.
- Agents add an entry whenever they choose between real alternatives (architecture, dependency, data model, API shape, infra). Small details go in `history.md`.
- The owner confirms Proposed entries by changing status, name and date.

| ID | Decision | Status | Date |
|---|---|---|---|
| D-001 | PostgreSQL as system of record | Accepted | YYYY-MM-DD |
| D-002 | Every service containerised with resource limits | Accepted | YYYY-MM-DD |
| D-003 | Holdout test plan hidden from agents, append-only per new feature | Accepted | YYYY-MM-DD |
| D-004 | PostgreSQL instead of the PDF's SQLite | Accepted | 2026-11-28 |
| D-005 | Milestones are the PDF's cycles C0–C4 | Accepted | 2026-11-28 |
| D-006 | Single-tenant demo: no `org_id` | Accepted | 2026-11-28 |
| D-007 | Change-log export is CSV, as the PDF asks | Accepted | 2026-11-28 |
| D-008 | One SQLAlchemy registry: SQLite for CLI/harness, Postgres for hosted demo | Accepted | 2026-11-28 |
| D-009 | Single hash chain in `change_log` covers every event | Accepted | 2026-11-28 |
| D-010 | No worker container; all work inline (<1 s) | Accepted | 2026-11-28 |
| D-011 | No 2FA for seeded admin/auditor in the demo | Accepted | 2026-11-28 |
| D-012 | One frontend with role-gated screens; template admin console dropped | Accepted | 2026-11-28 |
| D-013 | Random 16-bit recipient index per user, global | Accepted | 2026-11-28 |
| D-014 | Web demo is a Streamlit app on Streamlit Community Cloud | Accepted | 2026-11-28 |
| D-017 | Canonical form keeps paragraph breaks | Accepted | 2026-11-28 |
| D-016 | Hosted database is Neon free-tier Postgres | Accepted | 2026-11-28 |
| D-018 | A verified tag for an unissued copy means abstain, never fall back to alignment | Accepted | 2026-11-28 |
| D-019 | Fit t1/t2 so the 95% upper bound of false accusations ≤ 1% on the tuning split | Accepted | 2026-11-28 |
| D-020 | .docx text model: body paragraphs only; tabs/breaks kept; headers, footers, tables not fingerprinted | Accepted | 2026-11-28 |
| D-021 | Each version's master is its canonical text (plus a fingerprint-free .docx when uploaded as .docx) | Accepted | 2026-11-28 |
| D-022 | Seeding and reset write one genesis log entry describing the seed | Accepted | 2026-11-28 |
| D-023 | A download is logged when the copy is prepared (Streamlit needs the bytes before the click) | Accepted | 2026-11-28 |
| D-024 | App uses the thresholds fitted by the full evaluation | Accepted | 2026-11-28 |
| D-015 | Base method = Innamark [5]; reference library as C0 oracle; mapping in config | Accepted | 2026-11-28 |
| D-025 | Alphabet mapping and stream order follow Innamark; parity shown on its published sample, not by running its CLI | Accepted | 2026-11-28 |
| D-026 | PDF in the web demo: own line layout, whitespace-preserving reader, paragraphs from line geometry | Proposed | 2026-11-28 |

---

### D-001: PostgreSQL as system of record
- **Status:** Accepted
- **Decision:** Postgres 16 with migrations from day one. Tests run against a Postgres test DB in a container.
- **Why:** Concurrency, multi-replica writes, JSONB/UUID types, RLS for tenancy, managed hosting everywhere.
- **Costs:** One more container in dev.
- **Rejected:** SQLite (single writer, no network access, diverges from prod types; acceptable only for single-user desktop data).

### D-002: Every service containerised with resource limits
- **Status:** Accepted
- **Decision:** Multi-stage Dockerfiles, non-root, healthchecks; compose declares CPU/memory limits for every service.
- **Why:** Reproducible environments; limits surface leaks and size hosting.
- **Costs:** Slightly slower inner loop; mitigated with bind mounts in dev.

### D-003: Holdout test plan hidden from agents
- **Status:** Accepted
- **Decision:** `steering/holdout/test-plan.md` is blocked for agents by `permissions.deny` rules in `.claude/settings.json` (Read/Edit/Write on the folder, and any Bash command naming it). Only the owner edits it, in their own editor. Cases are only appended, never edited, and only for a new `Kind: new-feature` SPEC. Results reach agents in `test-results.md` as SPEC references.
- **Why:** If builders see the tests they optimise for the tests, not the spec.
- **Costs:** Guardrail, not a security boundary. Committed with the repo, so anyone with repo access can read it — keep the repo private.
- **Rejected:** Instruction-only ("don't read it") — not enforced.

### D-004: PostgreSQL instead of the PDF's SQLite
- **Status:** Accepted · Bee · 2026-11-28
- **Context:** The use-case PDF names SQLite tables (users, documents, versions, downloads, uploads, change_log, trace_cases) and an SQLite transaction for step 11. D-001 requires PostgreSQL for hosted multi-user apps, and the PDF itself calls this a hosted multi-user demo.
- **Decision:** PostgreSQL with the same seven tables; version + upload row + change-log entry written in one transaction.
- **Why:** Concurrent logins and uploads; matches D-001; same transactional guarantee.
- **Costs:** One extra container; departs from the PDF's wording.
- **Rejected:** SQLite (single writer; would need a decision overriding D-001).

### D-005: Milestones are the PDF's cycles C0–C4
- **Status:** Accepted · Bee · 2026-11-28
- **Decision:** Use C0–C4 as milestones. "build C0" replaces "build M1".
- **Why:** The PDF uses M1–M9 for modules (canonicaliser, zero-watermark, registry…), so template milestone labels would collide.
- **Costs:** Differs from template wording.
- **Rejected:** Renaming the PDF's modules.

### D-006: Single-tenant demo, no `org_id`
- **Status:** Accepted · Bee · 2026-11-28
- **Decision:** One deployment = one demo; RBAC by role (User, Administrator, Auditor) plus object checks (a user sees only their own uploads).
- **Why:** The PDF has no organisations.
- **Costs:** Multi-org would need a migration later.
- **Rejected:** Template `org_id` on every row.

### D-007: Change-log export is CSV
- **Status:** Accepted · Bee · 2026-11-28
- **Decision:** UC-09 exports CSV, as the PDF states.
- **Why:** Owner's explicit direction outranks the template's .xlsx default.
- **Costs:** Less friendly in Excel than a styled xlsx.
- **Rejected:** xlsx (template default).

### D-008: One registry schema, two databases
- **Status:** Accepted · Bee · 2026-11-28 (via D-016)
- **Context:** D-004 (approved) chose PostgreSQL. The BRD (§3.1) and Chapter 3 make an embedded SQLite file a hard constraint for the research prototype ("client-server database engines are excluded").
- **Decision:** M3 is written once in SQLAlchemy Core behind a registry port. The CLI and evaluation harness use a SQLite file (BRD-compliant, reproducible on a laptop). The hosted web demo uses PostgreSQL (D-004). Both dialects run the M3 test suite in CI.
- **Why:** Meets the BRD for the dissertation results and the multi-user needs of the hosted demo without two code paths.
- **Costs:** Tests run on two dialects; JSON columns limited to what both support.
- **Rejected:** Postgres everywhere (breaks the BRD constraint); SQLite everywhere (overrides approved D-004, weak for concurrent web users).

### D-009: One hash chain in `change_log`
- **Status:** Accepted · Bee · 2026-11-28
- **Decision:** Every event (sign-up, version, download, upload attempt, trace case, publish, reset) is one `change_log` entry with prev_hash, record_hash and an HMAC(Ko) signature. Ownership records link to their entry.
- **Why:** UC-12 verifies one chain; the BRD's ownership-record chain and the PDF's change-log chain become the same thing.
- **Rejected:** Separate chains per table (more to verify, same guarantee).

### D-010: No worker container
- **Status:** Accepted · Bee · 2026-11-28
- **Decision:** Register, download, upload checks and trace run in the request. The harness runs from the CLI.
- **Why:** The BRD requires < 1 s per operation; a queue adds a container and failure modes for nothing.
- **Costs:** A slow request blocks one worker. Revisit if p95 > 1 s.
- **Rejected:** Celery worker (template default).

### D-011: No 2FA for seeded admin/auditor
- **Status:** Accepted · Bee · 2026-11-28
- **Decision:** Strong generated passwords plus login rate limits; no TOTP.
- **Why:** Fictional demo accounts, reset on demand; the template's 2FA would add a spec with no research value.
- **Costs:** Below the template security baseline. Must be revisited before any real deployment.

### D-012: One frontend, role-gated screens
- **Status:** Accepted · Bee · 2026-11-28
- **Decision:** User, Administrator and Auditor screens live in one React app; the server enforces roles. `steering/admin-console.md` (Vision-SL HQ pattern: billing, leads, licences) was deleted because none of it applies.
- **Why:** The admin side is three actions (register, publish, reset).
- **Rejected:** A separate admin deployable.

### D-013: Random global 16-bit recipient index
- **Status:** Accepted · Bee · 2026-11-28
- **Decision:** Each user gets an unused random index16 at sign-up (cap 65,536 users).
- **Why:** The index is in every copy; sequential numbers would leak sign-up order. The PDF assigns the index at sign-up, not per document.
- **Rejected:** Per-document indices (BRD wording); sequential IDs.

### D-014: Streamlit on Streamlit Community Cloud
- **Status:** Accepted · Bee · 2026-11-28 (owner: "I want to host via Streamlit")
- **Decision:** M9 web demo is one Streamlit app calling a framework-free service layer (`leaktrace.services`). Hosted on Streamlit Community Cloud from a GitHub repo, with a managed Postgres free tier (Neon or Supabase) as the database. Streamlit secrets hold keys and DB URL.
- **Why:** Owner direction; matches the BRD (§3.1 "Streamlit or React") and Chapter 3 (Streamlit recommended, avoid full web frameworks); free hosting.
- **Costs:** Template rules adapted: no separate frontend/backend containers or HTTP API (service layer is the contract); rate limits in a DB table instead of Redis; app sleeps when idle; needs a GitHub repo; cloud disk is ephemeral, so no SQLite in the cloud.
- **Rejected:** FastAPI + React (more code, not needed for the demo).
- **Supersedes:** the FastAPI/React/Redis parts of the first design draft.

### D-015: Base whitespace method and reference oracle
- **Status:** Accepted · Bee · 2026-11-28
- **Context:** Chapter 3 cites base method [5] (five-space alphabet, Kotlin reference library by its authors; Hellmeier's dissertation is [17]). This matches Innamark (Hellmeier et al., Fraunhofer ISST / TU Dortmund, IEEE Access 2025, arXiv 2502.12710; earlier "TREND").
- **Decision:** Treat the Innamark paper as the C0 spec and its open-source Kotlin library/CLI as the reference oracle. Symbol ↔ bit mapping, bit order and separator live in `config/leaktrace.toml`, so C0 can start on mapping-independent invariants (round trip, character count unchanged, only U+0020 replaced) before the oracle parity check.
- **Why:** Ch3 A2 and risk R5 make parity with the reference implementation the evidence of correct reproduction; a config-driven mapping keeps C0 unblocked.
- **Costs:** Running the Kotlin CLI needs a JVM on the laptop for the parity tests (not in the hosted app).
- **Open:** Sarah to confirm [5] is Innamark and that its five characters match U+2004/2008/2009/202F/205F.

### D-016: Hosted database is Neon free-tier Postgres
- **Status:** Accepted · Bee · 2026-11-28
- **Context:** The demo must cost nothing. Streamlit Community Cloud wipes local files on restart, so SQLite there would lose the change log.
- **Decision:** Neon free-tier Postgres for the hosted demo; SQLite stays for CLI and harness (D-008). Connection string in Streamlit secrets.
- **Why:** $0, data persists across restarts, and the same SQLAlchemy code runs on both databases.
- **Costs:** One external account; brief cold start when Neon scales to zero; free-tier storage and compute caps (ample for the demo).
- **Rejected:** Self-re-seeding SQLite (data lost on every restart); Supabase (pauses after inactivity); Firebase (second storage implementation, hash chain and filters harder in Firestore).

### D-017: Canonical form keeps paragraph breaks
- **Status:** Accepted · Bee · 2026-11-28 (owner: \"choose the best approaches and implement\")
- **Context:** The BRD says "whitespace runs collapsed" but doesn't say whether newlines collapse too. UC-08 needs paragraph counts.
- **Decision:** Collapse horizontal whitespace to one U+0020; normalise line endings to `\n`; trim each line; reduce 3+ newlines to 2. Zero-width (Cf) characters are not whitespace.
- **Why:** Keeps paragraph structure for the change summary while staying fingerprint-blind.
- **Costs:** F3 changes if someone only re-wraps paragraphs; F1/F2 still match.
- **Rejected:** Collapsing all whitespace including newlines (loses paragraphs).

### D-018: Abstain on a verified tag for an unissued copy
- **Status:** Accepted · Bee · 2026-11-28 (owner: \"choose the best approaches and implement\")
- **Context:** The quick evaluation's outsider control (Ch3 scenario 2) produced a false accusation: the copy's tag verified but named a recipient index never issued; tracing then fell back to alignment over issued recipients and named one.
- **Decision:** If a tag verifies, it is decisive. If it names a copy that wasn't issued, return "Attributed leaker not found" (tracing) or "Copy issued to another user" (upload check). Alignment runs only when no tag verifies.
- **Why:** Never accuse on weaker evidence than we already hold (BRD §2.2 anti-false-accusation rule).
- **Costs:** None measurable.
- **Rejected:** Treating an unissued tag as "no fingerprint".

### D-019: Threshold fitting rule
- **Status:** Accepted · Bee · 2026-11-28 (owner: \"choose the best approaches and implement\")
- **Decision:** On the tuning split only, choose the most accurate (t1, t2) whose false-accusation rate among alignment-decided trials has a 95% Wilson upper bound ≤ 1% (Ch3 target). If the data can't support that bound, use the strictest setting. Ownership θ1/θ2: most true positives with zero false positives on tuning (incl. unregistered documents).
- **Why:** A plain "≤ 1% observed" overfits small tuning sets (the quick run chose t2 = 0 and then accused on the held-out split).
- **Costs:** Lower identification on small tuning sets.

### D-020: .docx text model
- **Status:** Accepted · Bee · 2026-11-28 (owner: \"choose the best approaches and implement\")
- **Decision:** Text = body paragraphs joined by a blank line; inside a paragraph `w:t` text, `w:tab` → tab, `w:br`/`w:cr` → newline. Only `w:t` spaces carry fingerprint symbols. Headers, footers, footnotes, text boxes and tables are left unmarked.
- **Why:** Keeps run formatting intact (SPEC-007 AC2) and makes the k-th space the same in file and text.
- **Costs:** Text in tables/headers is not fingerprinted (less capacity in table-heavy documents).

### D-021: Version masters
- **Status:** Accepted · Bee · 2026-11-28 (owner: \"choose the best approaches and implement\")
- **Decision:** Every version stores its canonical text; .txt downloads embed into it. If the version came from a .docx, a fingerprint-free copy of that .docx (alphabet → U+0020) is kept and .docx downloads embed into it, preserving formatting.
- **Why:** The stored master never carries anyone's mark (FR12) and F3 of any copy's canonical form equals the version's.
- **Costs:** .txt downloads show canonical spacing (no double spaces or tabs).

### D-022: Seed and reset genesis entry
- **Status:** Accepted · Bee · 2026-11-28 (owner: \"choose the best approaches and implement\")
- **Decision:** Seeding (first run) and reset write one `demo_seeded` / `demo_reset` entry that records the seeded account IDs, the document, its version, doc_id16 and content hash (and who reset). The v1 ownership record links to that entry.
- **Why:** SPEC-015 AC1 asks for exactly one log entry after a reset, while keeping the seed itself in the chain.

### D-023: When a download is logged
- **Status:** Accepted · Bee · 2026-11-28 (owner: \"choose the best approaches and implement\")
- **Decision:** "Prepare my copy" builds the fingerprinted file and logs the download; the browser download button then serves those bytes.
- **Why:** Streamlit's download button needs the file before the click, and logging on every page rerun would record downloads that never happened.
- **Costs:** A prepared copy that is never saved is still logged as issued (conservative for tracing).

### D-024: App uses the fitted thresholds
- **Status:** Accepted · Bee · 2026-11-28 (owner delegated the choice)
- **Decision:** `config/leaktrace.toml` takes the values fitted on the tuning split of `results/eval-full-ebdf06a9465b`: t1 0.60, t2 0.02, θ1 0.60, θ2 0.05 (were provisional 0.70, 0.10, 0.90, 0.25).
- **Why:** The live demo must behave as the reported results say; thresholds are not hand-tuned after seeing test results (Ch3 §3.4.5).
- **Evidence:** 277 tests pass on SQLite + Postgres with the new values, incl. "no unrelated document accepted" (50×50) and all control cases.
- **Costs / risk:** Documents sharing large boilerplate with a registered one can pass ownership (F9 in `docs/failure-modes.md`); this also happened with the provisional θ2. Recipient attribution is unaffected (needs the fingerprint).
- **Rejected:** Keeping provisional values (untested against the corpus); hand-picking stricter values (post-hoc tuning).

### D-025: Innamark mapping and known-answer parity
- **Status:** Accepted · Bee · 2026-11-28 (owner: "align with the missing components")
- **Context:** D-015 left the symbol mapping provisional until an oracle check. No JVM is installed, and Innamark's LICENSE says a separate Fraunhofer patent licence is needed to *use* the software (pending DE 10 2023 125 012.4 / WO2025056772A1); the MIT grant covers code only. Innamark publishes `samples/lorem_ipsum.txt` and the same text watermarked with the raw bytes `Hello World!`.
- **Decision:** (1) Adopt Innamark's `DefaultTranscoding`: data U+2008, U+2009, U+202F, U+205F = digits 0–3; separator U+2004; each byte → four base-4 digits, least significant first; stream = separator ‖ payload, cycled over every U+0020 (`PlainTextWatermarker.getSeparatedWatermark`). (2) Show parity with a known-answer test on the published sample (`tests/test_reference_sample.py`): our `embed` reproduces the reference file byte for byte, and our extractor reads `Hello World!` back. The two sample files are vendored as test data with a NOTICE; no Innamark code is copied or run. `test_oracle.py` (live CLI) stays as an optional extra check.
- **Why:** Ch3 A2 requires the same input to give the same output as the reference; a published input/output pair from the authors is that evidence, and it avoids running software whose use needs a patent licence.
- **Differences from Ch3 text:** Alg 3.2 line 5 writes `symbols ‖ SEPARATOR`; the reference puts the separator first. Same cycle shifted by one position; capacity (29 spaces per copy) and tracing are unchanged. Chapter 3/4 should state the reference order.
- **Costs:** Mapping change invalidates earlier fingerprinted copies: any registry built before this commit (local `registry.db`, a hosted demo DB) must be reset. Evaluation and survival results were re-run.
- **Risk (owner):** The patent notice may also bear on re-implementing the method, not only on running Innamark. For a non-commercial dissertation this is usually covered by research-use exemptions, but Sarah should confirm with the supervisor or email innamark@isst.fraunhofer.de, and the dissertation should cite the patent application.
- **Rejected:** Downloading a JDK and running the Innamark CLI (patent-licence condition; heavy toolchain); keeping the provisional mapping (fails A2).

### D-026: PDF in the web demo
- **Status:** Proposed · 2026-11-28 (owner: "make this work for pdfs")
- **Context:** F1 recorded that PDFs lose every alphabet space. Probing showed the PDF files keep all five code points (PyMuPDF and LibreOffice producers, distinct glyphs, ToUnicode intact); our reader passed `flags=0`, which makes MuPDF turn them into U+0020. poppler `pdftotext` also normalises them. Separately, PyMuPDF's `insert_textbox` wraps only at U+0020, so our PDF copies split words mid-word.
- **Decision:** (1) Read with `TEXT_PRESERVE_WHITESPACE`. (2) Rebuild the text model from line geometry: a line that ends in a space-like character continues the paragraph; otherwise a vertical gap over 1.75 × font size (or a page break) starts a new paragraph (`\n\n`), else it is a manual line break (`\n`). (3) Write PDFs with our own greedy layout that breaks at any space and keeps the space at the line end. (4) Offer PDF in register, download, upload and trace. (5) Install `fonts-dejavu-core` (Streamlit `packages.txt`, Dockerfile) and pin PyMuPDF.
- **Why:** Recovers the fingerprint from PDF files without changing the alphabet or the method; the upload/trace flows take the file, not text copied from a viewer.
- **Costs / risk:** Text copied out of a PDF viewer is still a separate channel and may lose the spaces (poppler does); third-party PDF headers, footers and page numbers are read as body text and show as changes. PyMuPDF is AGPL-3.0: the hosted demo must link to its public source.
- **Rejected:** Payload in PDF metadata or an invisible text layer (stripped by any re-export, a second mechanism to evaluate); word-shift layout coding (new method, outside the BRD); keeping PDF CLI-only.

<!-- Template:
### D-xxx: Title
- **Status:** Proposed · YYYY-MM-DD
- **Context:**
- **Decision:**
- **Why:**
- **Costs:**
- **Rejected:**
-->
