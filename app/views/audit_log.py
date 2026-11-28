"""Auditor: full change log with filters, paging and CSV export (UC-09)."""

from __future__ import annotations

from datetime import date

import streamlit as st

from leaktrace.services import audit

from .common import shown_errors


def render(ctx, actor) -> None:
    st.title("Change log")
    st.caption("Read-only. Every entry is hash-chained and signed; newest first.")
    with shown_errors():
        doc_opts = [("", "All documents"), *audit.all_documents(ctx, actor)]
        people = [("", "Everyone"), *audit.people(ctx, actor)]
        c1, c2, c3, c4 = st.columns([3, 3, 3, 3])
        doc_id = c1.selectbox("Document", [d for d, _ in doc_opts], format_func=dict(doc_opts).get)
        user_id = c2.selectbox("User", [u for u, _ in people], format_func=dict(people).get)
        events = c3.multiselect("Event", list(audit.EVENT_LABELS), format_func=audit.EVENT_LABELS.get)
        dates = c4.date_input("Dates (UTC)", value=(), max_value=date.today())
        f = audit.LogFilter(document_id=doc_id or None, user_id=user_id or None, event_types=tuple(events),
                            date_from=dates[0].isoformat() if len(dates) > 0 else None,
                            date_to=dates[-1].isoformat() if len(dates) > 0 else None)
        page = st.session_state.get("log_page", 0)
        rows, total = audit.change_log_page(ctx, actor, f, page)
        pages = max(1, -(-total // ctx.cfg.page_size))
        page = min(page, pages - 1)
        st.markdown(f"**{total}** entries · page {page + 1} of {pages}")
        st.dataframe(
            [{"#": r.seq, "Time (UTC)": r.at[:19].replace("T", " "), "Event": r.event, "User": r.user or "",
              "Document": r.document or "", "Version": f"v{r.version}" if r.version else "",
              "Base": f"v{r.base_version}" if r.base_version else "", "Changes": r.counts, "Note": r.note or "",
              "Checks": r.checks, "Content hash": (r.content_hash or "")[:16], "Record hash": r.record_hash[:16],
              "Details": r.details} for r in rows],
            hide_index=True, use_container_width=True)
        b1, b2, _, b4 = st.columns([1, 1, 3, 2])
        if b1.button("◀ Newer", disabled=page == 0):
            st.session_state["log_page"] = page - 1
            st.rerun()
        if b2.button("Older ▶", disabled=page >= pages - 1):
            st.session_state["log_page"] = page + 1
            st.rerun()
        if b4.button("Prepare CSV export", use_container_width=True):
            with shown_errors():
                st.session_state["csv"] = audit.change_log_csv(ctx, actor, f)
        if st.session_state.get("csv"):
            st.download_button("⬇️ Download change_log.csv", st.session_state["csv"], "change_log.csv", "text/csv")
