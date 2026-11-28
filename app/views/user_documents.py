"""User: download my copy (UC-05) and upload a replacement (UC-06/07/08)."""

from __future__ import annotations

import streamlit as st

from leaktrace.services import documents as docs
from leaktrace.services import uploads as up

from .common import highlighted, shown_errors, summary_metrics, when


def _download(ctx, actor, doc) -> None:
    key = f"dl_{doc.id}"
    fmt = st.radio("Format", ["docx", "pdf", "txt"], horizontal=True, key=f"fmt_{doc.id}",
                   format_func=lambda f: {"docx": "Word (.docx)", "pdf": "PDF (.pdf)", "txt": "Plain text (.txt)"}[f])
    if st.button("Prepare my copy", key=f"prep_{doc.id}", type="primary"):
        with shown_errors():
            st.session_state[key] = docs.download(ctx, actor, doc.id, fmt)
    ready = st.session_state.get(key)
    if ready:
        st.download_button(f"⬇️ Download {ready.filename}", ready.data, file_name=ready.filename, mime=ready.mime,
                           key=f"save_{doc.id}")
        st.caption("This copy is unique to you. Edit it in Word, Notepad or Google Docs (or export your edit as a "
                   "PDF), then upload it below.")


def _upload(ctx, actor, doc) -> None:
    pend_key = f"pending_{doc.id}"
    file = st.file_uploader("Upload your edited copy (.docx, .pdf or .txt)", type=["docx", "pdf", "txt"],
                            key=f"up_{doc.id}")
    if file is not None and st.button("Check my upload", key=f"chk_{doc.id}"):
        with shown_errors():
            st.session_state[pend_key] = up.check_upload(ctx, actor, doc.id, file.getvalue(), file.name)
    result = st.session_state.get(pend_key)
    if not result:
        return
    if result.status == "rejected":
        st.error(f"**Upload rejected.** {result.message}")
        if st.button("Try again", key=f"again_{doc.id}"):
            st.session_state.pop(pend_key, None)
            st.rerun()
        return
    if result.stale_warning:
        st.warning(f"⚠️ {result.stale_warning} Your changes are compared with both versions below.")
    else:
        st.success("All checks passed: same document, your own copy, current version, enough length.")
    st.subheader(f"Your changes to v{result.base_number}")
    summary_metrics(result.summary)
    highlighted(result.summary.html)
    if result.summary_vs_current is not None:
        st.subheader(f"Compared with the current version (v{result.current_number})")
        summary_metrics(result.summary_vs_current)
        with st.expander("Show highlighted text against the current version"):
            highlighted(result.summary_vs_current.html)
    note = st.text_area("Change note (required)", key=f"note_{doc.id}", max_chars=500,
                        placeholder="e.g. Updated budget figure")
    c1, c2 = st.columns(2)
    if c1.button("Confirm and save", type="primary", key=f"ok_{doc.id}", use_container_width=True):
        with shown_errors():
            number = up.confirm_upload(ctx, actor, result.upload_id, note)
            st.session_state.pop(pend_key, None)
            st.session_state.pop(f"dl_{doc.id}", None)
            st.session_state["flash"] = f"v{number} saved. Everyone now downloads v{number}."
            st.rerun()
    if c2.button("Cancel", key=f"cancel_{doc.id}", use_container_width=True):
        with shown_errors():
            up.cancel_upload(ctx, actor, result.upload_id)
            st.session_state.pop(pend_key, None)
            st.session_state["flash"] = "Upload cancelled. Nothing was saved."
            st.rerun()


def render(ctx, actor) -> None:
    st.title("Documents")
    if msg := st.session_state.pop("flash", None):
        st.success(msg)
    with shown_errors():
        documents = docs.list_documents(ctx, actor)
        if not documents:
            st.info("No documents have been published yet.")
            return
        titles = {d.id: d for d in documents}
        doc_id = st.selectbox("Document", list(titles), format_func=lambda i: titles[i].title) \
            if len(documents) > 1 else documents[0].id
        doc = titles[doc_id]
        st.markdown(f"### {doc.title}\nCurrent version **v{doc.current_number}** · {when(doc.current_date)}")
        left, right = st.columns(2, gap="large")
        with left:
            st.markdown("#### 1. Download your copy")
            _download(ctx, actor, doc)
        with right:
            st.markdown("#### 2. Upload a replacement")
            _upload(ctx, actor, doc)
