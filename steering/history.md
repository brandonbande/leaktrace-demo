# History

What changed and why. **Newest first. Append-only** — correct mistakes with a new entry.

Format:
```
## YYYY-MM-DD: Short title
- **What:** the change, one or two lines
- **Why:** spec, decision or request it serves
- **Evidence:** commands run, tests passed, images rebuilt
- **Refs:** SPEC-xxx, D-xxx, commit
```

---

## 2026-11-28: PDF copies in the web demo (SPEC-017)
- **What:** PDF reader keeps Unicode spaces (`TEXT_PRESERVE_WHITESPACE`) and rebuilds paragraphs/line breaks from line geometry; PDF writer uses its own layout (wraps at any space, no split words, fonts subset: ~37 KB/page instead of ~790 KB); PDF offered in register, download, upload and trace; plain messages for damaged, password-protected, text-less and > 200-page PDFs; PyMuPDF pinned in `requirements.txt`, `packages.txt` + Dockerfile install DejaVu. D-026 proposed.
- **Why:** Owner: "make this work for pdfs and ensure that the system demo is ready". Probing showed F1 was caused by our reader (`flags=0`), not by the PDF files; the old writer also split words mid-word (PyMuPDF wraps only at U+0020).
- **Evidence:**
  - `pytest -m "not oracle"` (SQLite): 185 passed, 111 skipped (Postgres variants, no TEST_DATABASE_URL in this session), 3 deselected. New `tests/test_pdf.py`: 10 passed incl. 40-example Hypothesis round trip and a LibreOffice docx→pdf run.
  - `leaktrace survival auto`: LibreOffice docx→pdf and PyMuPDF pdf, read by MuPDF: SER 0 (was 1.0); same files via poppler `pdftotext`: SER 1.0 → F1 rewritten.
  - `ruff check --select E9,F` clean.
- **Not done / open:** Postgres run of the suite (owner: run with TEST_DATABASE_URL); Word "Save as PDF" and viewer copy-paste rows (manual matrix); `max_pdf_pages` changes the config hash, so new result files carry a new stamp; PyMuPDF is AGPL-3.0 (hosted repo must be public, see `docs/deploy.md`).
- **Refs:** SPEC-017, D-026, F1

## 2026-11-28: Fitted thresholds adopted; CI; evaluation reproduced at a commit
- **What:** D-017…D-024 accepted; config now uses the fitted thresholds (t1 0.60, t2 0.02, θ1 0.60, θ2 0.05); GitHub Actions runs ruff (errors) + pytest on SQLite and Postgres; test fixtures dispose connection pools; failure mode F9 (shared boilerplate passes ownership) recorded.
- **Why:** Owner: "choose the best approaches and implement".
- **Evidence:**
  - Local: 277 passed (SQLite + Postgres 16) with the new thresholds. CI run 46156455668 on GitHub: lint clean, 277 passed.
  - Full evaluation re-run at commit f620bea → `results/eval-full-ebc941e575b0/`: trials, summary, stats, imperceptibility, capacity, negatives and scenarios are row-for-row identical to the earlier run (reproducibility, NFR5). Efficiency without tracemalloc: embed 3–24 ms, trace 25–281 ms (200–5,000 words, 50 recipients).
  - Manual check: a second memo on the same template matched the seed memo's ownership (F2 0.47, F1 0.86) → F9.
- **Refs:** D-017…D-024, SPEC-014, commit f620bea, tag c4

