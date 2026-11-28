"""SPEC-009…SPEC-013, SPEC-015 at the service layer, including the PDF's main scenario and control cases."""

import pytest
import sqlalchemy as sa

from helpers import admin, auditor, make_context, memo, sign_up, text_of
from leaktrace.canonical import to_ordinary_spaces
from leaktrace.config import settings
from leaktrace.registry.schema import change_log, uploads, users, versions
from leaktrace.services import PermissionDenied, ServiceError, TooManyAttempts, audit, auth
from leaktrace.services import admin as adm
from leaktrace.services import documents as docs
from leaktrace.services import uploads as up
from leaktrace.services.permissions import GUARDED, PERMISSIONS, Actor
from leaktrace.tracing import NOT_FOUND

A = settings().alphabet


@pytest.fixture(params=["sqlite", "postgres"])
def ctx(request, keys, tmp_path):
    if request.param == "sqlite":
        context = make_context(keys, f"sqlite:///{tmp_path / 'demo.db'}")
    else:
        reg = request.getfixturevalue("pg_registry")  # skips without TEST_DATABASE_URL; tables emptied
        context = make_context(keys, str(reg.engine.url.render_as_string(hide_password=False)))
    yield context
    context.registry.engine.dispose()


def _chipo_edit(text: str) -> str:
    """Chipo's edit as an editor would make it: existing (fingerprinted) spaces stay, new words use U+0020."""
    paras = [p for p in text.split("\n\n") if not to_ordinary_spaces(p).startswith("Community facilities")]
    out = "\n\n".join(paras).replace("$1.2m", "$1.5m")
    return out.replace("season.", "season. Contractors must finish by June.", 1)


def _first_words(text: str, n: int) -> str:
    from leaktrace.canonical import is_space_like
    seen = 0
    for i, ch in enumerate(text):
        if is_space_like(ch):
            seen += 1
            if seen == n:
                return text[:i]
    return text


# ---------- SPEC-009 accounts ----------

def test_sign_up_active_and_sees_published(ctx):  # AC1
    chipo = sign_up(ctx, "Chipo")
    assert chipo.role == "user"
    assert [d.title for d in docs.list_documents(ctx, chipo)] == ["Council Budget Memo"]


def test_duplicate_email_and_weak_password(ctx):  # AC2
    sign_up(ctx, "Chipo")
    with pytest.raises(ServiceError, match="already exists"):
        sign_up(ctx, "Chipo")
    with pytest.raises(ServiceError, match="at least 10"):
        auth.sign_up(ctx, "Bob", "bob@example.com", "short", "k")
    with pytest.raises(ServiceError, match="too common"):
        auth.sign_up(ctx, "Bob", "bob@example.com", "password123", "k")


def test_generic_login_error(ctx):  # AC3
    sign_up(ctx, "Chipo")
    for email, pw in [("chipo@example.com", "wrong-password-x"), ("nobody@example.com", "whatever-123")]:
        with pytest.raises(ServiceError) as e:
            auth.log_in(ctx, email, pw)
        assert e.value.message == "Email or password is incorrect."


NON_PUBLIC = [
    (docs.list_documents, ()), (docs.get_document, ("x",)), (docs.admin_documents, ()),
    (docs.register_document, ("t", b"", "a.txt")), (docs.admin_get, ("x",)), (docs.publish, ("x",)),
    (docs.download, ("x", "txt")), (up.check_upload, ("x", b"", "a.txt")), (up.confirm_upload, ("x", "n")),
    (up.cancel_upload, ("x",)), (up.my_uploads, ()), (audit.change_log_page, (audit.LogFilter(),)),
    (audit.change_log_csv, (audit.LogFilter(),)), (audit.people, ()), (audit.all_documents, ()),
    (audit.document_versions, ("x",)), (audit.compare, ("a", "b")), (audit.trace, ()), (audit.verify_chain, ()),
    (adm.reset_demo, ("nope",)),
]


def test_every_guarded_function_is_covered():  # AC5: nothing guarded is missing from the matrix
    covered = {f"{fn.__module__}.{fn.__name__}" for fn, _ in NON_PUBLIC}
    assert covered == set(GUARDED)


