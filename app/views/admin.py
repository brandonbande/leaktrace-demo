"""Administrator: register (UC-04), publish (UC-03), reset (UC-13)."""

from __future__ import annotations

import streamlit as st

from leaktrace.services import admin as adm
from leaktrace.services import documents as docs

from .common import shown_errors, when


def render(ctx, actor) -> None:
    st.title("Admin")
    if msg := st.session_state.pop("flash", None):
        st.success(msg)
    with shown_errors():
        st.subheader("Documents")
        for d in docs.admin_documents(ctx, actor):
            c1, c2, c3 = st.columns([4, 2, 2])
            c1.markdown(f"**{d.title}** · v{d.current_number} · {d.versions} version(s) · {when(d.current_date)}")
            c2.markdown("🟢 Published" if d.published else "⚪ Not published")
            label = "Unpublish" if d.published else "Publish to all users"
            if c3.button(label, key=f"pub_{d.id}", use_container_width=True):
                with shown_errors():
                    docs.publish(ctx, actor, d.id, not d.published)
                    st.rerun()

    st.subheader("Register a document")
    with st.form("register", clear_on_submit=True):
        title = st.text_input("Title")
        file = st.file_uploader(".txt, .docx or .pdf, at least about 90 words", type=["txt", "docx", "pdf"])
        if st.form_submit_button("Register as v1", type="primary"):
            if file is None:
                st.error("Choose a file to register.")
            else:
                with shown_errors():
                    info = docs.register_document(ctx, actor, title, file.getvalue(), file.name)
                    st.session_state["flash"] = f"“{info.title}” registered as v1. Publish it to make it visible."
                    st.rerun()

    st.subheader("Reset the demo")
    st.caption("Deletes every account, version, upload and log entry, then restores the seeded memo and the "
               "admin and auditor accounts. You'll be logged out.")
    with st.form("reset"):
        word = st.text_input(f"Type {adm.CONFIRM_WORD} to confirm")
        if st.form_submit_button("Reset demo"):
            with shown_errors():
                adm.reset_demo(ctx, actor, word)
                st.session_state.clear()
                st.rerun()
