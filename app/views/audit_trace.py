"""Auditor: trace a leaked copy (UC-11)."""

from __future__ import annotations

import streamlit as st

from leaktrace.services import audit

from .common import shown_errors


def render(ctx, actor) -> None:
    st.title("Trace a leaked copy")
    st.caption("Upload or paste text found outside the system. A person is named only when the evidence "
               "verifies; otherwise the answer is “Attributed leaker not found”.")
    tab_file, tab_text = st.tabs(["Upload a file", "Paste text"])
    result = None
    with tab_file:
        file = st.file_uploader(".txt, .docx or .pdf", type=["txt", "docx", "pdf"], key="trace_file")
        if file is not None and st.button("Trace file", type="primary"):
            with shown_errors():
                result = audit.trace(ctx, actor, data=file.getvalue(), filename=file.name)
    with tab_text:
        text = st.text_area("Leaked text", height=220)
        if st.button("Trace text", type="primary"):
            with shown_errors():
                result = audit.trace(ctx, actor, text=text)
    if result is None:
        return
    if result.status == "identified":
        st.success(f"### {result.message}")
        st.markdown(f"- **Recipient:** {result.recipient_name} ({result.recipient_email})\n"
                    f"- **Document:** {result.document} · v{result.version_number}\n"
                    f"- **Ownership:** verified by {result.ownership_feature} (score {result.ownership_score})\n"
                    f"- **Attribution:** {'HMAC tag verified' if result.method == 'tag' else 'alignment above t1/t2'}\n"
                    f"- **Trace case:** `{result.trace_id}`")
    elif result.status == "inconclusive":
        st.warning(f"### {result.message}")
        st.markdown(f"Ownership verified: **{result.document}** v{result.version_number} "
                    f"({result.ownership_feature}). Trace case `{result.trace_id}`.")
    else:
        st.info(f"### {result.message}")
