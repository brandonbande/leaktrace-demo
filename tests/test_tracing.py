"""SPEC-008: attribution and leak tracing."""

import random
import time

import pytest

from conftest import make_text
from leaktrace.canonical import to_ordinary_spaces
from leaktrace.config import settings
from leaktrace.fingerprint.payload import build_payload
from leaktrace.packager import package
from leaktrace.registry import store
from leaktrace.tracing import NOT_FOUND, trace_and_record, trace_text

CFG = settings()


def _setup(reg, keys, n_recipients, words=500, seed=1):
    with reg.begin() as conn:
        admin = store.create_user(conn, keys.ko, name="Admin", email="admin@example.com", password_hash=None, role="admin")
        nv = store.register_document(conn, keys.ko, CFG, title="Doc", text=make_text(words, seed), master_docx=None,
                                     actor_id=admin)
        v = store.get_version(conn, nv.version_id)
        copies = {}
        for i in range(n_recipients):
            uid = store.create_user(conn, keys.ko, name=f"R{i}", email=f"r{i}@example.com", password_hash=None, role="user")
            idx = store.recipient_index(conn, uid)
            data = package(v["canonical_text"], build_payload(1, nv.doc_id16, idx, keys.kf), "txt")
            store.record_download(conn, keys.ko, version_id=nv.version_id, document_id=nv.document_id, user_id=uid,
                                  fmt="txt", copy_sha256="x")
            copies[uid] = data.decode()
    return nv, copies


@pytest.mark.parametrize("n", [10, 50])
def test_unedited_copies_identified(sqlite_registry, keys, n):  # AC1
    nv, copies = _setup(sqlite_registry, keys, n)
    with sqlite_registry.connect() as conn:
        for uid, text in copies.items():
            r = trace_text(conn, text, keys.kf)
            assert r.status == "identified" and r.recipient_user_id == uid


def test_no_false_accusation(sqlite_registry, keys):  # AC2
    nv, copies = _setup(sqlite_registry, keys, 10)
    plain = to_ordinary_spaces(next(iter(copies.values())))
    with sqlite_registry.begin() as conn:
        v = store.get_version(conn, nv.version_id)
        outsider = store.create_user(conn, keys.ko, name="Out", email="out@example.com", password_hash=None, role="user")
        oidx = store.recipient_index(conn, outsider)
        outsider_copy = package(v["canonical_text"], build_payload(1, nv.doc_id16, oidx, keys.kf), "txt").decode()
    with sqlite_registry.connect() as conn:
        for text in (plain, outsider_copy):
            r = trace_text(conn, text, keys.kf)
            assert r.status == "inconclusive" and r.message == NOT_FOUND


def test_inconclusive_record_has_no_names(sqlite_registry, keys):  # AC3
    nv, copies = _setup(sqlite_registry, keys, 5)
    plain = to_ordinary_spaces(next(iter(copies.values())))
    with sqlite_registry.begin() as conn:
        report, _ = trace_and_record(conn, plain, keys.kf, keys.ko, None)
    assert report.message == NOT_FOUND and report.recipient_name is None and report.recipient_index is None


def test_unregistered_text_not_owned(sqlite_registry, keys):  # AC4
    _setup(sqlite_registry, keys, 3)
    with sqlite_registry.connect() as conn:
        assert trace_text(conn, make_text(400, seed=999), keys.kf).status == "not_owned"


@pytest.mark.parametrize("fraction", [0.10, 0.25, 0.50, 0.75])
def test_excerpts_traced(sqlite_registry, keys, fraction):  # AC5
    nv, copies = _setup(sqlite_registry, keys, 10, words=1500, seed=3)
    uid, text = list(copies.items())[4]
    words = text.split("\n\n")
    joined = "\n\n".join(words)
    n = int(len(joined) * fraction)
    start = random.Random(1).randrange(0, len(joined) - n)
    excerpt = joined[start : start + n]
    with sqlite_registry.connect() as conn:
        r = trace_text(conn, excerpt, keys.kf)
    assert r.status in ("identified", "inconclusive")
    if r.status == "identified":
        assert r.recipient_user_id == uid  # never a wrong name


def test_trace_speed_5000_words_50_recipients(sqlite_registry, keys):  # AC7
    nv, copies = _setup(sqlite_registry, keys, 50, words=5000, seed=8)
    text = to_ordinary_spaces(list(copies.values())[0])  # forces the alignment path
    with sqlite_registry.connect() as conn:
        t0 = time.perf_counter()
        trace_text(conn, text, keys.kf)
        assert time.perf_counter() - t0 < 1.0


def test_valid_tag_for_unissued_copy_abstains(sqlite_registry, keys):
    """Regression: a verified tag naming a copy nobody was issued must not fall back to alignment."""
    nv, copies = _setup(sqlite_registry, keys, 8)
    with sqlite_registry.connect() as conn:
        v = store.get_version(conn, nv.version_id)
    outsider = package(v["canonical_text"], build_payload(1, nv.doc_id16, 65000, keys.kf), "txt").decode()
    loose = __import__("dataclasses").replace(CFG, t1=0.0, t2=0.0)  # even with permissive thresholds
    with sqlite_registry.connect() as conn:
        r = trace_text(conn, outsider, keys.kf, loose)
    assert r.status == "inconclusive" and r.recipient_user_id is None and r.evidence["decoded_not_issued"]
