from __future__ import annotations

import streamlit as st

from leaktrace.services import uploads as up

from .common import shown_errors, when

LABEL = {"accepted": "✅ Saved", "rejected": "⛔ Rejected", "cancelled": "↩️ Cancelled", "pending": "⏳ Waiting",
         "expired": "⌛ Expired"}


def render(ctx, actor) -> None:
    st.title("My history")
    with shown_errors():
        rows = up.my_uploads(ctx, actor)
        if not rows:
            st.info("You haven't uploaded anything yet.")
            return
        st.dataframe(
            [{"When": when(r.at), "Document": r.document_title, "Result": LABEL.get(r.status, r.status),
              "Edited version": f"v{r.base_number}" if r.base_number else "",
              "New version": f"v{r.new_number}" if r.new_number else "", "Note": r.note or "",
              "Reason": r.reason or ""} for r in rows],
            hide_index=True, use_container_width=True)
