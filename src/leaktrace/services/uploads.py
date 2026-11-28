"""UC-06 Upload replacement, UC-07 Check upload, UC-08 Change summary (SPEC-011, SPEC-012)."""

from __future__ import annotations

from dataclasses import dataclass, field

import sqlalchemy as sa

from ..attribution import Candidate, align_candidates, decode_stream
from ..attribution.diff import ChangeSummary, summarise
from ..canonical import canonicalise
from ..errors import LeakTraceError
from ..extract import extract
from ..fingerprint.payload import build_payload
from ..packager import read_text
from ..packager.docx_io import strip_docx
from ..registry import store
from ..registry.chain import append_event
from ..registry.schema import uploads, versions
from ..timeutil import from_iso, utcnow, utcnow_iso
from ..zerowm import verify_ownership
from . import ratelimit
from .context import Context
from .documents import get_document
from .permissions import Actor, ServiceError, guarded

MSG_NOT_SAME = "This does not match the document."
MSG_NO_FP = "No fingerprint found. Download the current version and edit that copy."
MSG_OTHER_USER = "Copy issued to another user."
MSG_CAPACITY = "Too short to fingerprint future copies: the edited document needs about 90 words or more."


@dataclass
class UploadCheck:
    upload_id: str
    status: str                       # pending | rejected
    message: str
    checks: dict
    stale_warning: str | None = None
    base_number: int | None = None
    current_number: int | None = None
    summary: ChangeSummary | None = None
    summary_vs_current: ChangeSummary | None = None
    flagged: bool = False


@dataclass
class UploadRow:
    id: str
    document_title: str
    status: str
    at: str
    base_number: int | None
    new_number: int | None
    note: str | None
    reason: str | None
    counts: dict | None = field(default=None)


def _reject(conn, ctx, actor, document_id, checks, reason, flagged, base_vid=None) -> UploadCheck:
    uid, now = store.new_id(), utcnow_iso()
    conn.execute(uploads.insert().values(id=uid, document_id=document_id, user_id=actor.id, status="rejected",
                                         reason=reason, flagged=flagged, check_results=checks,
                                         base_version_id=base_vid, at=now))
    append_event(conn, ctx.keys.ko, "upload_rejected", actor_id=actor.id, document_id=document_id,
                 subject={"upload_id": uid, "reason": reason, "flagged": flagged, "checks": checks}, at=now)
    return UploadCheck(uid, "rejected", reason, checks, flagged=flagged)


def _identify(conn, ctx, text: str, doc_versions) -> tuple[str, int] | None:
    """Fingerprint found? Returns (version_id, index16) from a verified tag or from t1/t2 alignment."""
    by_doc16 = {r.doc_id16: r for r in doc_versions}
    issued = {(vid, idx) for vid, _u, idx in store.downloaders(conn, [r.id for r in doc_versions])}
    stream = extract(text, ctx.cfg.alphabet)
    decoded = decode_stream(stream, ctx.keys.kf, ctx.cfg)
    if decoded and decoded.payload.doc_id16 in by_doc16:
        # A verified tag is decisive: if it names a copy nobody was issued, the user check will fail.
        return by_doc16[decoded.payload.doc_id16].id, decoded.payload.index16
    rows = {r.id: r for r in doc_versions}
    cands = [Candidate((vid, idx), build_payload(ctx.cfg.payload_version, rows[vid].doc_id16, idx, ctx.keys.kf))
             for vid, idx in issued]
    result = align_candidates(stream, cands, ctx.cfg)
    return result.identified


@guarded("uploads.check")
def check_upload(ctx: Context, actor: Actor, document_id: str, data: bytes, filename: str) -> UploadCheck:
    info = get_document(ctx, actor, document_id)  # published + visible to this user
    with ctx.registry.begin() as conn:
        ratelimit.check_and_hit(conn, ctx.cfg, "upload", actor.id)
    try:
        read = read_text(data, filename, ctx.cfg)
    except LeakTraceError as e:
        raise ServiceError(e.code, e.message) from None
    text = read.text
    checks: dict = {}
    with ctx.registry.begin() as conn:
        doc_versions = conn.execute(sa.select(versions.c.id, versions.c.doc_id16, versions.c.number)
                                    .where(versions.c.document_id == document_id)).all()
        # 1. Same document?
        match = verify_ownership(text, store.ownership_candidates(conn, document_id), ctx.cfg)
        checks["same_document"] = {"passed": bool(match), "feature": match.feature if match else None,
                                   "score": match.score if match else None}
        if not match:
            return _reject(conn, ctx, actor, document_id, checks, MSG_NOT_SAME, flagged=False)
        # 2. Fingerprint found? (before the user check: no index to compare otherwise)
        found = _identify(conn, ctx, text, doc_versions)
        checks["fingerprint_found"] = {"passed": found is not None}
        if found is None:
            return _reject(conn, ctx, actor, document_id, checks, MSG_NO_FP, flagged=True)
        base_vid, index16 = found
        # 3. Issued to this user?
        mine = store.recipient_index(conn, actor.id) == index16
        checks["issued_to_uploader"] = {"passed": mine}
        if not mine:
            return _reject(conn, ctx, actor, document_id, checks, MSG_OTHER_USER, flagged=True, base_vid=base_vid)
        # 4. Enough capacity?
        canonical = canonicalise(text)
        master = strip_docx(read.docx_bytes, ctx.cfg.alphabet) if read.docx_bytes else None
        spaces = store.capacity_of(canonical, master)
        checks["capacity"] = {"passed": spaces >= ctx.cfg.min_spaces, "spaces": spaces}
        if spaces < ctx.cfg.min_spaces:
            return _reject(conn, ctx, actor, document_id, checks, MSG_CAPACITY, flagged=False, base_vid=base_vid)
        # 5. From current version? (warn only)
        base = store.get_version(conn, base_vid)
        current = store.get_version(conn, info.current_version_id)
        stale = base["id"] != current["id"]
        checks["current_version"] = {"passed": not stale, "base": base["number"], "current": current["number"]}
        summary = summarise(base["canonical_text"], canonical)
        vs_current = summarise(current["canonical_text"], canonical) if stale else None
        uid = store.new_id()
        counts = {"vs_base": summary.counts(), **({"vs_current": vs_current.counts()} if vs_current else {})}
        conn.execute(uploads.insert().values(
            id=uid, document_id=document_id, user_id=actor.id, status="pending", check_results=checks,
            base_version_id=base["id"], current_version_id=current["id"], counts=counts,
            canonical_text=canonical, upload_docx=master, at=utcnow_iso()))
    warning = f"You edited v{base['number']}; current is v{current['number']}." if stale else None
    return UploadCheck(uid, "pending", "All checks passed." if not stale else warning, checks,
                       stale_warning=warning, base_number=base["number"], current_number=current["number"],
                       summary=summary, summary_vs_current=vs_current)


