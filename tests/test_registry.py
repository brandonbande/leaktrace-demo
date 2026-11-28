"""SPEC-005: registry, versions and hash chain (SQLite always; Postgres when TEST_DATABASE_URL is set)."""

import pytest
import sqlalchemy as sa

from conftest import make_text
from leaktrace.config import settings
from leaktrace.errors import InsufficientCapacity
from leaktrace.registry import store, verify_chain
from leaktrace.registry.schema import change_log, documents, remove_guards, versions

CFG = settings()


def _seed(reg, keys):
    with reg.begin() as conn:
        admin = store.create_user(conn, keys.ko, name="Admin", email="admin@example.com", password_hash=None, role="admin")
        nv = store.register_document(conn, keys.ko, CFG, title="Memo", text=make_text(300, 3), master_docx=None,
                                     actor_id=admin)
        store.set_published(conn, keys.ko, document_id=nv.document_id, published=True, actor_id=admin)
    return admin, nv


def test_entries_are_hashed_and_signed(registry, keys):  # AC1
    _seed(registry, keys)
    with registry.connect() as conn:
        rows = conn.execute(sa.select(change_log).order_by(change_log.c.seq)).mappings().all()
        assert [r["seq"] for r in rows] == [1, 2, 3]
        assert rows[0]["prev_hash"] == "0" * 64 and rows[1]["prev_hash"] == rows[0]["record_hash"]
        assert all(len(r["signature"]) == 64 for r in rows)
        assert verify_chain(conn, keys.ko).ok


@pytest.mark.parametrize("attack", ["edit_subject", "edit_time", "delete_row", "reorder"])
def test_tampering_detected(registry, keys, attack):  # AC2
    _seed(registry, keys)
    with registry.begin() as conn:
        remove_guards(conn)  # simulate someone with direct DB access
        if attack == "edit_subject":
            conn.execute(change_log.update().where(change_log.c.seq == 2).values(subject='{"x":1}'))
        elif attack == "edit_time":
            conn.execute(change_log.update().where(change_log.c.seq == 2).values(at="2020-01-01T00:00:00.000000Z"))
        elif attack == "delete_row":
            conn.execute(change_log.delete().where(change_log.c.seq == 2))
        else:
            conn.execute(change_log.update().where(change_log.c.seq == 2).values(seq=99))
            conn.execute(change_log.update().where(change_log.c.seq == 3).values(seq=2))
            conn.execute(change_log.update().where(change_log.c.seq == 99).values(seq=3))
    with registry.connect() as conn:
        result = verify_chain(conn, keys.ko)
    assert not result.ok and result.broken_seq == 2


def test_wrong_key_fails_signature(registry, keys):
    _seed(registry, keys)
    with registry.connect() as conn:
        r = verify_chain(conn, b"x" * 32)
    assert not r.ok and r.broken_seq == 1


@pytest.mark.parametrize("op", ["update", "delete"])
def test_change_log_is_append_only(registry, keys, op):  # AC3
    _seed(registry, keys)
    with pytest.raises(sa.exc.DBAPIError, match="append-only"), registry.begin() as conn:
        if op == "update":
            conn.execute(change_log.update().values(event_type="x"))
        else:
            conn.execute(change_log.delete())


def test_short_document_rejected_and_nothing_written(registry, keys):  # AC4
    with registry.begin() as conn:
        admin = store.create_user(conn, keys.ko, name="A", email="a@example.com", password_hash=None, role="admin")
    with pytest.raises(InsufficientCapacity), registry.begin() as conn:
        store.register_document(conn, keys.ko, CFG, title="Short", text="too short " * 20, master_docx=None,
                                actor_id=admin)
    with registry.connect() as conn:
        assert conn.execute(sa.select(sa.func.count()).select_from(documents)).scalar() == 0
        assert conn.execute(sa.select(sa.func.count()).select_from(change_log)).scalar() == 1


def test_version_and_log_entry_are_atomic(registry, keys):  # AC5
    admin, nv = _seed(registry, keys)
    with pytest.raises(RuntimeError), registry.begin() as conn:
        store.add_version(conn, keys.ko, CFG, document_id=nv.document_id, canonical_text=make_text(300, 9),
                          master_docx=None, base_version_id=nv.version_id, actor_id=admin, note="x")
        raise RuntimeError("crash after version insert")
    with registry.connect() as conn:
        assert conn.execute(sa.select(sa.func.count()).select_from(versions)).scalar() == 1
        assert conn.execute(sa.select(sa.func.count()).select_from(change_log)).scalar() == 3
        assert verify_chain(conn, keys.ko).ok
