"""PDF output for the research CLI (BRD M5). Whether the spaces survive is measured by SPEC-002, not assumed.

Needs PyMuPDF (`pip install -e .[pdf]`) and a TrueType font that has the five alphabet glyphs.
"""

from __future__ import annotations

import os
from pathlib import Path

from ..errors import UnsupportedFile

_FONT_CANDIDATES = [
    os.environ.get("LEAKTRACE_PDF_FONT", ""),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
]


def _fitz():
    try:
        import pymupdf as fitz  # type: ignore
    except ImportError:
        try:
            import fitz  # type: ignore
        except ImportError:
            raise UnsupportedFile("PDF support needs PyMuPDF: pip install -e '.[pdf]'") from None
    return fitz


def _font() -> str:
    for c in _FONT_CANDIDATES:
        if c and Path(c).is_file():
            return c
    raise UnsupportedFile("No TrueType font found for PDF output. Set LEAKTRACE_PDF_FONT to a .ttf path.")


def text_to_pdf(text: str) -> bytes:
    fitz = _fitz()
    font = _font()
    doc = fitz.open()
    margin, fontsize = 56, 11
    width, height = fitz.paper_size("a4")
    remaining = text
    while remaining:
        page = doc.new_page(width=width, height=height)
        page.insert_font(fontname="lt", fontfile=font)
        rect = fitz.Rect(margin, margin, width - margin, height - margin)
        # insert_textbox returns <0 if text overflows; fit paragraph by paragraph
        paras = remaining.split("\n")
        placed = 0
        for i in range(len(paras), 0, -1):
            chunk = "\n".join(paras[:i])
            shape = page.new_shape()
            if shape.insert_textbox(rect, chunk, fontname="lt", fontfile=font, fontsize=fontsize) >= 0:
                shape.commit()
                placed = i
                break
        if placed == 0:
            raise UnsupportedFile("A paragraph is too long to fit on one PDF page.")
        remaining = "\n".join(paras[placed:])
    out = doc.tobytes()
    doc.close()
    return out


def read_pdf(data: bytes) -> str:
    fitz = _fitz()
    doc = fitz.open(stream=data, filetype="pdf")
    try:
        return "\n".join(page.get_text("text", flags=0) for page in doc)
    finally:
        doc.close()
