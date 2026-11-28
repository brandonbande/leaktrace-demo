"""Alembic environment. Run from the laptop against Neon before each deploy:
    DATABASE_URL='postgresql://…' alembic upgrade head
"""

from __future__ import annotations

import os

from alembic import context

from leaktrace.registry.db import connect
from leaktrace.registry.schema import metadata

target_metadata = metadata


def run_migrations_online() -> None:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("Set DATABASE_URL to run migrations.")
    reg = connect(url)
    with reg.engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline mode isn't supported; set DATABASE_URL and run online.")
run_migrations_online()
