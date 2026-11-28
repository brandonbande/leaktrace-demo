# Leak-Tracing Demo System

Research artefact for an integrated zero-watermark + whitespace-fingerprint document leak-tracing algorithm (University of Zimbabwe dissertation, DSRM). Synthetic documents and fictional people only.

- **Research prototype:** Python library + CLI (`register`, `distribute`, `trace`, `evaluate`) on SQLite, with an evaluation harness for the 120-document corpus.
- **Web demo:** Streamlit app on Streamlit Community Cloud + Neon Postgres (free). Users download fingerprinted copies and upload edited replacements; an auditor sees a hash-chained change log, compares versions, traces leaks and verifies the chain.

## Where things are
| Path | What |
|---|---|
| `docs/source/` | Use-case spec (PDF), BRD, Chapter 3 methodology |
| `steering/product.md` | Brief |
| `steering/architecture.md` | System design |
| `steering/specs/` | SPEC-001 … SPEC-016 with acceptance criteria |
| `steering/sprint-plan.md` | Cycles C0–C4 |
| `steering/decisions.md`, `steering/history.md` | Why, and what changed |
| `AGENTS.md` (`CLAUDE.md`) | Guide for Claude Code |

## Quick start (local)
```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install setuptools wheel && pip install -e ".[dev,eval,pdf]"
pytest                                   # ~2 minutes
cp .env.example .env                     # then replace every change-me (keys: see docs/deploy.md)
docker compose up --build                # demo on http://127.0.0.1:7125
```
Research CLI (SQLite file `registry.db`, keys from `LEAKTRACE_KO` / `LEAKTRACE_KF`):
```bash
leaktrace register memo.docx --title "Memo"     # → document id
leaktrace distribute <id> --recipients 12 --format docx --out copies
leaktrace trace leaked.txt
leaktrace verify-chain
leaktrace survival auto && leaktrace survival status
leaktrace evaluate            # full harness, results/eval-full-*/ ; add --quick for a smoke run
```
Deploy for free: `docs/deploy.md`. Live demo walkthrough: `docs/demo-script.md`. Known weaknesses: `docs/failure-modes.md`.

## Status
All five cycles are built; see `steering/history.md` for evidence and `steering/specs/` for per-spec status.
Open items: Innamark reference parity (needs the reference CLI, D-015), manual channel measurements (Sarah),
and the hosted deployment (needs your GitHub/Neon/Streamlit accounts).

Built from `build_template`. Start Claude with full rules: `claude --append-system-prompt "$(cat SYSTEM_PROMPT.md)"`.
