"""UC-09 change log, UC-10 compare, UC-11 trace, UC-12 verify chain (SPEC-013). Read-only except trace cases."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass

import sqlalchemy as sa

from ..attribution.diff import ChangeSummary, summarise
from ..errors import LeakTraceError
from ..packager import read_text
from ..registry import ChainResult
from ..registry import verify_chain as _verify
from ..registry.schema import change_log, documents, users, versions
from ..tracing import trace_and_record
from . import ratelimit
from .context import Context
from .permissions import Actor, ServiceError, guarded

EVENT_LABELS = {
    "account_created": "Account created",
    "version_registered": "Version registered",
    "document_published": "Published",
    "document_unpublished": "Unpublished",
    "download": "Download",
    "version_saved": "Version accepted",
    "upload_rejected": "Upload rejected",
    "upload_cancelled": "Upload cancelled",
    "upload_expired": "Upload expired",
    "trace_case": "Trace",
    "demo_seeded": "Demo seeded",
    "demo_reset": "Demo reset",
}


@dataclass(frozen=True)
class LogFilter:
    document_id: str | None = None
    user_id: str | None = None
    event_types: tuple[str, ...] = ()
    date_from: str | None = None   # YYYY-MM-DD, inclusive (UTC)
    date_to: str | None = None


@dataclass
class LogRow:
    seq: int
    at: str
    event: str
    event_type: str
    user: str | None
    document: str | None
    version: int | None
    base_version: int | None
    counts: str
    note: str | None
    checks: str
    content_hash: str | None
    record_hash: str
    details: str

    def as_csv(self) -> list:
        return [self.seq, self.at, self.event, self.user or "", self.document or "", self.version or "",
                self.base_version or "", self.counts, self.note or "", self.checks, self.content_hash or "",
                self.record_hash, self.details]


CSV_HEADER = ["seq", "time_utc", "event", "user", "document", "version", "base_version", "change_counts",
              "note", "check_results", "content_sha256", "record_hash", "details"]


def _query(f: LogFilter):
    q = (sa.select(change_log, users.c.name.label("user_name"), documents.c.title)
         .join(users, users.c.id == change_log.c.actor_id, isouter=True)
         .join(documents, documents.c.id == change_log.c.document_id, isouter=True))
    if f.document_id:
        q = q.where(change_log.c.document_id == f.document_id)
    if f.user_id:
        q = q.where(change_log.c.actor_id == f.user_id)
    if f.event_types:
        q = q.where(change_log.c.event_type.in_(f.event_types))
    if f.date_from:
        q = q.where(change_log.c.at >= f"{f.date_from}T00:00:00")
    if f.date_to:
        q = q.where(change_log.c.at <= f"{f.date_to}T23:59:59.999999Z")
    return q


def _version_numbers(conn, ids: set[str]) -> dict[str, int]:
    if not ids:
        return {}
    return {r.id: r.number for r in conn.execute(sa.select(versions.c.id, versions.c.number)
                                                .where(versions.c.id.in_(ids)))}


def _fmt_counts(c: dict | None) -> str:
    if not c:
        return ""
    c = c.get("vs_base", c)
    parts = [f"+{c.get('words_added', 0)} / -{c.get('words_deleted', 0)} words",
             f"paragraphs +{c.get('paragraphs_added', 0)} -{c.get('paragraphs_deleted', 0)} "
             f"~{c.get('paragraphs_changed', 0)}"]
    if c.get("figures"):
        parts.append("; ".join(c["figures"]))
    return ", ".join(parts)


def _rows(conn, result) -> list[LogRow]:
    raw = [dict(r) for r in result.mappings()]
    subjects = [json.loads(r["subject"]) for r in raw]
    vids = {s.get("version_id") for s in subjects} | {s.get("base_version_id") for s in subjects}
    numbers = _version_numbers(conn, {v for v in vids if v})
    out = []
    for r, s in zip(raw, subjects):
        et = r["event_type"]
        checks = s.get("checks")
        if et == "version_saved":
            check_text = "all checks passed" if s.get("all_checks_passed") else "passed with stale-version warning"
        elif checks:
            check_text = ", ".join(f"{k}: {'pass' if v.get('passed') else 'FAIL'}" for k, v in checks.items())
        else:
            check_text = ""
        details = {k: v for k, v in s.items() if k in ("reason", "flagged", "format", "status", "role", "published")}
        out.append(LogRow(
            seq=r["seq"], at=r["at"], event=EVENT_LABELS.get(et, et), event_type=et, user=r["user_name"],
            document=r["title"], version=s.get("number") or numbers.get(s.get("version_id")) or s.get("version"),
            base_version=numbers.get(s.get("base_version_id")), counts=_fmt_counts(s.get("counts")),
            note=s.get("note") if et == "version_saved" else None, checks=check_text,
            content_hash=s.get("content_sha256") or s.get("copy_sha256"), record_hash=r["record_hash"],
            details=", ".join(f"{k}={v}" for k, v in details.items())))
    return out


@guarded("audit.log")
def change_log_page(ctx: Context, actor: Actor, f: LogFilter, page: int = 0) -> tuple[list[LogRow], int]:
    size = ctx.cfg.page_size
    with ctx.registry.connect() as conn:
        total = conn.execute(sa.select(sa.func.count()).select_from(_query(f).subquery())).scalar()
        result = conn.execute(_query(f).order_by(change_log.c.seq.desc()).limit(size).offset(page * size))
        return _rows(conn, result), total


@guarded("audit.export")
def change_log_csv(ctx: Context, actor: Actor, f: LogFilter) -> bytes:
    with ctx.registry.begin() as conn:
        ratelimit.check_and_hit(conn, ctx.cfg, "export", actor.id)
    with ctx.registry.connect() as conn:
        rows = _rows(conn, conn.execute(_query(f).order_by(change_log.c.seq.desc())))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CSV_HEADER)
    for r in rows:
        w.writerow(r.as_csv())
    return buf.getvalue().encode("utf-8-sig")


@guarded("audit.log")
def people(ctx: Context, actor: Actor) -> list[tuple[str, str]]:
    with ctx.registry.connect() as conn:
        return [(r.id, f"{r.name} ({r.role})") for r in conn.execute(
            sa.select(users.c.id, users.c.name, users.c.role).order_by(users.c.name))]


@guarded("audit.versions")
def all_documents(ctx: Context, actor: Actor) -> list[tuple[str, str]]:
    with ctx.registry.connect() as conn:
        return [(r.id, r.title) for r in conn.execute(sa.select(documents.c.id, documents.c.title)
                                                      .order_by(documents.c.title))]


@dataclass(frozen=True)
class VersionInfo:
    id: str
    number: int
    author: str
    created_at: str
    note: str | None


@guarded("audit.versions")
def document_versions(ctx: Context, actor: Actor, document_id: str) -> list[VersionInfo]:
    with ctx.registry.connect() as conn:
        return [VersionInfo(r.id, r.number, r.name, r.created_at, r.note) for r in conn.execute(
            sa.select(versions.c.id, versions.c.number, versions.c.created_at, versions.c.note, users.c.name)
            .join(users, users.c.id == versions.c.created_by)
            .where(versions.c.document_id == document_id).order_by(versions.c.number))]


@dataclass
class Comparison:
    a: VersionInfo
    b: VersionInfo
    summary: ChangeSummary


@guarded("audit.compare")
def compare(ctx: Context, actor: Actor, version_a: str, version_b: str) -> Comparison:
    with ctx.registry.connect() as conn:
        rows = {r.id: r for r in conn.execute(
            sa.select(versions.c.id, versions.c.number, versions.c.created_at, versions.c.note,
                      versions.c.canonical_text, users.c.name)
            .join(users, users.c.id == versions.c.created_by).where(versions.c.id.in_([version_a, version_b])))}
    if version_a not in rows or version_b not in rows:
        raise ServiceError("not_found", "Pick two existing versions.")
    a, b = rows[version_a], rows[version_b]
    if a.number > b.number:
        a, b = b, a
    info = lambda r: VersionInfo(r.id, r.number, r.name, r.created_at, r.note)
    return Comparison(info(a), info(b), summarise(a.canonical_text, b.canonical_text))


@dataclass(frozen=True)
class TraceView:
    status: str
    message: str
    document: str | None
    version_number: int | None
    ownership_feature: str | None
    ownership_score: float | None
    recipient_name: str | None
    recipient_email: str | None
    method: str | None
    trace_id: str


@guarded("audit.trace")
def trace(ctx: Context, actor: Actor, *, text: str | None = None, data: bytes | None = None,
          filename: str | None = None) -> TraceView:
    if data is not None:
        try:
            text = read_text(data, filename or "leak.txt", ctx.cfg).text
        except LeakTraceError as e:
            raise ServiceError(e.code, e.message) from None
    if not text or not text.strip():
        raise ServiceError("invalid", "Paste the leaked text or upload a file.")
    if len(text.split()) > ctx.cfg.max_words:
        raise ServiceError("invalid", f"The text is longer than {ctx.cfg.max_words:,} words.")
    with ctx.registry.begin() as conn:
        ratelimit.check_and_hit(conn, ctx.cfg, "trace", actor.id)
    with ctx.registry.begin() as conn:
        report, tid = trace_and_record(conn, text, ctx.keys.kf, ctx.keys.ko, actor.id, ctx.cfg)
        title = (conn.execute(sa.select(documents.c.title).where(documents.c.id == report.document_id)).scalar()
                 if report.document_id else None)
        email = (conn.execute(sa.select(users.c.email).where(users.c.id == report.recipient_user_id)).scalar()
                 if report.recipient_user_id else None)
    identified = report.status == "identified"
    return TraceView(report.status, report.message, title, report.version_number, report.ownership_feature,
                     report.ownership_score, report.recipient_name if identified else None,
                     email if identified else None, report.method if identified else None, tid)


@guarded("audit.verify")
def verify_chain(ctx: Context, actor: Actor) -> ChainResult:
    with ctx.registry.connect() as conn:
        return _verify(conn, ctx.keys.ko)
