"""Headless Streamlit checks (AppTest): pages render per role and the main user flow works in the UI."""

import base64
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

from helpers import ADMIN_PW, AUDITOR_PW


@pytest.fixture
def env(tmp_path, monkeypatch, keys):
    values = {
        "DATABASE_URL": f"sqlite:///{tmp_path / 'app.db'}",
        "LEAKTRACE_KO": base64.b64encode(keys.ko).decode(),
        "LEAKTRACE_KF": base64.b64encode(keys.kf).decode(),
        "SEED_ADMIN_PASSWORD": ADMIN_PW,
        "SEED_AUDITOR_PASSWORD": AUDITOR_PW,
    }
    for k, v in values.items():
        monkeypatch.setenv(k, v)
    return values


def _app():
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app" / "Home.py"), default_timeout=60)
    at.run()
    return at


def _login(at, email, pw):
    at.text_input[0].input(email)
    at.text_input[1].input(pw)
    at.button[0].click()
    at.run()
    return at


def test_missing_keys_show_setup_page(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'x.db'}")
    monkeypatch.setenv("LEAKTRACE_KO", "change-me")
    at = _app()
    assert any("isn't set up" in e.value for e in at.error)


def test_sign_in_page(env):
    at = _app()
    assert at.title[0].value == "Leak-Tracing Demo" and not at.exception


def test_auditor_sees_auditor_pages(env):
    at = _login(_app(), "auditor@example.com", AUDITOR_PW)
    assert not at.exception
    assert at.title[0].value == "Change log"


def test_admin_sees_admin_page(env):
    at = _login(_app(), "admin@example.com", ADMIN_PW)
    assert not at.exception and at.title[0].value == "Admin"
    assert any("Council Budget Memo" in m.value for m in at.markdown)


def test_user_signup_and_prepare_download(env):
    at = _app()
    at.text_input(key="su_email").input("chipo@example.com")
    at.text_input[2].input("Chipo")
    at.text_input(key="su_pw").input("correct-horse-battery-9")
    at.button[1].click()
    at.run()
    assert not at.exception and at.title[0].value == "Documents"
    at.button(key=[b.key for b in at.button if b.key and b.key.startswith("prep_")][0]).click()
    at.run()
    assert not at.exception and not at.error
