"""M3 operations shared by the CLI and the service layer. Each writes its change-log entry in the same
transaction as the data it changes (Flow 3 step 11). Callers own the transaction (`with reg.begin()`).
"""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass

import sqlalchemy as sa

from ..canonical import canonicalise
from ..config import Settings
from ..errors import InsufficientCapacity
from ..packager.docx_io import read_docx
from ..timeutil import utcnow_iso
from ..zerowm import OwnershipFeatures, compute_features
from .chain import append_event
from .schema import documents, downloads, recipients, trace_cases, users, versions


def new_id() -> str:
    return str(uuid.uuid4())


def _random_unused(conn: sa.Connection, column: sa.Column, attempts: int = 200) -> int:
    for _ in range(attempts):
        candidate = secrets.randbelow(0x10000)
        if conn.execute(sa.select(column).where(column == candidate)).first() is None:
            return candidate
    raise RuntimeError("No free 16-bit identifier left")


# ---------- users ----------

def create_user(conn, ko: bytes, *, name: str, email: str, password_hash: str | None, role: str,
                actor_id: str | None = None, log: bool = True) -> str:
    uid = new_id()
    now = utcnow_iso()
    conn.execute(users.insert().values(id=uid, name=name, email=email.lower(), password_hash=password_hash,
                                       role=role, token_version=0, created_at=now))
    subject = {"user_id": uid, "role": role}
    if role == "user":
        index16 = _random_unused(conn, recipients.c.index16)
        conn.execute(recipients.insert().values(index16=index16, user_id=uid))
    if log:
        append_event(conn, ko, "account_created", actor_id=actor_id or uid, subject=subject, at=now)
    return uid


def recipient_index(conn, user_id: str) -> int | None:
    return conn.execute(sa.select(recipients.c.index16).where(recipients.c.user_id == user_id)).scalar()


def user_for_index(conn, index16: int):
    return conn.execute(
        sa.select(users.c.id, users.c.name, users.c.email)
        .join(recipients, recipients.c.user_id == users.c.id)
        .where(recipients.c.index16 == index16)
    ).first()


# ---------- documents and versions ----------

@dataclass(frozen=True)
class NewVersion:
    document_id: str
    version_id: str
    number: int
    doc_id16: int
    seq: int


def capacity_of(canonical_text: str, master_docx: bytes | None) -> int:
    spaces = canonical_text.count(" ")
    if master_docx is not None:
        spaces = min(spaces, read_docx(master_docx).count(" "))
    return spaces


def _insert_version(conn, ko: bytes, cfg: Settings, *, document_id: str, number: int, canonical_text: str,
                    master_docx: bytes | None, base_version_id: str | None, actor_id: str, note: str | None,
                    event: str | None, extra: dict | None = None) -> NewVersion:
    spaces = capacity_of(canonical_text, master_docx)
    if spaces < cfg.min_spaces:
        raise InsufficientCapacity(spaces, cfg.min_spaces)
    feats = compute_features(canonical_text, cfg, already_canonical=True)
    vid, now = new_id(), utcnow_iso()
    doc_id16 = _random_unused(conn, versions.c.doc_id16)
    subject = {"version_id": vid, "number": number, "doc_id16": doc_id16, "base_version_id": base_version_id,
               "content_sha256": feats.f3, "note": note, **(extra or {})}
    seq = (append_event(conn, ko, event, actor_id=actor_id, document_id=document_id, subject=subject, at=now)
           if event else None)
    conn.execute(versions.insert().values(
        id=vid, document_id=document_id, number=number, doc_id16=doc_id16, canonical_text=canonical_text,
        master_docx=master_docx, features=feats.to_json(), base_version_id=base_version_id,
        created_by=actor_id, note=note, ownership_seq=seq, created_at=now))
    conn.execute(documents.update().where(documents.c.id == document_id).values(current_version_id=vid))
    return NewVersion(document_id, vid, number, doc_id16, seq)


