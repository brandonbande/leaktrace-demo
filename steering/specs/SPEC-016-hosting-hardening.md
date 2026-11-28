# SPEC-016: Hosting on Streamlit Community Cloud + Neon, and end-to-end demo

**Status:** building · **Milestone:** C4 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** PDF main scenario + control cases · D-014, D-016 · BRD NFR4

## Problem / user story
As the owner, I want the demo live at no cost and passing the full scenario so that examiners can try it.

## Scope
- In: `requirements.txt` pinned; `app/Home.py` entry point; `.streamlit/config.toml` (maxUploadSize 2, theme); secrets validation at startup (DATABASE_URL, LEAKTRACE_KO, LEAKTRACE_KF, seed passwords), refusing placeholders; Alembic migration against Neon run from the laptop; sidebar status (DB reachable, keys loaded); `docs/deploy.md` (step by step: GitHub repo, Neon project, Streamlit app, secrets); `docs/demo-script.md` (main scenario + 5 control cases as a checklist).
- Out: custom domain, paid tiers.

## Acceptance criteria
- [ ] AC1: The app starts on Streamlit Community Cloud with Neon, at $0.
- [ ] AC2: With a key missing or set to a placeholder, the app shows a setup error page and doesn't run any service.
- [ ] AC3: The main scenario (Chipo, steps 1–10) passes on the hosted app.
- [ ] AC4: All five control cases pass on the hosted app (Bob uploads Chipo's file; stale version; unrelated document; no fingerprint; leaked v2 traced).
- [ ] AC5: Data survives an app reboot (data is still there after a Streamlit "Reboot app").
- [ ] AC6: The repo contains no secrets (`.streamlit/secrets.toml` gitignored; a secret scan of the history is clean).
- [ ] AC7: Each page action on the hosted app responds in < 2 s when warm.

## Affected modules
app, config, docs, migrations.
