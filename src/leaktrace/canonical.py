"""M1 canonicaliser (BRD §2.2, D-017).

NFC -> every space-like character (Unicode Zs, incl. NBSP and the fingerprint alphabet, plus tab) to U+0020
-> collapse runs of U+0020 -> line endings to \\n -> trim each line -> 3+ newlines to 2 -> trim the text.
Zero-width (Cf) characters are not whitespace and are kept.
"""

from __future__ import annotations

import re
import unicodedata

_LINE_BREAKS = re.compile(r"\r\n|\r| | |\x0b|\x0c|\x85")
_SPACE_RUN = re.compile(r" {2,}")
_MANY_NEWLINES = re.compile(r"\n{3,}")


def is_space_like(ch: str) -> bool:
    return ch == "\t" or unicodedata.category(ch) == "Zs"


def to_ordinary_spaces(text: str) -> str:
    """Map every space-like character to U+0020 without collapsing anything (fingerprint strip)."""
    return "".join(" " if is_space_like(ch) else ch for ch in text)


def canonicalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = _LINE_BREAKS.sub("\n", text)
    text = to_ordinary_spaces(text)
    text = _SPACE_RUN.sub(" ", text)
    text = "\n".join(line.strip(" ") for line in text.split("\n"))
    text = _MANY_NEWLINES.sub("\n\n", text)
    return text.strip()


def ordinary_space_count(text: str) -> int:
    return text.count(" ")
