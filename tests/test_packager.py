"""SPEC-007: packager and reader."""

import io
import zipfile

import pytest
from docx import Document

from conftest import make_text
from leaktrace.canonical import canonicalise
from leaktrace.errors import UnsupportedFile
from leaktrace.fingerprint.embed import embed
from leaktrace.fingerprint.payload import build_payload
from leaktrace.packager import package, read_text
from leaktrace.packager.docx_io import text_to_docx

KF = b"k" * 32
PAYLOAD = build_payload(1, 10, 20, KF)


def _styled_docx(text: str) -> bytes:
    doc = Document()
    for i, para in enumerate(text.split("\n\n")):
        p = doc.add_paragraph()
        half = len(para) // 2
        r1 = p.add_run(para[:half])
        r1.bold = i % 2 == 0
        r2 = p.add_run(para[half:])
        r2.italic = True
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_txt_round_trip():  # AC1
    text = make_text(200)
    data = package(text, PAYLOAD, "txt")
    assert read_text(data, "copy.txt").text == embed(text, PAYLOAD)


def test_docx_round_trip_and_structure():  # AC1, AC2
    text = make_text(240, seed=4)
    master = _styled_docx(text)
    copy = package(text, PAYLOAD, "docx", master_docx=master)
    assert read_text(copy, "c.docx").text == embed(read_text(master, "m.docx").text, PAYLOAD)
    a, b = Document(io.BytesIO(master)), Document(io.BytesIO(copy))
    assert len(a.paragraphs) == len(b.paragraphs)
    for pa, pb in zip(a.paragraphs, b.paragraphs):
        assert [(r.bold, r.italic) for r in pa.runs] == [(r.bold, r.italic) for r in pb.runs]
        assert [len(r.text) for r in pa.runs] == [len(r.text) for r in pb.runs]


def test_imperceptibility_counts():  # AC3
    text = make_text(300, seed=5)
    copy = read_text(package(text, PAYLOAD, "docx", master_docx=text_to_docx(text)), "c.docx").text
    original = read_text(text_to_docx(text), "o.docx").text
    assert len(copy) == len(original)
    assert canonicalise(copy) == canonicalise(original)


def test_docx_with_macros_rejected():  # AC6
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(text_to_docx(make_text(100))), "r") as src, zipfile.ZipFile(buf, "w") as dst:
        for item in src.infolist():
            dst.writestr(item, src.read(item.filename))
        dst.writestr("word/vbaProject.bin", b"macro")
    with pytest.raises(UnsupportedFile, match="macros"):
        read_text(buf.getvalue(), "m.docx")


def test_size_limit_and_type():  # AC6
    with pytest.raises(UnsupportedFile):
        read_text(b"x" * (3 * 1024 * 1024), "big.txt")
    with pytest.raises(UnsupportedFile):
        read_text(b"hello", "file.exe")


def test_pdf_package_when_available():  # AC5
    pytest.importorskip("pymupdf")
    text = make_text(150)
    data = package(text, PAYLOAD, "pdf")
    assert data.startswith(b"%PDF")
