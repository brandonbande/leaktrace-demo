# Deploying the demo for free (Streamlit Community Cloud + Neon)

Everything here is on free tiers. It takes about 20 minutes. You need a GitHub account.

## 1. Put the code on GitHub
PDF copies use PyMuPDF, which is licensed AGPL-3.0: a public web app built on it must offer its source to users.
Keep the repository **public** (or link to a public copy of the source from the app), unless you hold an Artifex
commercial licence. `packages.txt` makes Streamlit Cloud install the DejaVu font that PDF copies need.

```bash
cd sarah
git init && git add <files> && git commit -m "Initial import"   # stage specific files; never .env
gh repo create leaktrace-demo --private --source . --push          # or create it on github.com
```
Check first that `.env`, `.streamlit/secrets.toml`, `*.db` and `results/` are **not** staged (`git status`).

## 2. Create the database (Neon)
1. Sign up at neon.tech → **New project** (any name, nearest region).
2. Copy the **connection string** (it looks like `postgresql://USER:PASSWORD@ep-….neon.tech/neondb?sslmode=require`).
3. Create the tables from your laptop:
   ```bash
   . .venv/bin/activate
   DATABASE_URL='paste-the-neon-string' alembic upgrade head
   ```
   (The app also creates missing tables on first start, so this step is a safety net.)

## 3. Create the app (Streamlit Community Cloud)
1. Go to share.streamlit.io → **Create app** → pick the GitHub repo.
2. Main file path: `app/Home.py`. Advanced settings → Python **3.12**.
3. **Secrets**: paste the contents of `.streamlit/secrets.toml.example` and fill in:
   - `DATABASE_URL`: the Neon string.
   - `LEAKTRACE_KO` and `LEAKTRACE_KF`: two *different* keys, each made with
     `python -c "import secrets,base64;print(base64.b64encode(secrets.token_bytes(32)).decode())"`.
   - `SEED_ADMIN_PASSWORD`, `SEED_AUDITOR_PASSWORD`: long passwords (10+ characters). Keep them somewhere safe.
4. Deploy. On first start the app seeds the admin and auditor accounts and the published *Council Budget Memo*.

If a secret is missing, the app shows a setup page naming it instead of starting.

## 4. Check it
- Log in as the auditor → **Verify chain** → it should pass.
- Run `docs/demo-script.md`, including the PDF run (download a .pdf copy and trace it).
- Settings → **Reboot app**, then log in again: your data must still be there (it lives in Neon).

## Keys: rules that matter
- Never commit keys or put them in files that are shared. If one leaks, generate new keys, update the Secrets,
  and **reset the demo** (old copies and the old chain can no longer be verified with new keys).
- Changing `LEAKTRACE_KO` makes every existing log entry fail verification; changing `LEAKTRACE_KF` makes every
  copy already downloaded untraceable. Change them only together with a reset.

## Notes
- The free app sleeps after a period without visitors; the first visit after that takes ~30 s.
- Neon's free tier pauses compute when idle; the first query after a pause takes a moment.