def _own_pending(conn, actor: Actor, upload_id: str):
    row = conn.execute(sa.select(uploads).where(uploads.c.id == upload_id)).mappings().first()
    if row is None or row["user_id"] != actor.id:
        raise ServiceError("not_found", "That upload isn't available.")
    if row["status"] != "pending":
        raise ServiceError("not_pending", "This upload was already finished.")
    return row


def _expired(ctx: Context, row) -> bool:
    return (utcnow() - from_iso(row["at"])).total_seconds() > ctx.cfg.pending_upload_minutes * 60


@guarded("uploads.confirm")
def confirm_upload(ctx: Context, actor: Actor, upload_id: str, note: str) -> int:
    note = (note or "").strip()
    if not note:
        raise ServiceError("note_required", "Add a short note describing your change.")
    if len(note) > 500:
        raise ServiceError("invalid", "Keep the note under 500 characters.")
    with ctx.registry.begin() as conn:
        row = _own_pending(conn, actor, upload_id)
        if _expired(ctx, row):
            conn.execute(uploads.update().where(uploads.c.id == upload_id)
                         .values(status="expired", canonical_text=None, upload_docx=None))
            append_event(conn, ctx.keys.ko, "upload_expired", actor_id=actor.id, document_id=row["document_id"],
                         subject={"upload_id": upload_id})
            expired = True
        else:
            expired = False
            checks = row["check_results"]
            nv = store.add_version(
                conn, ctx.keys.ko, ctx.cfg, document_id=row["document_id"], canonical_text=row["canonical_text"],
                master_docx=row["upload_docx"], base_version_id=row["base_version_id"], actor_id=actor.id, note=note,
                extra={"upload_id": upload_id, "checks": checks, "counts": row["counts"],
                       "all_checks_passed": all(c.get("passed") for c in checks.values()),
                       "stale": not checks["current_version"]["passed"]})
            conn.execute(uploads.update().where(uploads.c.id == upload_id).values(
                status="accepted", new_version_id=nv.version_id, note=note, canonical_text=None, upload_docx=None))
    if expired:
        raise ServiceError("expired", "This upload expired, please upload again.")
    return nv.number


@guarded("uploads.cancel")
def cancel_upload(ctx: Context, actor: Actor, upload_id: str) -> None:
    with ctx.registry.begin() as conn:
        row = _own_pending(conn, actor, upload_id)
        conn.execute(uploads.update().where(uploads.c.id == upload_id)
                     .values(status="cancelled", canonical_text=None, upload_docx=None))
        append_event(conn, ctx.keys.ko, "upload_cancelled", actor_id=actor.id, document_id=row["document_id"],
                     subject={"upload_id": upload_id})


@guarded("uploads.mine")
def my_uploads(ctx: Context, actor: Actor) -> list[UploadRow]:
    from ..registry.schema import documents

    base = versions.alias("base")
    new = versions.alias("new")
    q = (sa.select(uploads, documents.c.title, base.c.number.label("bn"), new.c.number.label("nn"))
         .join(documents, documents.c.id == uploads.c.document_id)
         .join(base, base.c.id == uploads.c.base_version_id, isouter=True)
         .join(new, new.c.id == uploads.c.new_version_id, isouter=True)
         .where(uploads.c.user_id == actor.id).order_by(uploads.c.at.desc()).limit(200))
    with ctx.registry.connect() as conn:
        return [UploadRow(r.id, r.title, r.status, r.at, r.bn, r.nn, r.note, r.reason, r.counts)
                for r in conn.execute(q)]

