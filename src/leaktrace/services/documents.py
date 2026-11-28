"""UC-03 Publish, UC-04 Register, UC-05 Download (SPEC-010)."""

from __future__ import annotations

from dataclasses import dataclass

import sqlalchemy as sa

from ..errors import LeakTraceError
from ..fingerprint.payload import build_payload
from ..packager import package, read_text, sha256_hex
from ..packager.docx_io import strip_docx
from ..registry import store
from ..registry.schema import documents, versions
from .context import Context
from .permissions import Actor, ServiceError, guarded

MIME = {"txt": "text/plain; charset=utf-8",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf": "application/pdf"}


@dataclass(frozen=True)
class DocumentInfo:
    id: str
    title: str
    published: bool
    current_version_id: str | None
    current_number: int | None
    current_date: str | None
    versions: int


@dataclass(frozen=True)
class DownloadFile:
    filename: str
    data: bytes
    mime: str
    version_number: int


def _doc_query(published_only: bool):
    counted = versions.alias("counted")
    vcount = (sa.select(sa.func.count()).select_from(counted)
              .where(counted.c.document_id == documents.c.id).correlate(documents).scalar_subquery())
    q = (sa.select(documents, versions.c.number, versions.c.created_at.label("vdate"), vcount.label("nversions"))
         .join(versions, versions.c.id == documents.c.current_version_id, isouter=True)
         .order_by(documents.c.title))
    return q.where(documents.c.published.is_(True)) if published_only else q


def _info(r) -> DocumentInfo:
    return DocumentInfo(r.id, r.title, bool(r.published), r.current_version_id, r.number, r.vdate, r.nversions)


@guarded("documents.list")
def list_documents(ctx: Context, actor: Actor) -> list[DocumentInfo]:
    with ctx.registry.connect() as conn:
        return [_info(r) for r in conn.execute(_doc_query(published_only=actor.role == "user"))]


@guarded("documents.list")
def get_document(ctx: Context, actor: Actor, document_id: str) -> DocumentInfo:
    with ctx.registry.connect() as conn:
        r = conn.execute(_doc_query(actor.role == "user").where(documents.c.id == document_id)).first()
    if r is None:
        raise ServiceError("not_found", "That document isn't available.")
    return _info(r)


@guarded("admin.documents")
def admin_documents(ctx: Context, actor: Actor) -> list[DocumentInfo]:
    with ctx.registry.connect() as conn:
        return [_info(r) for r in conn.execute(_doc_query(published_only=False))]


@guarded("admin.register")
def register_document(ctx: Context, actor: Actor, title: str, data: bytes, filename: str) -> DocumentInfo:
    try:
        read = read_text(data, filename, ctx.cfg)
        master = strip_docx(read.docx_bytes, ctx.cfg.alphabet) if read.docx_bytes else None
        with ctx.registry.begin() as conn:
            nv = store.register_document(conn, ctx.keys.ko, ctx.cfg, title=title or filename, text=read.text,
                                         master_docx=master, actor_id=actor.id)
    except LeakTraceError as e:
        raise ServiceError(e.code, e.message) from None
    return admin_get(ctx, actor, nv.document_id)


@guarded("admin.documents")
def admin_get(ctx: Context, actor: Actor, document_id: str) -> DocumentInfo:
    with ctx.registry.connect() as conn:
        r = conn.execute(_doc_query(False).where(documents.c.id == document_id)).first()
    if r is None:
        raise ServiceError("not_found", "That document doesn't exist.")
    return _info(r)


@guarded("admin.publish")
def publish(ctx: Context, actor: Actor, document_id: str, published: bool = True) -> None:
    with ctx.registry.begin() as conn:
        if conn.execute(sa.select(documents.c.id).where(documents.c.id == document_id)).first() is None:
            raise ServiceError("not_found", "That document doesn't exist.")
        store.set_published(conn, ctx.keys.ko, document_id=document_id, published=published, actor_id=actor.id)


@guarded("documents.download")
def download(ctx: Context, actor: Actor, document_id: str, fmt: str) -> DownloadFile:
    if fmt not in MIME:
        raise ServiceError("invalid", "Choose .docx, .pdf or .txt.")
    info = get_document(ctx, actor, document_id)
    with ctx.registry.begin() as conn:
        v = store.get_version(conn, info.current_version_id)
        index16 = store.recipient_index(conn, actor.id)
        if index16 is None:
            raise ServiceError("forbidden", "Your account can't download copies.")
        payload = build_payload(ctx.cfg.payload_version, v["doc_id16"], index16, ctx.keys.kf)
        try:
            data = package(v["canonical_text"], payload, fmt, master_docx=v["master_docx"], cfg=ctx.cfg)
        except LeakTraceError as e:
            raise ServiceError(e.code, e.message) from None
        store.record_download(conn, ctx.keys.ko, version_id=v["id"], document_id=document_id, user_id=actor.id,
                              fmt=fmt, copy_sha256=sha256_hex(data))
    safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in info.title).strip().replace(" ", "_")
    return DownloadFile(f"{safe or 'document'}_v{v['number']}.{fmt}", data, MIME[fmt], v["number"])
