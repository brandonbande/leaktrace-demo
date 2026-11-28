# AGENTS.md — Leak-Tracing Demo System

> One guide for every agent. `CLAUDE.md` symlinks here. Keep it under ~250 lines; detail lives in `steering/`.
> The rules in `SYSTEM_PROMPT.md` apply in full, except where an accepted decision in `steering/decisions.md` adapts them (D-008, D-010, D-011, D-014, D-016). This file adds project specifics.

## What this is
A research artefact for Sarah Shamiso Duri's dissertation (University of Zimbabwe, DSRM). It combines a content-derived zero-watermark (who owns a document) with a keyed Unicode whitespace fingerprint (which recipient held a copy), anchored by a hash-chained registry. Two surfaces use one Python library: a CLI plus evaluation harness on SQLite for the research results, and a Streamlit web demo on Streamlit Community Cloud + Neon Postgres. In the demo, fictional users download fingerprinted copies, upload edited replacements that are checked and summarised, and an auditor sees a tamper-evident change log and traces leaks.

## Source of truth
1. Explicit user direction for the current task
2. `steering/product.md` and `steering/specs/`
3. `steering/decisions.md`
4. `docs/source/` (use-case PDF for the web demo, BRD + Chapter 3 for the algorithm)
5. Existing code and tests
Anything still ambiguous → propose a `D-xxx` in `steering/decisions.md` (status Proposed) and keep the change behind an interface.

## Scope lock
Once building starts, no feature suggestions, extras or redesigns unless the owner asks. Build exactly the spec's acceptance criteria. Report real gaps (bugs, security, contradictions) as one-line risks and carry on in scope. New ideas → owner asks → new approved `SPEC-xxx` → then build.

## Read before significant work
| Doing… | Read |
|---|---|
| Anything | this file, top of `steering/history.md` |
| A feature | its `steering/specs/SPEC-xxx.md`, `steering/architecture.md` |
| Algorithm work (M1–M8) | `docs/source/BRD.docx`, `docs/source/chapter3-methodology.docx` |
| A structural choice | `steering/decisions.md` |

**Off limits:** `steering/holdout/` (hidden test plan, blocked by deny rules in `.claude/settings.json`). Build to the spec's acceptance criteria; results arrive in `steering/test-results.md`.

## Repository layout
| Path | Holds | Runs on | Port (local) |
|---|---|---|---|
| `src/leaktrace/` | M1–M7 library, `services/` (use cases + permissions), `cli.py` | Python 3.12 | — |
| `src/leaktrace_eval/` | M8 harness | laptop | — |
| `app/` | Streamlit pages (`Home.py` entry) | Streamlit Community Cloud / compose `app` | 7125 |
| `config/` | `leaktrace.toml` (alphabet, thresholds, seeds), `seed.toml` | — | — |
| `migrations/` | Alembic | — | — |
| `tests/` | unit, property (Hypothesis), integration (SQLite + Postgres), `-m oracle` | — | — |
| `infra/` | Dockerfile for local compose | — | — |
| `docs/` | sources, deploy guide, demo script, failure modes | — | — |
| `results/`, `data/` | evaluation output, generated corpus (gitignored) | — | — |
Local Postgres: port 7120. Port block 7120–7129 is reserved for this project.

## Commands
```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install setuptools wheel && pip install -e ".[dev,eval,pdf]"
pytest                                        # unit + property + SQLite + headless Streamlit (~2 min)
docker compose up -d db                       # local Postgres on 127.0.0.1:7120 (first time: CREATE DATABASE leaktrace_test)
TEST_DATABASE_URL=postgresql+psycopg://leaktrace:<pw>@localhost:7120/leaktrace_test pytest -m "not oracle"
INNAMARK_CLI="java -jar innamark-cli.jar …{hex}…" pytest -m oracle   # parity with the reference (D-015)
leaktrace register|publish|distribute|trace|verify-chain|reset|evaluate   # CLI on registry.db (SQLite)
leaktrace survival make|check|auto|status     # channel survival matrix → results/survival.csv
leaktrace evaluate [--quick]                  # harness → results/eval-*/
streamlit run app/Home.py --server.address localhost --server.port 7125   # needs DATABASE_URL + keys in env
docker compose up --build                     # app on http://127.0.0.1:7125 + Postgres (runs alembic first)
DATABASE_URL=<neon url> alembic upgrade head  # before deploying (docs/deploy.md)
ruff check src app tests
```
Never report a pass you didn't see.

