"""Leak-Tracing Demo — Streamlit entry point (M9, D-014). Pages call only leaktrace.services."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import streamlit as st

from app.views import (
    admin,
    audit_compare,
    audit_log,
    audit_trace,
    audit_verify,
    common,
    sign_in,
    user_documents,
    user_history,
)
from leaktrace.errors import ConfigError
from leaktrace.registry.db import schema_ready
from leaktrace.registry.schema import create_schema
from leaktrace.services import auth, build_context
from leaktrace.services.admin import ensure_seeded

st.set_page_config(page_title="Leak-Tracing Demo", page_icon="🔎", layout="wide")
common.inject_css()


def _secrets() -> dict:
    src = dict(os.environ)
    try:
        src.update({k: str(v) for k, v in st.secrets.items() if not isinstance(v, dict)})
    except Exception:  # no secrets.toml locally: environment only
        pass
    return src


@st.cache_resource(show_spinner="Connecting to the database…")
def get_context():
    ctx = build_context(_secrets())
    if not schema_ready(ctx.registry):
        with ctx.registry.begin() as conn:
            create_schema(conn)
    ensure_seeded(ctx)
    return ctx


try:
    ctx = get_context()
except ConfigError as e:
    common.setup_error(e.message)
    st.stop()
except Exception as e:  # DB unreachable, bad URL…
    common.setup_error(f"The database can't be reached right now ({type(e).__name__}). Check DATABASE_URL.")
    st.stop()

session = st.session_state.get("auth") or {}
actor = auth.resolve_actor(ctx, session.get("user_id"), session.get("token_version"))
if session and actor is None:
    st.session_state.pop("auth", None)

if actor is None:
    sign_in.render(ctx)
    st.stop()

common.sidebar(ctx, actor)

PAGES = {
    "user": [st.Page(lambda: user_documents.render(ctx, actor), title="Documents", icon="📄", url_path="documents"),
             st.Page(lambda: user_history.render(ctx, actor), title="My history", icon="🕘", url_path="history")],
    "admin": [st.Page(lambda: admin.render(ctx, actor), title="Admin", icon="🛠️", url_path="admin")],
    "auditor": [st.Page(lambda: audit_log.render(ctx, actor), title="Change log", icon="📜", url_path="log"),
                st.Page(lambda: audit_compare.render(ctx, actor), title="Compare versions", icon="🔀",
                        url_path="compare"),
                st.Page(lambda: audit_trace.render(ctx, actor), title="Trace a leak", icon="🔎", url_path="trace"),
                st.Page(lambda: audit_verify.render(ctx, actor), title="Verify chain", icon="⛓️",
                        url_path="verify")],
}
st.navigation(PAGES[actor.role]).run()
