""".docx reading and in-place fingerprinting that keeps every run's formatting (SPEC-007 AC2).

Text model: paragraphs joined by a blank line; inside a paragraph, w:t text, w:tab -> tab, w:br/w:cr -> newline.
Only w:t text carries spaces, so the k-th ordinary space is the same in the text model and in the file.
"""

from __future__ import annotations

import io
import zipfile

from docx import Document
from docx.oxml.ns import qn

from ..config import Alphabet
from ..errors import AlreadyFingerprinted, InsufficientCapacity, UnsupportedFile
from ..fingerprint.embed import payload_stream

_T, _TAB, _BR, _CR = qn("w:t"), qn("w:tab"), qn("w:br"), qn("w:cr")


def _check_container(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
    except zipfile.BadZipFile:
        raise UnsupportedFile("This .docx file is damaged or isn't a Word document.") from None
    if any(n.lower().endswith("vbaproject.bin") for n in names):
        raise UnsupportedFile("Documents with macros aren't accepted. Save it as a normal .docx and try again.")


def _open(data: bytes):
    _check_container(data)
    try:
        return Document(io.BytesIO(data))
    except Exception:  # python-docx raises several types for malformed packages
        raise UnsupportedFile("This .docx file couldn't be read. Re-save it in Word and try again.") from None


def _paragraph_text(p) -> str:
    parts: list[str] = []
    for el in p._p.iter(_T, _TAB, _BR, _CR):
        if el.tag == _T:
            parts.append(el.text or "")
        elif el.tag == _TAB:
            parts.append("\t")
        else:
            parts.append("\n")
    return "".join(parts)


def read_docx(data: bytes) -> str:
    doc = _open(data)
    return "\n\n".join(_paragraph_text(p) for p in doc.paragraphs)


def text_to_docx(text: str) -> bytes:
    doc = Document()
    for para in text.split("\n\n"):
        p = doc.add_paragraph()
        lines = para.split("\n")
        for i, line in enumerate(lines):
            run = p.add_run(line)
            if i < len(lines) - 1:
                run.add_break()
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def map_docx_spaces(data: bytes, replace) -> bytes:
    """Apply replace(ch, k) to each ordinary space (k = running index) across all w:t text."""
    doc = _open(data)
    k = 0
    for p in doc.paragraphs:
        for t in p._p.iter(_T):
            if not t.text:
                continue
            out = []
            for ch in t.text:
                if ch == " ":
                    out.append(replace(ch, k))
                    k += 1
                else:
                    out.append(ch)
            t.text = "".join(out)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def strip_docx(data: bytes, alphabet: Alphabet) -> bytes:
    """Fingerprint-free master: every alphabet character back to U+0020."""
    doc = _open(data)
    for p in doc.paragraphs:
        for t in p._p.iter(_T):
            if t.text and any(ch in alphabet.chars for ch in t.text):
                t.text = "".join(" " if ch in alphabet.chars else ch for ch in t.text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def fingerprint_docx(data: bytes, payload: bytes, alphabet: Alphabet, min_spaces: int) -> bytes:
    text = read_docx(data)
    if any(ch in alphabet.chars for ch in text):
        raise AlreadyFingerprinted()
    spaces = text.count(" ")
    if spaces < min_spaces:
        raise InsufficientCapacity(spaces, min_spaces)
    stream = payload_stream(payload, alphabet)
    return map_docx_spaces(data, lambda _ch, k: stream[k % len(stream)])