def register_document(conn, ko: bytes, cfg: Settings, *, title: str, text: str, master_docx: bytes | None,
                      actor_id: str, log: bool = True, published: bool = False) -> NewVersion:
    canonical = canonicalise(text)
    spaces = capacity_of(canonical, master_docx)
    if spaces < cfg.min_spaces:
        raise InsufficientCapacity(spaces, cfg.min_spaces)
    did = new_id()
    conn.execute(documents.insert().values(id=did, title=title.strip()[:200] or "Untitled", published=published,
                                           created_at=utcnow_iso()))
    return _insert_version(conn, ko, cfg, document_id=did, number=1, canonical_text=canonical,
                           master_docx=master_docx, base_version_id=None, actor_id=actor_id, note="Registered",
                           event="version_registered" if log else None, extra={"title": title})


def add_version(conn, ko: bytes, cfg: Settings, *, document_id: str, canonical_text: str,
                master_docx: bytes | None, base_version_id: str, actor_id: str, note: str,
                extra: dict | None = None) -> NewVersion:
    last = conn.execute(sa.select(sa.func.max(versions.c.number)).where(versions.c.document_id == document_id)).scalar()
    return _insert_version(conn, ko, cfg, document_id=document_id, number=(last or 0) + 1,
                           canonical_text=canonical_text, master_docx=master_docx, base_version_id=base_version_id,
                           actor_id=actor_id, note=note, event="version_saved", extra=extra)


def set_published(conn, ko: bytes, *, document_id: str, published: bool, actor_id: str) -> None:
    conn.execute(documents.update().where(documents.c.id == document_id).values(published=published))
    append_event(conn, ko, "document_published" if published else "document_unpublished", actor_id=actor_id,
                 document_id=document_id, subject={"published": published})


def get_version(conn, version_id: str):
    return conn.execute(sa.select(versions).where(versions.c.id == version_id)).mappings().first()


def version_by_doc_id16(conn, doc_id16: int):
    return conn.execute(sa.select(versions).where(versions.c.doc_id16 == doc_id16)).mappings().first()


def ownership_candidates(conn, document_id: str | None = None) -> list[tuple[str, OwnershipFeatures]]:
    q = sa.select(versions.c.id, versions.c.features)
    if document_id:
        q = q.where(versions.c.document_id == document_id)
    return [(r.id, OwnershipFeatures.from_json(r.features)) for r in conn.execute(q)]


# ---------- downloads and traces ----------

def record_download(conn, ko: bytes, *, version_id: str, document_id: str, user_id: str, fmt: str,
                    copy_sha256: str) -> str:
    did, now = new_id(), utcnow_iso()
    conn.execute(downloads.insert().values(id=did, version_id=version_id, user_id=user_id, format=fmt,
                                           copy_sha256=copy_sha256, at=now))
    number = conn.execute(sa.select(versions.c.number).where(versions.c.id == version_id)).scalar()
    append_event(conn, ko, "download", actor_id=user_id, document_id=document_id,
                 subject={"download_id": did, "version_id": version_id, "version": number, "format": fmt,
                          "copy_sha256": copy_sha256}, at=now)
    return did


def downloaders(conn, version_ids: list[str]) -> list[tuple[str, str, int]]:
    """(version_id, user_id, index16) for every distinct copy issued for these versions."""
    q = (sa.select(downloads.c.version_id, downloads.c.user_id, recipients.c.index16)
         .join(recipients, recipients.c.user_id == downloads.c.user_id)
         .where(downloads.c.version_id.in_(version_ids)).distinct())
    return [(r.version_id, r.user_id, r.index16) for r in conn.execute(q)]


def record_trace(conn, ko: bytes, *, auditor_id: str | None, input_sha256: str, report: dict) -> str:
    tid, now = new_id(), utcnow_iso()
    conn.execute(trace_cases.insert().values(
        id=tid, auditor_id=auditor_id, input_sha256=input_sha256, matched_version_id=report.get("version_id"),
        ownership_feature=report.get("ownership_feature"), ownership_score=report.get("ownership_score"),
        status=report["status"], recipient_index=report.get("recipient_index"), evidence=report.get("evidence", {}),
        at=now))
    append_event(conn, ko, "trace_case", actor_id=auditor_id, document_id=report.get("document_id"),
                 subject={"trace_id": tid, "status": report["status"], "input_sha256": input_sha256,
                          "version_id": report.get("version_id")}, at=now)
    return tid
