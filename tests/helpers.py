"""Shared builders for service-level tests: a seeded SQLite context and the demo actors."""

from __future__ import annotations

import io

from docx import Document

from leaktrace.config import settings
from leaktrace.packager import read_text
from leaktrace.registry import connect
from leaktrace.services import Context, auth
from leaktrace.services import documents as docs
from leaktrace.services.admin import ensure_seeded

ADMIN_PW = "admin-demo-password-2026"
AUDITOR_PW = "auditor-demo-password-2026"


def make_context(keys, url) -> Context:
    ctx = Context(connect(url, create=True), keys, settings(), {"admin": ADMIN_PW, "auditor": AUDITOR_PW},
                  {"admin": "admin@example.com", "auditor": "auditor@example.com"})
    ensure_seeded(ctx)
    return ctx


def admin(ctx):
    return auth.log_in(ctx, "admin@example.com", ADMIN_PW)


def auditor(ctx):
    return auth.log_in(ctx, "auditor@example.com", AUDITOR_PW)


def sign_up(ctx, name, password="correct-horse-battery-9"):
    return auth.sign_up(ctx, name, f"{name.lower()}@example.com", password, client_key=name)


def memo(ctx, actor):
    return docs.list_documents(ctx, actor)[0]


def edit_docx(data: bytes, fn) -> bytes:
    """Simulate editing in Word: apply fn to paragraph list (list[str] of run texts kept per paragraph)."""
    doc = Document(io.BytesIO(data))
    fn(doc)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def text_of(data: bytes, name: str) -> str:
    return read_text(data, name).text
