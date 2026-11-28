"""DB-counted rate limits (no Redis, D-014). Works across app restarts and replicas."""

from __future__ import annotations

import math

import sqlalchemy as sa

from ..registry.schema import rate_events
from ..timeutil import from_iso, iso_minutes_ago, utcnow, utcnow_iso
from .permissions import TooManyAttempts


def check(conn, cfg, name: str, key: str) -> None:
    limit, window = cfg.rate_limits[name]
    since = iso_minutes_ago(window)
    rows = conn.execute(
        sa.select(rate_events.c.at).where(rate_events.c.key == f"{name}:{key}", rate_events.c.at > since)
        .order_by(rate_events.c.at)
    ).scalars().all()
    if len(rows) >= limit:
        oldest = from_iso(rows[0])
        wait = window - (utcnow() - oldest).total_seconds() / 60
        raise TooManyAttempts(max(1, math.ceil(wait)))


def hit(conn, name: str, key: str) -> None:
    conn.execute(rate_events.insert().values(key=f"{name}:{key}", at=utcnow_iso()))


def check_and_hit(conn, cfg, name: str, key: str) -> None:
    check(conn, cfg, name, key)
    hit(conn, name, key)


def prune(conn) -> None:
    conn.execute(rate_events.delete().where(rate_events.c.at < iso_minutes_ago(24 * 60)))
