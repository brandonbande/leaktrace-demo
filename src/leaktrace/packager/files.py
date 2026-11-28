"""M5 packager and file reader (FR3, SPEC-007). Text is UTF-8 without BOM; Unicode spaces are kept."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from ..config import Settings, settings
from ..errors import UnsupportedFile
from ..fingerprint.embed import embed
from . import docx_io

FORMATS = ("txt", "docx", "pdf")


@dataclass(frozen=True)
class ReadResult:
    text: str
    fmt: str
    docx_bytes: bytes | None = None


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def detect_format(filename: str) -> str:
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in ("txt", "docx", "pdf"):
        raise UnsupportedFile("Only .txt and .docx files are accepted.")
    return ext


def read_text(data: bytes, filename: str, cfg: Settings | None = None, *, allow_pdf: bool = False) -> ReadResult:
    cfg = cfg or settings()
    if len(data) > cfg.max_upload_mb * 1024 * 1024:
        raise UnsupportedFile(f"The file is larger than {cfg.max_upload_mb} MB.")
    fmt = detect_format(filename)
    if fmt == "pdf" and not allow_pdf:
        raise UnsupportedFile("Only .txt and .docx files are accepted.")
    if fmt == "txt":
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise UnsupportedFile("This text file isn't UTF-8. Save it as UTF-8 and try again.") from None
        result = ReadResult(text, fmt)
    elif fmt == "docx":
        result = ReadResult(docx_io.read_docx(data), fmt, data)
    else:
        from .pdf_io import read_pdf

        result = ReadResult(read_pdf(data), fmt)
    if len(result.text.split()) > cfg.max_words:
        raise UnsupportedFile(f"The document is longer than {cfg.max_words:,} words.")
    return result


def package(text: str, payload: bytes, fmt: str, *, master_docx: bytes | None = None,
            cfg: Settings | None = None) -> bytes:
    """Build one recipient's fingerprinted copy of a version."""
    cfg = cfg or settings()
    if fmt == "txt":
        return embed(text, payload, cfg.alphabet, cfg.min_spaces).encode("utf-8")
    if fmt == "docx":
        master = master_docx or docx_io.text_to_docx(text)
        return docx_io.fingerprint_docx(master, payload, cfg.alphabet, cfg.min_spaces)
    if fmt == "pdf":
        from .pdf_io import text_to_pdf

        return text_to_pdf(embed(text, payload, cfg.alphabet, cfg.min_spaces))
    raise UnsupportedFile(f"Unknown format: {fmt}")