@pytest.mark.parametrize("fn,args", NON_PUBLIC, ids=lambda v: getattr(v, "__name__", ""))
@pytest.mark.parametrize("role", [None, "user", "admin", "auditor"])
def test_permission_matrix(ctx, fn, args, role):  # AC4, AC5
    actor = None if role is None else Actor(id="nobody", role=role, name="n", email="n@example.com")
    allowed = role in PERMISSIONS[fn.permission]
    try:
        fn(ctx, actor, *args)
    except PermissionDenied:
        assert not allowed, f"{role} should be allowed {fn.permission}"
        return
    except Exception:
        pass  # allowed past the guard; failed later on fake inputs
    assert allowed, f"{role} must be denied {fn.permission}"


def test_login_and_signup_rate_limits(ctx):  # AC6
    sign_up(ctx, "Chipo")
    for _ in range(10):
        with pytest.raises(ServiceError):
            auth.log_in(ctx, "chipo@example.com", "wrong-password-x")
    with pytest.raises(TooManyAttempts):
        auth.log_in(ctx, "chipo@example.com", "correct-horse-battery-9")
    for i in range(5):
        auth.sign_up(ctx, f"U{i}", f"u{i}@example.com", "correct-horse-battery-9", "same-session")
    with pytest.raises(TooManyAttempts):
        auth.sign_up(ctx, "U9", "u9@example.com", "correct-horse-battery-9", "same-session")


def test_token_version_ends_session(ctx):  # AC7
    chipo = sign_up(ctx, "Chipo")
    assert auth.resolve_actor(ctx, chipo.id, chipo.token_version)
    auth.end_all_sessions(ctx, chipo.id)
    assert auth.resolve_actor(ctx, chipo.id, chipo.token_version) is None


# ---------- SPEC-010 register / publish / download ----------

def test_register_publish_download(ctx):
    a = admin(ctx)
    with pytest.raises(ServiceError, match="too short"):
        docs.register_document(ctx, a, "Short", b"only a few words here", "s.txt")  # AC1
    body = ("Fictional report sentence number one with several words. " * 20).encode()
    info = docs.register_document(ctx, a, "Report", body, "r.txt")
    assert info.current_number == 1 and not info.published
    chipo, bob = sign_up(ctx, "Chipo"), sign_up(ctx, "Bob")
    assert "Report" not in [d.title for d in docs.list_documents(ctx, chipo)]  # AC3
    docs.publish(ctx, a, info.id)  # AC2
    assert "Report" in [d.title for d in docs.list_documents(ctx, chipo)]
    c1 = docs.download(ctx, chipo, info.id, "txt")
    c2 = docs.download(ctx, chipo, info.id, "txt")
    b1 = docs.download(ctx, bob, info.id, "txt")
    assert c1.data == c2.data and c1.data != b1.data  # AC5
    assert to_ordinary_spaces(c1.data.decode()) == to_ordinary_spaces(b1.data.decode())
    with pytest.raises(PermissionDenied):  # AC6
        docs.download(ctx, auditor(ctx), info.id, "txt")
    with ctx.registry.connect() as conn:  # AC4
        assert conn.execute(sa.select(sa.func.count()).select_from(change_log)
                            .where(change_log.c.event_type == "download")).scalar() == 3


# ---------- main scenario + control cases (SPEC-011, SPEC-012, SPEC-013) ----------

def _upload_edit(ctx, user, doc_id, copy, edit=_chipo_edit, name="memo.txt"):
    edited = edit(copy.data.decode()).encode()
    return up.check_upload(ctx, user, doc_id, edited, name)


def test_main_scenario_and_auditor_view(ctx):
    chipo = sign_up(ctx, "Chipo")
    doc = memo(ctx, chipo)
    copy = docs.download(ctx, chipo, doc.id, "txt")
    check = _upload_edit(ctx, chipo, doc.id, copy)
    assert check.status == "pending" and check.stale_warning is None  # AC6
    s = check.summary
    assert s.paragraphs_deleted == 1 and ("$1.2m", "$1.5m") in s.figures and s.words_added >= 5  # SPEC-012 AC1
    with pytest.raises(ServiceError, match="short note"):
        up.confirm_upload(ctx, chipo, check.upload_id, "  ")  # SPEC-012 AC2
    assert up.confirm_upload(ctx, chipo, check.upload_id, "Updated budget figure") == 2
    with ctx.registry.connect() as conn:
        v2 = conn.execute(sa.select(versions).where(versions.c.number == 2)).mappings().first()
    assert not any(ch in A.chars for ch in v2["canonical_text"])  # SPEC-012 AC3
    # every user's next download is v2 (AC6)
    assert docs.download(ctx, sign_up(ctx, "Tendai"), doc.id, "txt").version_number == 2

    aud = auditor(ctx)
    rows, total = audit.change_log_page(ctx, aud, audit.LogFilter(document_id=doc.id))
    saved = [r for r in rows if r.event_type == "version_saved"][0]
    assert saved.user == "Chipo" and saved.version == 2 and saved.base_version == 1
    assert saved.note == "Updated budget figure" and saved.checks == "all checks passed"
    assert saved.content_hash and saved.record_hash and "$1.2m → $1.5m" in saved.counts
    assert any(r.event_type == "download" and r.user == "Chipo" and r.version == 1 for r in rows)  # SPEC-013 AC1
    vs = audit.document_versions(ctx, aud, doc.id)
    cmp = audit.compare(ctx, aud, vs[0].id, vs[1].id)  # SPEC-013 AC4
    assert cmp.b.author == "Chipo" and "lt-add" in cmp.summary.html
    assert audit.verify_chain(ctx, aud).ok  # SPEC-013 AC6
    csv_bytes = audit.change_log_csv(ctx, aud, audit.LogFilter(document_id=doc.id))  # AC3
    assert csv_bytes.decode("utf-8-sig").count("\n") == total + 1


