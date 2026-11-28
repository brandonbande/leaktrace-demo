# Infra

- `docker/app.Dockerfile` — local Streamlit image used by `docker-compose.yml`. The hosted demo runs on Streamlit Community Cloud (D-014) with Neon Postgres (D-016), not on this image.
- Test DB: after the first `docker compose up db`, run `docker compose exec db psql -U leaktrace -c "CREATE DATABASE leaktrace_test"` once.
- Neon free tier caps connections: keep `DB_POOL_SIZE + DB_MAX_OVERFLOW` ≤ 5.
- Check usage with `docker stats --no-stream`. If a service sits above 80% of its limit, record a decision before raising it.
