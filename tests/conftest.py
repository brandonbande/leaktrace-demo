import base64
import os
import random

import pytest

from leaktrace.keys import Keys
from leaktrace.registry import connect

WORDS = ["council", "budget", "memo", "finance", "committee", "review", "allocation", "revenue", "report", "project", "quarter", "staff", "policy", "audit", "draft", "meeting", "approve", "proposal", "schedule", "capital", "transport", "health", "water", "roads", "members", "office", "consultation", "estimate", "shortfall", "reserve", "contract", "tender", "procurement", "district", "ward", "planning", "summary"]


def make_text(n_words: int, seed: int = 0, paragraphs: int = 4) -> str:
    rng = random.Random(seed)
    words = [rng.choice(WORDS) for _ in range(n_words)]
    size = max(1, n_words // paragraphs)
    paras = [" ".join(words[i : i + size]) + "." for i in range(0, n_words, size)]
    return "\n\n".join(p[0].upper() + p[1:] for p in paras)


@pytest.fixture
def keys() -> Keys:
    return Keys(ko=b"K" * 32 + b"o", kf=b"F" * 32 + b"f")


@pytest.fixture
def key_env(keys) -> dict:
    return {"LEAKTRACE_KO": base64.b64encode(keys.ko).decode(), "LEAKTRACE_KF": base64.b64encode(keys.kf).decode()}


@pytest.fixture
def sqlite_registry(tmp_path):
    reg = connect(f"sqlite:///{tmp_path / 'registry.db'}", create=True)
    yield reg
    reg.engine.dispose()


@pytest.fixture
def pg_registry():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    from leaktrace.registry.schema import DATA_TABLES, install_guards, remove_guards

    reg = connect(url, create=True)
    with reg.begin() as conn:
        remove_guards(conn)
        for t in DATA_TABLES:
            conn.execute(t.delete())
        install_guards(conn)
    yield reg
    reg.engine.dispose()


@pytest.fixture(params=["sqlite", "postgres"])
def registry(request, tmp_path):
    if request.param == "sqlite":
        reg = connect(f"sqlite:///{tmp_path / 'registry.db'}", create=True)
        yield reg
        reg.engine.dispose()
        return
    if not os.environ.get("TEST_DATABASE_URL"):
        pytest.skip("TEST_DATABASE_URL not set (run: docker compose up -d db)")
    yield request.getfixturevalue("pg_registry")