def test_control_other_users_copy(ctx):  # SPEC-011 AC3
    chipo, bob = sign_up(ctx, "Chipo"), sign_up(ctx, "Bob")
    doc = memo(ctx, chipo)
    docs.download(ctx, bob, doc.id, "txt")
    chipo_copy = docs.download(ctx, chipo, doc.id, "txt")
    r = _upload_edit(ctx, bob, doc.id, chipo_copy)
    assert r.status == "rejected" and r.message == "Copy issued to another user." and r.flagged


def test_control_stale_version(ctx):  # SPEC-011 AC5, SPEC-012 AC5
    chipo, bob = sign_up(ctx, "Chipo"), sign_up(ctx, "Bob")
    doc = memo(ctx, chipo)
    chipo_copy = docs.download(ctx, chipo, doc.id, "txt")
    bob_copy = docs.download(ctx, bob, doc.id, "txt")
    b = _upload_edit(ctx, bob, doc.id, bob_copy, edit=lambda t: t.replace("eleven", "twelve", 1))
    up.confirm_upload(ctx, bob, b.upload_id, "Fixed burst count")
    c = _upload_edit(ctx, chipo, doc.id, chipo_copy)
    assert c.status == "pending" and c.stale_warning == "You edited v1; current is v2."
    assert c.summary_vs_current is not None
    assert up.confirm_upload(ctx, chipo, c.upload_id, "Budget figure") == 3


def test_control_unrelated_document(ctx):  # SPEC-011 AC1
    chipo = sign_up(ctx, "Chipo")
    doc = memo(ctx, chipo)
    docs.download(ctx, chipo, doc.id, "txt")
    unrelated = ("A completely different fictional text about gardening and seasonal planting. " * 15).encode()
    r = up.check_upload(ctx, chipo, doc.id, unrelated, "other.txt")
    assert r.status == "rejected" and r.message == "This does not match the document."


def test_control_no_fingerprint(ctx):  # SPEC-011 AC2
    chipo = sign_up(ctx, "Chipo")
    doc = memo(ctx, chipo)
    copy = docs.download(ctx, chipo, doc.id, "txt")
    pasted = to_ordinary_spaces(_chipo_edit(copy.data.decode())).encode()
    r = up.check_upload(ctx, chipo, doc.id, pasted, "pasted.txt")
    assert r.status == "rejected" and r.message.startswith("No fingerprint found") and r.flagged
    assert "issued_to_uploader" not in r.checks  # fingerprint check ran first


def test_control_capacity(ctx):  # SPEC-011 AC4
    chipo = sign_up(ctx, "Chipo")
    doc = memo(ctx, chipo)
    copy = docs.download(ctx, chipo, doc.id, "txt")
    r = _upload_edit(ctx, chipo, doc.id, copy, edit=lambda t: _first_words(t, 80))
    assert r.status == "rejected" and r.message.startswith("Too short") and r.checks["capacity"]["spaces"] < 87


def test_control_leak_traced(ctx):  # SPEC-013 AC5
    chipo, bob = sign_up(ctx, "Chipo"), sign_up(ctx, "Bob")
    doc = memo(ctx, chipo)
    c = _upload_edit(ctx, chipo, doc.id, docs.download(ctx, chipo, doc.id, "txt"))
    up.confirm_upload(ctx, chipo, c.upload_id, "Updated budget figure")
    leaked = docs.download(ctx, bob, doc.id, "docx")
    aud = auditor(ctx)
    t = audit.trace(ctx, aud, data=leaked.data, filename="leak.docx")
    assert t.status == "identified" and t.recipient_name == "Bob" and t.version_number == 2
    plain = audit.trace(ctx, aud, text=to_ordinary_spaces(text_of(leaked.data, "l.docx")))
    assert plain.message == NOT_FOUND and plain.recipient_name is None


