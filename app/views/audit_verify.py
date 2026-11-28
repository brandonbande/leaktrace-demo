"""Auditor: verify the registry chain (UC-12)."""

from __future__ import annotations

import streamlit as st

from leaktrace.services import audit

from .common import shown_errors


def render(ctx, actor) -> None:
    st.title("Verify registry chain")
    st.caption("Recomputes every record hash and signature, in order.")
    if st.button("Verify now", type="primary"):
        with shown_errors():
            r = audit.verify_chain(ctx, actor)
            if r.ok:
                st.success(f"✅ Chain intact: all {r.checked} entries verified.")
            else:
                st.error(f"❌ Chain broken at entry #{r.broken_seq}: {r.reason}. "
                         f"{r.checked} entries before it verified.")
