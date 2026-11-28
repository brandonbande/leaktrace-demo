"""SPEC-017: PDF copies — writer, reader, and the web flows (download, upload, register, trace)."""

import shutil
import subprocess
import unicodedata

import pytest
from hypothesis import HealthCheck, given
from hypothesis import settings as hsettings
from hypothesis import strategies as st

from conftest import make_text
from helpers import admin, auditor, memo, sign_up
from leaktrace.canonical import canonicalise, to_ordinary_spaces
from leaktrace.config import settings
from leaktrace.errors import UnsupportedFile
from leaktrace.fingerprint.embed import embed
from leaktrace.fingerprint.payload import build_payload
from leaktrace.packager import package, read_text
from leaktrace.packager.docx_io import text_to_docx
from leaktrace.packager.pdf_io import read_pdf, text_to_pdf
from leaktrace.services import audit
from leaktrace.services import documents as docs
from leaktrace.services import uploads as up
from test_services import _chipo_edit, ctx  # noqa: F401  (ctx is the SQLite + Postgres fixture)

fitz = pytest.importorskip("pymupdf")
CFG = settings()
PAYLOAD = build_payload(1, 10, 20, b"k" * 32)
ALPHABET = {" ", " ", " ", " ", " "}


def _alphabet_count(s: str) -> int:
    return sum(ch in ALPHABET for ch in s)


# ---------- writer + reader (AC1, AC2, AC6) ----------

@pytest.mark.parametrize("words", [120, 2500, 9000])
def test_pdf_round_trip_exact(words):  # AC1: code-point equality, multi-page, manual breaks
    text = make_text(words) + "\n\nSigned: Finance Office\nWard 7\nHarare"
    fp = embed(text, PAYLOAD, CFG.alphabet, CFG.min_spaces)
    data = package(text, PAYLOAD, "pdf")
    back = read_text(data, "copy.pdf").text
    assert back == fp, [unicodedata.name(c) for c in set(back) - set(fp)]
    assert _alphabet_count(back) == _alphabet_count(fp) > 0
    assert len(data) < CFG.max_upload_mb * 1024 * 1024  # a copy can always be uploaded back


_word = st.text(alphabet=st.characters(min_codepoint=0x21, max_codepoint=0x7E), min_size=1, max_size=14)
_line = st.lists(_word, min_size=1, max_size=40).map(" ".join)
_para = st.lists(_line, min_size=1, max_size=3).map("\n".join)
_doc = st.lists(_para, min_size=1, max_size=12).map("\n\n".join)


@hsettings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(_doc)
def test_pdf_round_trip_property(text):  # AC1 (property): any paragraph/line structure survives
    fp = embed(text, PAYLOAD, CFG.alphabet, 0)
    assert read_pdf(text_to_pdf(fp)) == fp


def test_pdf_never_splits_words():  # AC2: every wrapped line ends at a space character
    text = make_text(600, paragraphs=3)
    fp = embed(text, PAYLOAD, CFG.alphabet, CFG.min_spaces)
    doc = fitz.open(stream=text_to_pdf(fp), filetype="pdf")
    words = set(to_ordinary_spaces(fp).split())
    wrapped = 0
    for page in doc:
        for block in page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]:
            for line in block.get("lines", []):
                s = "".join(sp["text"] for sp in line["spans"])
                assert all(w in words for w in to_ordinary_spaces(s).split()), repr(s)
                wrapped += s[-1] in ALPHABET or s[-1] == " "
    assert wrapped > 10


def test_old_flags_lose_the_fingerprint():  # D-026 evidence: why the reader keeps whitespace
    fp = embed(make_text(150), PAYLOAD, CFG.alphabet, CFG.min_spaces)
    page = fitz.open(stream=text_to_pdf(fp), filetype="pdf")[0]
    assert _alphabet_count(page.get_text("text", flags=0)) == 0
    assert _alphabet_count(page.get_text("text", flags=fitz.TEXT_PRESERVE_WHITESPACE)) > 0


