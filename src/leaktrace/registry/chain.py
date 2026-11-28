"""The single hash chain (D-009, FR7). Every state change appends one entry in the caller's transaction.

record_hash = SHA-256(canonical JSON of {seq, at, event_type, actor_id, document_id, subject, prev_hash})
signature   = HMAC-SHA256(Ko, record_hash)
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass

import sqlalchemy as sa

from ..timeutil import utcnow_iso
from .schema import change_log

GENESIS = "0" * 64
_PG_CHAIN_LOCK = 774201  # advisory lock id serialising appends on Postgres


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _record_hash(row: dict) -> str:
    body = {k: row[k] for k in ("seq", "at", "event_type", "actor_id", "document_id", "subject", "prev_hash")}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def _sign(ko: bytes, record_hash: str) -> str:
    return hmac.new(ko, record_hash.encode("ascii"), hashlib.sha256).hexdigest()


def append_event(
    conn: sa.Connection,
    ko: bytes,
    event_type: str,
    *,
    actor_id: str | None,
    subject: dict,
    document_id: str | None = None,
    at: str | None = None,
) -> int:
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql(f"SELECT pg_advisory_xact_lock({_PG_CHAIN_LOCK})")
    last = conn.execute(
        sa.select(change_log.c.seq, change_log.c.record_hash).order_by(change_log.c.seq.desc()).limit(1)
    ).first()
    row = {
        "seq": (last.seq + 1) if last else 1,
        "at": at or utcnow_iso(),
        "event_type": event_type,
        "actor_id": actor_id,
        "document_id": document_id,
        "subject": canonical_json(subject),
        "prev_hash": last.record_hash if last else GENESIS,
    }
    row["record_hash"] = _record_hash(row)
    row["signature"] = _sign(ko, row["record_hash"])
    conn.execute(change_log.insert().values(**row))
    return row["seq"]


@dataclass(frozen=True)
class ChainResult:
    ok: bool
    checked: int
    broken_seq: int | None = None
    reason: str | None = None


def verify_chain(conn: sa.Connection, ko: bytes) -> ChainResult:
    prev = GENESIS
    expected_seq = 1
    checked = 0
    for r in conn.execute(sa.select(change_log).order_by(change_log.c.seq)).mappings():
        row = dict(r)
        if row["seq"] != expected_seq:
            return ChainResult(False, checked, expected_seq, f"entry {expected_seq} is missing")
        if row["prev_hash"] != prev:
            return ChainResult(False, checked, row["seq"], "link to the previous entry is broken")
        if _record_hash(row) != row["record_hash"]:
            return ChainResult(False, checked, row["seq"], "entry content was changed after it was written")
        if not hmac.compare_digest(_sign(ko, row["record_hash"]), row["signature"]):
            return ChainResult(False, checked, row["seq"], "signature does not verify")
        prev = row["record_hash"]
        expected_seq += 1
        checked += 1
    return ChainResult(True, checked)
