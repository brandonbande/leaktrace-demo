"""Engine creation. SQLite for CLI/harness, Postgres for the hosted demo (D-008)."""

from __future__ import annotations

from dataclasses import dataclass

import sqlalchemy as sa

from .schema import create_schema


@dataclass
class Registry:
    engine: sa.Engine

    @property
    def dialect(self) -> str:
        return self.engine.dialect.name

    def begin(self):
        return self.engine.begin()

    def connect(self):
        return self.engine.connect()


def _normalise_url(url: str) -> str:
    # Neon and most hosts hand out postgres:// or postgresql:// URLs; use the psycopg 3 driver.
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def connect(url: str, *, create: bool = False, pool_size: int = 2, max_overflow: int = 3) -> Registry:
    url = _normalise_url(url)
    if url.startswith("sqlite"):
        engine = sa.create_engine(url, connect_args={"check_same_thread": False, "timeout": 30})

        @sa.event.listens_for(engine, "connect")
        def _pragmas(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()
    else:
        engine = sa.create_engine(
            url, pool_size=pool_size, max_overflow=max_overflow, pool_pre_ping=True, pool_recycle=300
        )
    reg = Registry(engine)
    if create:
        with reg.begin() as conn:
            create_schema(conn)
    return reg


def schema_ready(reg: Registry) -> bool:
    return sa.inspect(reg.engine).has_table("change_log")
