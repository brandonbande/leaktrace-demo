"""Attack suite (Ch3 Table 3.10): copy-paste, insertion, deletion/excerpt, formatting. All seeded."""

from __future__ import annotations

import csv
import random
import re
import unicodedata
from collections.abc import Callable
from pathlib import Path

from leaktrace.canonical import is_space_like

FILLER = ("additional", "revised", "noted", "pending", "approved", "clarified", "general", "further", "current",
          "proposed", "agreed", "relevant", "minor", "important", "related", "specific", "overall", "initial")
_TOKEN = re.compile(r"\S+|\s")


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall(text)


def insertion(text: str, rate: float, rng: random.Random) -> str:
    """Insert random words (typed with ordinary spaces) at random word boundaries."""
    flat = [i for i, ch in enumerate(text) if is_space_like(ch)]
    n = max(1, int(len(text.split()) * rate))
    positions = sorted(rng.sample(flat, min(n, len(flat))), reverse=True)
    out = text
    for pos in positions:
        out = out[: pos + 1] + rng.choice(FILLER) + " " + out[pos + 1 :]
    return out


def deletion(text: str, rate: float, rng: random.Random) -> str:
    """Delete random words together with the space that follows them."""
    toks = _tokens(text)
    word_idx = [i for i, t in enumerate(toks) if not t.isspace()]
    n = max(1, int(len(word_idx) * rate))
    drop = set(rng.sample(word_idx, min(n, len(word_idx))))
    out, skip_space = [], False
    for i, t in enumerate(toks):
        if i in drop:
            skip_space = True
            continue
        if skip_space and t.isspace() and t != "\n":
            skip_space = False
            continue
        skip_space = False
        out.append(t)
    return "".join(out)


def excerpt(text: str, fraction: float, rng: random.Random) -> str:
    """A contiguous partial leak of `fraction` of the characters, cut at word boundaries."""
    n = max(1, int(len(text) * fraction))
    start = rng.randrange(0, max(1, len(text) - n + 1))
    piece = text[start : start + n]
    first = next((i for i, ch in enumerate(piece) if is_space_like(ch) or ch == "\n"), 0)
    last = max((i for i, ch in enumerate(piece) if is_space_like(ch) or ch == "\n"), default=len(piece))
    return piece[first + 1 : last] if fraction < 1 else text


# ---- formatting (scripted equivalents of Ch3's python-docx / LibreOffice operations) ----

def collapse_double_spaces(text: str, _rng=None) -> str:
    return re.sub(r"(?<=\S)( {2,})(?=\S)", " ", text)


def upper_case(text: str, _rng=None) -> str:
    return text.upper()


def reflow(text: str, _rng=None, width: int = 72) -> str:
    """Re-wrap paragraphs: line breaks replace some spaces, as a reflowing editor does."""
    paras = text.split("\n\n")
    out = []
    for p in paras:
        lines, line = [], ""
        for tok in _tokens(p.replace("\n", " ")):
            if len(tok) == 1 and is_space_like(tok) and len(line) >= width:
                lines.append(line)
                line = ""
                continue
            line += tok
        lines.append(line)
        out.append("\n".join(lines))
    return "\n\n".join(out)


def docx_resave(text: str, _rng=None) -> str:
    from leaktrace.packager.docx_io import read_docx, text_to_docx

    return read_docx(text_to_docx(text))


FORMATTING: dict[str, Callable] = {
    "collapse_double_spaces": collapse_double_spaces,
    "case_change": upper_case,
    "reflow": reflow,
    "docx_resave": docx_resave,
}


# ---- copy-paste channel profiles ----

def channel_profiles(survival_csv: Path | None) -> dict[str, dict[str, bool]]:
    """Which alphabet spaces survive each channel. Measured rows from SPEC-002 plus two fixed references."""
    profiles: dict[str, dict[str, bool]] = {"lossless_paste": {}, "nfkc_normalise": {"*": False}}
    if survival_csv and survival_csv.exists():
        with survival_csv.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("status") != "measured":  # "not yet run" placeholders carry no data
                    continue
                prof = {k.split("U+")[1]: float(v) >= 0.99 for k, v in row.items()
                        if k.startswith("survival_U+") and v not in ("", None)}
                profiles[f"channel:{row['channel']}"] = prof
    return profiles


def copy_paste(text: str, profile: dict[str, bool], _rng=None) -> str:
    if profile.get("*") is False:
        return unicodedata.normalize("NFKC", text)
    lost = {chr(int(cp, 16)) for cp, kept in profile.items() if not kept and cp != "*"}
    return "".join(" " if ch in lost else ch for ch in text) if lost else text

