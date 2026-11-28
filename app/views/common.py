from __future__ import annotations

import contextlib

import sqlalchemy as sa
import streamlit as st

from leaktrace.services import ServiceError

CSS = """
<style>
ins.lt-add { background: #d8f5d0; color: #14532d; text-decoration: none; padding: 0 2px; border-radius: 3px; }
del.lt-del { background: #fde2e1; color: #991b1b; text-decoration: line-through; padding: 0 2px; border-radius: 3px; }
@media (prefers-color-scheme: dark) {
  ins.lt-add { background: #14532d; color: #dcfce7; }
  del.lt-del { background: #7f1d1d; color: #fee2e2; }
}
.lt-doc { border: 1px solid rgba(128,128,128,.35); border-radius: 8px; padding: 1rem 1.2rem; line-height: 1.6;
          max-height: 32rem; overflow-y: auto; }
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def setup_error(message: str) -> None:
    st.title("Leak-Tracing Demo")
    st.error(f"**The demo isn't set up yet.** {message}")
    st.markdown(
        "Set these in Streamlit Cloud → App settings → Secrets (or in `.env` locally): "
        "`DATABASE_URL`, `LEAKTRACE_KO`, `LEAKTRACE_KF`, `SEED_ADMIN_PASSWORD`, `SEED_AUDITOR_PASSWORD`. "
        "See `docs/deploy.md`."
    )


@contextlib.contextmanager
def shown_errors():
    """Show expected failures as plain messages; never a stack trace."""
    try:
        yield
    except ServiceError as e:
        st.error(e.message)
    except sa.exc.OperationalError:
        st.error("The database is temporarily unavailable. Please try again in a moment.")


def sidebar(ctx, actor) -> None:
    with st.sidebar:
        st.markdown(f"**{actor.name}**  \n{actor.email}  \nRole: `{actor.role}`")
        if st.button("Log out", use_container_width=True):
            st.session_state.clear()
            st.rerun()
        st.divider()
        try:
            with ctx.registry.connect() as conn:
                conn.execute(sa.text("SELECT 1"))
            st.caption("🟢 Database connected · keys loaded")
        except Exception:
            st.caption("🔴 Database unreachable")
        st.caption("Fictional demo. All people and documents are synthetic.")


def highlighted(html: str) -> None:
    st.markdown(f'<div class="lt-doc">{html}</div>', unsafe_allow_html=True)  # html is escaped by diff.summarise


def summary_metrics(summary) -> None:
    c = st.columns(5)
    c[0].metric("Words added", summary.words_added)
    c[1].metric("Words deleted", summary.words_deleted)
    c[2].metric("Paragraphs added", summary.paragraphs_added)
    c[3].metric("Paragraphs deleted", summary.paragraphs_deleted)
    c[4].metric("Paragraphs changed", summary.paragraphs_changed)
    if summary.figures:
        st.markdown("**Changed numbers and dates**")
        for old, new in summary.figures:
            st.markdown(f"- `{old}` → `{new}`")
    elif summary.unchanged:
        st.info("No text changes were found.")


def when(iso: str | None) -> str:
    return (iso or "")[:16].replace("T", " ") + (" UTC" if iso else "")