def _blank_pdf(pages=1, password=None) -> bytes:
    doc = fitz.open()
    for _ in range(pages):
        doc.new_page()
    if password:
        return doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw=password, user_pw=password)
    return doc.tobytes()


def test_bad_pdfs_rejected_plainly():  # AC6
    with pytest.raises(UnsupportedFile, match="isn't a readable PDF"):
        read_text(b"%PDF-1.7 not really a pdf", "x.pdf")
    with pytest.raises(UnsupportedFile, match="password-protected"):
        read_text(_blank_pdf(password="secret-123"), "x.pdf")
    with pytest.raises(UnsupportedFile, match="no selectable text"):
        read_text(_blank_pdf(), "x.pdf")
    with pytest.raises(UnsupportedFile, match="more than 3 pages"):
        read_pdf(_blank_pdf(pages=4), max_pages=3)


@pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice not installed")
def test_libreoffice_pdf_of_docx_copy_keeps_fingerprint(tmp_path):  # AC3
    text = make_text(400)
    fp = embed(text, PAYLOAD, CFG.alphabet, CFG.min_spaces)
    src = tmp_path / "copy.docx"
    src.write_bytes(package(text, PAYLOAD, "docx", master_docx=text_to_docx(text)))
    subprocess.run(["soffice", "--headless", f"-env:UserInstallation=file://{tmp_path}/lo",
                    "--convert-to", "pdf", "--outdir", str(tmp_path), str(src)],
                   check=True, capture_output=True, timeout=120)
    back = read_text((tmp_path / "copy.pdf").read_bytes(), "copy.pdf").text
    assert canonicalise(back) == canonicalise(fp)
    assert [c for c in back if c in ALPHABET] == [c for c in fp if c in ALPHABET]


# ---------- web flows (AC4, AC5) ----------

def test_pdf_download_upload_and_trace(ctx):  # noqa: F811  AC4
    chipo, bob = sign_up(ctx, "Chipo"), sign_up(ctx, "Bob")
    doc = memo(ctx, chipo)
    copy = docs.download(ctx, chipo, doc.id, "pdf")
    assert copy.filename.endswith(".pdf") and copy.mime == "application/pdf" and copy.data.startswith(b"%PDF")
    same = up.check_upload(ctx, chipo, doc.id, copy.data, "memo.pdf")
    assert same.status == "pending" and same.summary.unchanged
    up.cancel_upload(ctx, chipo, same.upload_id)

    # Chipo edits the PDF (export of her edited copy) and saves it as v2
    edited = text_to_pdf(_chipo_edit(read_text(copy.data, "c.pdf").text))
    r = up.check_upload(ctx, chipo, doc.id, edited, "memo-edited.pdf")
    assert r.status == "pending" and ("$1.2m", "$1.5m") in r.summary.figures
    assert up.confirm_upload(ctx, chipo, r.upload_id, "Updated budget figure") == 2

    bob_copy = docs.download(ctx, bob, doc.id, "pdf")
    other = up.check_upload(ctx, chipo, doc.id, bob_copy.data, "bob.pdf")
    assert other.status == "rejected" and other.message == "Copy issued to another user."
    t = audit.trace(ctx, auditor(ctx), data=bob_copy.data, filename="found.pdf")
    assert t.status == "identified" and t.recipient_name == "Bob" and t.version_number == 2


def test_register_from_pdf(ctx):  # noqa: F811  AC5
    body = "\n\n".join(make_text(80, seed=s, paragraphs=1) for s in range(3))
    info = docs.register_document(ctx, admin(ctx), "PDF report", text_to_pdf(body), "report.pdf")
    assert info.current_number == 1
    docs.publish(ctx, admin(ctx), info.id)
    chipo = sign_up(ctx, "Chipo")
    copy = docs.download(ctx, chipo, info.id, "pdf")
    assert canonicalise(read_text(copy.data, "c.pdf").text) == canonicalise(body)
