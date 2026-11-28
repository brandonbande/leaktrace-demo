"""Auditor: compare any two versions (UC-10)."""

from __future__ import annotations

import streamlit as st

from leaktrace.services import audit

from .common import highlighted, shown_errors, summary_metrics, when


def render(ctx, actor) -> None:
    st.title("Compare versions")
    with shown_errors():
        docs = audit.all_documents(ctx, actor)
        if not docs:
            st.info("No documents yet.")
            return
        names = dict(docs)
        doc_id = st.selectbox("Document", list(names), format_func=names.get)
        versions = audit.document_versions(ctx, actor, doc_id)
        if len(versions) < 2:
            st.info("This document has only one version so far.")
            return
        label = {v.id: f"v{v.number} by {v.author} · {when(v.created_at)}" for v in versions}
        c1, c2 = st.columns(2)
        a = c1.selectbox("From", list(label), index=len(versions) - 2, format_func=label.get)
        b = c2.selectbox("To", list(label), index=len(versions) - 1, format_func=label.get)
        if a == b:
            st.info("Pick two different versions.")
            return
        cmp = audit.compare(ctx, actor, a, b)
        st.markdown(f"**v{cmp.a.number}** ({cmp.a.author}) → **v{cmp.b.number}** by **{cmp.b.author}** · "
                    f"note: _{cmp.b.note or '—'}_")
        summary_metrics(cmp.summary)
        highlighted(cmp.summary.html)
