"""PDF copies and PDF reading (BRD M5, SPEC-017, D-026).

The fingerprint spaces are ordinary characters in the PDF (distinct glyphs, ToUnicode intact). Two things keep them:
- Writing: our own line layout breaks lines at any space-like character and keeps that character at the line end,
  so no symbol is dropped and no word is split.
- Reading: MuPDF with TEXT_PRESERVE_WHITESPACE (flags=0 turns every space into U+0020), then the text model
  (paragraphs `\\n\\n`, manual breaks `\\n`) is rebuilt from line geometry.

Needs PyMuPDF and a TrueType font with the five alphabet glyphs (DejaVu Sans; `LEAKTRACE_PDF_FONT` overrides).
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from ..errors import UnsupportedFile

_FONT_CANDIDATES = [
    os.environ.get("LEAKTRACE_PDF_FONT", ""),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
    "C:/Windows/Fonts/DejaVuSans.ttf",
    "/Library/Fonts/DejaVuSans.ttf",
]
_SEP = re.compile(r"([^\S\n]+)")  # runs of horizontal whitespace, incl. every Unicode space

FONT_SIZE = 11.0
LINE_PITCH = 1.4  # × font size
PARA_GAP = 0.8  # extra line pitches between paragraphs
PARA_BREAK = 1.75  # reader: baseline step above this × font size (and no trailing space) = new paragraph
MARGIN = 56.0


def _fitz():
    try:
        import pymupdf as fitz  # type: ignore
    except ImportError:
        try:
            import fitz  # type: ignore
        except ImportError:
            raise UnsupportedFile("PDF support isn't installed on this server. Use .docx or .txt.") from None
    return fitz


@lru_cache(maxsize=1)
def _font_path() -> str:
    fitz = _fitz()
    for c in _FONT_CANDIDATES:
        if c and Path(c).is_file():
            font = fitz.Font(fontfile=c)
            if all(font.has_glyph(cp) for cp in (0x2004, 0x2008, 0x2009, 0x202F, 0x205F)):
                return c
    raise UnsupportedFile("PDF copies can't be made on this server (no suitable font). Use .docx or .txt.")


def _wrap(line: str, measure, width: float) -> list[str]:
    """Greedy wrap at any whitespace; each wrapped line keeps its trailing space character."""
    parts = _SEP.split(line)
    out: list[str] = []
    cur = ""
    for i in range(0, len(parts), 2):
        word, sep = parts[i], parts[i + 1] if i + 1 < len(parts) else ""
        if cur and measure(cur + word) > width:
            out.append(cur)
            cur = ""
        cand = cur + word
        while len(cand) > 1 and measure(cand) > width:  # a single word wider than the line: hard split
            k = len(cand) - 1
            while k > 1 and measure(cand[:k]) > width:
                k -= 1
            out.append(cand[:k])
            cand = cand[k:]
        cur = cand + sep
    out.append(cur)
    return out


def _positions(page_lines: list[tuple[str, str]]) -> list[tuple[float, str]]:
    pitch, y, out = FONT_SIZE * LINE_PITCH, MARGIN + FONT_SIZE, []
    for i, (kind, line) in enumerate(page_lines):
        if i and kind == "para":
            y += pitch * PARA_GAP
        out.append((y, line))
        y += pitch
    return out


def _paginate(lines: list[tuple[str, str]], height: float) -> list[list[tuple[str, str]]]:
    """Fill pages; a page never starts with a manual-break line when that can be avoided, because the
    reader reads a page break without a trailing space as a paragraph break."""
    pages: list[list[tuple[str, str]]] = []
    cur: list[tuple[str, str]] = []
    for item in lines:
        if cur and _positions(cur + [item])[-1][0] > height - MARGIN:
            k = len(cur)
            if item[0] == "manual":
                k = next((j for j in range(len(cur) - 1, 0, -1) if cur[j][0] != "manual"), len(cur))
            pages.append(cur[:k])
            cur = cur[k:]
        cur.append(item)
    if cur:
        pages.append(cur)
    return pages


def text_to_pdf(text: str) -> bytes:
    """A4 PDF of the (fingerprinted) text, one block per paragraph, fonts subset."""
    fitz = _fitz()
    fontfile = _font_path()
    measure_font = fitz.Font(fontfile=fontfile)

    def measure(s: str) -> float:
        return measure_font.text_length(s, fontsize=FONT_SIZE)

    width, height = fitz.paper_size("a4")
    lines: list[tuple[str, str]] = []  # (how this line joins the previous one: para | manual | wrap, text)
    for para in text.split("\n\n"):
        for mi, manual in enumerate(para.split("\n")):
            for wi, line in enumerate(_wrap(manual, measure, width - 2 * MARGIN)):
                lines.append(("wrap" if wi else "manual" if mi else "para", line))
    doc = fitz.open()
    for page_lines in _paginate(lines, height):
        page = doc.new_page(width=width, height=height)
        page.insert_font(fontname="lt", fontfile=fontfile)
        for y, line in _positions(page_lines):
            if line:
                page.insert_text((MARGIN, y), line, fontname="lt", fontsize=FONT_SIZE)
    if doc.page_count == 0:
        doc.new_page(width=width, height=height)
    doc.subset_fonts()
    out = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return out


def _ends_space(s: str) -> bool:
    return bool(s) and s[-1].isspace()


def read_pdf(data: bytes, max_pages: int = 200) -> str:
    """Text of a PDF with every Unicode space kept; paragraphs `\\n\\n`, manual line breaks `\\n`."""
    fitz = _fitz()
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception:  # noqa: BLE001  any MuPDF failure on an untrusted file → plain message
        raise UnsupportedFile("This file isn't a readable PDF.") from None
    try:
        if doc.needs_pass:
            raise UnsupportedFile("This PDF is password-protected. Remove the password and try again.")
        if doc.page_count > max_pages:
            raise UnsupportedFile(f"The PDF has more than {max_pages} pages.")
        flags = fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_MEDIABOX_CLIP
        out: list[str] = []
        prev_text, prev_base, prev_size = "", 0.0, 0.0
        for page in doc:
            new_page = True
            for block in page.get_text("dict", flags=flags)["blocks"]:
                if block.get("type", 0) != 0:
                    continue
                for line in block["lines"]:
                    spans = [s for s in line["spans"] if s["text"]]
                    if not spans:
                        continue
                    text = "".join(s["text"] for s in spans)
                    if not text.strip():  # a lone space at a line end: part of the previous line
                        if out:
                            out.append(text)
                            prev_text += text
                        continue
                    base, size = spans[0]["origin"][1], max(s["size"] for s in spans)
                    if out:
                        step = base - prev_base
                        if _ends_space(prev_text):
                            sep = ""
                        elif new_page or step < -0.5 * size or step > PARA_BREAK * max(size, prev_size):
                            sep = "\n\n"
                        elif abs(step) <= 0.5 * size:
                            sep = " "  # same visual line split into two lines by the producer
                        else:
                            sep = "\n"
                        out.append(sep)
                    out.append(text)
                    prev_text, prev_base, prev_size, new_page = text, base, size, False
    except UnsupportedFile:
        raise
    except Exception:  # noqa: BLE001
        raise UnsupportedFile("This file isn't a readable PDF.") from None
    finally:
        doc.close()
    text = "".join(out)
    if not text.strip():
        raise UnsupportedFile("This PDF has no selectable text (it may be a scan). Upload a .docx, .txt or text PDF.")
    return text
