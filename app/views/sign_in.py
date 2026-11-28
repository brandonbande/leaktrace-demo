from __future__ import annotations

import uuid

import streamlit as st

from leaktrace.services import auth

from .common import shown_errors


def _start(actor) -> None:
    st.session_state["auth"] = {"user_id": actor.id, "token_version": actor.token_version}
    st.rerun()


def render(ctx) -> None:
    client_key = st.session_state.setdefault("client_key", str(uuid.uuid4()))
    st.title("Leak-Tracing Demo")
    st.caption("Download your own copy of a confidential (fictional) document, edit it, and upload it back. "
               "Every copy carries an invisible fingerprint.")
    login, signup = st.tabs(["Log in", "Sign up"])
    with login, st.form("login"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Log in", type="primary"):
            with shown_errors():
                _start(auth.log_in(ctx, email, password))
    with signup, st.form("signup"):
        name = st.text_input("Your name")
        email = st.text_input("Email", key="su_email", help="Use a made-up address, e.g. chipo@example.com")
        password = st.text_input("Password", type="password", key="su_pw", help="At least 10 characters")
        if st.form_submit_button("Create account", type="primary"):
            with shown_errors():
                _start(auth.sign_up(ctx, name, email, password, client_key))