def test_cancel_and_history(ctx):  # SPEC-012 AC4, AC9
    chipo, bob = sign_up(ctx, "Chipo"), sign_up(ctx, "Bob")
    doc = memo(ctx, chipo)
    r = _upload_edit(ctx, chipo, doc.id, docs.download(ctx, chipo, doc.id, "txt"))
    up.cancel_upload(ctx, chipo, r.upload_id)
    with ctx.registry.connect() as conn:
        assert conn.execute(sa.select(sa.func.count()).select_from(versions)).scalar() == 1
    assert [h.status for h in up.my_uploads(ctx, chipo)] == ["cancelled"]
    assert up.my_uploads(ctx, bob) == []
    with pytest.raises(ServiceError):
        up.confirm_upload(ctx, bob, r.upload_id, "steal")  # object check


def test_expired_pending_upload(ctx):  # SPEC-012 AC8
    chipo = sign_up(ctx, "Chipo")
    doc = memo(ctx, chipo)
    r = _upload_edit(ctx, chipo, doc.id, docs.download(ctx, chipo, doc.id, "txt"))
    with ctx.registry.begin() as conn:
        conn.execute(uploads.update().where(uploads.c.id == r.upload_id).values(at="2020-01-01T00:00:00.000000Z"))
    with pytest.raises(ServiceError, match="expired"):
        up.confirm_upload(ctx, chipo, r.upload_id, "late")


def test_highlight_escapes_html(ctx):  # SPEC-012 AC7
    from leaktrace.attribution.diff import summarise
    s = summarise("Safe text here.", "Safe text <script>alert(1)</script> here.")
    assert "<script>" not in s.html and "&lt;script&gt;" in s.html


def test_docx_round_trip_through_upload(ctx):
    chipo = sign_up(ctx, "Chipo")
    doc = memo(ctx, chipo)
    copy = docs.download(ctx, chipo, doc.id, "docx")
    from helpers import edit_docx

    def word_edit(d):
        for p in d.paragraphs:
            for run in p.runs:
                if "$1.2m" in run.text:
                    run.text = run.text.replace("$1.2m", "$1.5m")
    r = up.check_upload(ctx, chipo, doc.id, edit_docx(copy.data, word_edit), "memo.docx")
    assert r.status == "pending" and ("$1.2m", "$1.5m") in r.summary.figures


def test_tampered_row_detected_by_verify_page(ctx):  # SPEC-013 AC6
    from leaktrace.registry.schema import remove_guards
    aud = auditor(ctx)
    sign_up(ctx, "Chipo")
    with ctx.registry.begin() as conn:
        remove_guards(conn)
        conn.execute(change_log.update().where(change_log.c.seq == 2).values(event_type="edited"))
    r = audit.verify_chain(ctx, aud)
    assert not r.ok and r.broken_seq == 2


# ---------- SPEC-015 reset ----------

def test_reset_demo(ctx):
    a = admin(ctx)
    chipo = sign_up(ctx, "Chipo")
    doc = memo(ctx, chipo)
    docs.download(ctx, chipo, doc.id, "txt")
    with pytest.raises(ServiceError, match="Type RESET"):
        adm.reset_demo(ctx, a, "reset please")  # AC2
    with pytest.raises(PermissionDenied):
        adm.reset_demo(ctx, chipo, "RESET")  # AC3
    with ctx.registry.connect() as conn:
        f3_before = conn.execute(sa.select(versions.c.features)).scalar()["f3"]
    adm.reset_demo(ctx, a, "RESET")
    with ctx.registry.connect() as conn:
        assert {r.role for r in conn.execute(sa.select(users.c.role))} == {"admin", "auditor"}  # AC1
        assert conn.execute(sa.select(sa.func.count()).select_from(change_log)).scalar() == 1
        assert conn.execute(sa.select(versions.c.features)).scalar()["f3"] == f3_before  # AC4
    assert audit.verify_chain(ctx, auditor(ctx)).ok  # AC5
    assert [d.current_number for d in docs.list_documents(ctx, admin(ctx))] == [1]