## 2026-11-28: C0–C4 built — library, CLI, Streamlit demo, evaluation harness
- **What:** Built SPEC-001…016: M1 canonicaliser, M2 F1/F2/F3 + ownership cascade, M3 SQLAlchemy registry with one signed hash chain and append-only triggers (SQLite + Postgres), M4 embed + keyed 7-byte payload, M5 .txt/.docx/.pdf packager, M6 extractor, M7 decode/align/diff, service layer with one permission table and DB rate limits, Typer CLI, survival matrix tooling, Streamlit app (user/admin/auditor pages), Alembic migration, M8 harness (corpus, 4 attacks, tuning, B1/B2, bootstrap CI, Wilcoxon, 2 scenarios), deploy/demo/failure-mode docs.
- **Why:** Owner: "build the entire app".
- **Evidence:**
  - `pytest -m "not oracle"` with TEST_DATABASE_URL (local Postgres 16): **277 passed**, 3 deselected (oracle).
  - CLI smoke: register → distribute 12 .docx → trace (identified by tag) → verify-chain PASS.
  - `leaktrace survival auto`: python-docx and LibreOffice .docx resave keep all five spaces (SER 0); LibreOffice docx→pdf→text loses all (SER 1.0) → failure mode F1.
  - LibreOffice-resaved download uploaded back: all checks pass, 0 changes; Bob uploading it → "Copy issued to another user"; trace names Chipo.
  - Alembic upgrade on local Postgres: 9 tables + alembic_version; Streamlit served `/_stcore/health` = ok against Postgres.
  - Full evaluation `results/eval-full-ebdf06a9465b/` (120 docs, 36 tuning / 84 test, 10 and 50 recipients, 5 seeds, ~18 min): fitted t1 0.60, t2 0.02, θ1 0.60, θ2 0.05. Held-out: 100% top-1 unattacked; ≥ 99.7% at 20% insertion/deletion; 100% for excerpts ≥ 25%, 75% at 10%; 0 false accusations everywhere except 50% deletion (1.2% / 2.4%, above the 1% target → F4). Ownership: 100% TP / 0 FP unattacked, 0 FP on unregistered documents. Imperceptibility: char diff 0 and canonical edit distance 0 for all 120; SSIM min 0.67 vs target 0.99 (F8). Trace ≤ 0.35 s for 5,000 words × 50 recipients. Scenario 1: 38/60 identified, 0 false accusations; scenario 2: 18/40 under 20–50% edits, 0 false accusations, both controls correct, chain verified.
  - Quick run executed twice: all deterministic CSVs byte-identical (timing files excluded by design).
- **Fixes found during the build:** failed logins weren't counted (rolled back with the error); a valid tag for an unissued copy fell back to alignment and accused someone (D-018); small tuning sets overfit thresholds (D-019); synthetic corpus made "cost" a degenerate F1 keyword (phrasing varied); provisional θ2 lowered to 0.25 from measured containment.
- **Not done / open:** oracle parity (needs Innamark CLI, D-015); manual channel rows (Sarah); hosted deploy (owner accounts); results are stamped `commit=nogit` until the repo is initialised; full-run efficiency.csv was timed with tracemalloc on (fixed in the runner afterwards; re-run to refresh); Docker image build in progress at the time of writing.
- **Refs:** SPEC-001…016, D-018…D-023

## 2026-11-28: Kickoff complete — specs and project files
- **What:** Design approved; D-009…D-013, D-015 accepted; D-017 proposed. Wrote SPEC-001…SPEC-016 and the C0–C4 sprint plan. Rewrote AGENTS.md and README for this project; compose now runs Streamlit `app` + Postgres (project `leaktrace`, ports 7120/7125); removed the prod compose and web Dockerfile (no React frontend, D-014); updated `.env.example`, ignores.
- **Why:** /kickoff steps 4–5. Waiting for the owner's holdout test plan, then "build C0".
- **Evidence:** — (planning only, no code)
- **Refs:** SPEC-001…016, D-009…D-017

## 2026-11-28: Hosted database chosen — Neon
- **What:** Neon free-tier Postgres for the hosted demo; D-008 accepted.
- **Why:** No-cost demo whose data survives Streamlit restarts; compared against SQLite re-seed, Supabase and Firebase.
- **Evidence:** — (planning only)
- **Refs:** D-008, D-016

## 2026-11-28: Design revised for Streamlit hosting
- **What:** Replaced FastAPI + React + Redis with a Streamlit app over a framework-free service layer; hosted on Streamlit Community Cloud with managed Postgres. Proposed Innamark as base method [5].
- **Why:** Owner direction (host via Streamlit).
- **Evidence:** — (planning only)
- **Refs:** D-014, D-015

## 2026-11-28: Kickoff — system design drafted
- **What:** Brief approved. Wrote `architecture.md` from the use-case PDF, BRD and Chapter 3; accepted D-004…D-007; proposed D-008…D-013; deleted `admin-console.md` (D-012); moved source documents to `docs/source/`.
- **Why:** /kickoff step 3; design awaits owner approval.
- **Evidence:** — (planning only)
- **Refs:** D-004…D-013

## 2026-11-28: Kickoff — brief drafted from the use-case PDF
- **What:** Filled `product.md` from the Leak-Tracing use-case spec; drafted cycle plan in `sprint-plan.md`; proposed D-004…D-007.
- **Why:** /kickoff steps 1–2; brief awaits owner approval.
- **Evidence:** — (planning only, no code)
- **Refs:** D-004, D-005, D-006, D-007

## 2026-11-28: Project created from build_template
- **What:** Copied build_template to `sarah/`, removed its git history, added the use-case PDF.
- **Why:** Start spec-driven.
- **Evidence:** —
- **Refs:** D-001, D-002, D-003