## Architecture invariants
- Domain modules (M1–M7) are pure: no Streamlit, no SQLAlchemy, no env reads. Keys are passed in as arguments.
- Streamlit pages call only `leaktrace.services`. Every service function checks the actor against the one permission table (deny by default) and the object rules (users see only their own uploads).
- One registry schema (SQLAlchemy Core): SQLite for CLI/harness, Postgres for the hosted demo (D-008). Tests run on both.
- `change_log` is the single hash chain (D-009): append-only, prev_hash + record_hash + HMAC(Ko). Every state change writes its log entry in the same transaction.
- Ownership features are computed only on canonical text (M1). Stored versions never contain alphabet spaces.
- Upload checks run in the Flow 2 order: same document → fingerprint found → issued to this user → capacity → current version (warn only).
- Inconclusive traces show exactly "Attributed leaker not found" with no candidates or scores.
- Ko and Kf come from env/Streamlit secrets only; never in the repo, DB, files, logs or results. Startup refuses missing or placeholder keys.
- All parameters (alphabet, mapping, θ1, θ2, t1, t2, shingle size, seeds) live in `config/leaktrace.toml`.
- Plain-language messages for users; document text is HTML-escaped before highlight markup.

## Coding mandates
- Split files past ~250 lines before adding more.
- Validate at every boundary (file type/size, text length, form fields). No raw dicts across the service boundary: use dataclasses.
- Paginate lists (50 rows); cap uploads at 2 MB and 50k words; rate limits per `architecture.md` §7.
- Change-log export is CSV (D-007). Research results are CSV stamped with config hash + commit.
- Tests use synthetic data only (`@example.com`, fictional names). Property tests for every embed/canonical invariant.
- Unicode: always test actual code points (`repr`, `unicodedata.name`), never visual output.

## After every change (mandatory)
1. Tests for the change pass (unit + affected integration); the compose image rebuilds if app code changed.
2. Top entry added to `steering/history.md`; `D-xxx` added if a real choice was made.
3. Docs updated if structure/behaviour changed (`architecture.md`, spec status).
4. Once the repo is initialised: commit with conventional commits, staging specific files:
   `git add <files> && git diff --cached --name-only && git commit -m "feat(<module>): …"`. Tag each finished cycle (`c0`, `c1`, …).

## Definition of done
- Spec ID known; acceptance criteria met; negative + permission paths tested.
- Failure paths (DB unreachable, missing keys, bad file) handled and shown in plain language.
- New service functions are in the permission table with a test; rate limits applied where the spec says.
- Nothing outside the spec was added.
- Steering docs updated. No later-cycle work pulled forward without a decision.

## Sensitive data — never public
| Never commit / publish | Handling |
|---|---|
| `.env*` (except `.env.example`), `.streamlit/secrets.toml` | Reference variable names only |
| Ko, Kf, Neon connection string, seed passwords | Env / Streamlit secrets |
| `*.db` registry files, `results/`, `data/`, uploads, dumps | Gitignored |
| `.claude/settings.local.json` | Stores full commands, may contain tokens |
- Stage specific files and check `git diff --cached --name-only` before every commit.
- A leaked key is rotated first (and the demo reset), then cleaned up.

## Communication
Explain affected modules before broad changes. Prefer evidence (tests, code, specs) over assumptions. Keep replies short.
