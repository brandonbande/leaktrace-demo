"""Change summary for UC-08 and version comparison for UC-10. Works on canonical text."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

_TOKEN = re.compile(r"\S+|\s+")
_NUMBER = re.compile(
    r"(?:[$€£R]|US\$|ZWL\s?)?\d[\d,]*(?:\.\d+)?\s?(?:%|percent|[kKmMbB]n?\b|million\b|billion\b)?"
    r"|\b\d{1,2}\s(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s\d{4}\b"
    r"|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b"
)


@dataclass
class ChangeSummary:
    words_added: int = 0
    words_deleted: int = 0
    paragraphs_added: int = 0
    paragraphs_deleted: int = 0
    paragraphs_changed: int = 0
    figures: list[tuple[str, str]] = field(default_factory=list)
    html: str = ""

    @property
    def unchanged(self) -> bool:
        return not (self.words_added or self.words_deleted or self.paragraphs_added or self.paragraphs_deleted)

    def counts(self) -> dict:
        return {
            "words_added": self.words_added,
            "words_deleted": self.words_deleted,
            "paragraphs_added": self.paragraphs_added,
            "paragraphs_deleted": self.paragraphs_deleted,
            "paragraphs_changed": self.paragraphs_changed,
            "figures": [f"{a} → {b}" for a, b in self.figures],
        }


def _paragraphs(text: str) -> list[str]:
    return [p for p in text.split("\n\n") if p.strip()]


def _figures(old: str, new: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    a, b = old.split(), new.split()
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "replace":
            continue
        olds = [m.group().strip() for m in _NUMBER.finditer(" ".join(a[i1:i2]))]
        news = [m.group().strip() for m in _NUMBER.finditer(" ".join(b[j1:j2]))]
        out.extend((o.rstrip(".,;:"), n.rstrip(".,;:")) for o, n in zip(olds, news) if o != n)
    return out


def _highlight(old: str, new: str) -> str:
    a, b = _TOKEN.findall(old), _TOKEN.findall(new)
    parts: list[str] = []

    def esc(tokens: list[str]) -> str:
        return html.escape("".join(tokens)).replace("\n", "<br>")

    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            parts.append(esc(b[j1:j2]))
            continue
        if tag in ("delete", "replace") and "".join(a[i1:i2]).strip():
            parts.append(f'<del class="lt-del">{esc(a[i1:i2])}</del>')
        elif tag in ("delete", "replace"):
            parts.append(esc(a[i1:i2]) if tag == "delete" else "")
        if tag in ("insert", "replace") and "".join(b[j1:j2]).strip():
            parts.append(f'<ins class="lt-add">{esc(b[j1:j2])}</ins>')
        elif tag in ("insert", "replace"):
            parts.append(esc(b[j1:j2]))
    return "".join(parts)


def summarise(old: str, new: str) -> ChangeSummary:
    s = ChangeSummary()
    wa, wb = old.split(), new.split()
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes():
        if tag in ("delete", "replace"):
            s.words_deleted += i2 - i1
        if tag in ("insert", "replace"):
            s.words_added += j2 - j1
    pa, pb = _paragraphs(old), _paragraphs(new)
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, pa, pb, autojunk=False).get_opcodes():
        if tag == "delete":
            s.paragraphs_deleted += i2 - i1
        elif tag == "insert":
            s.paragraphs_added += j2 - j1
        elif tag == "replace":
            n_old, n_new = i2 - i1, j2 - j1
            # pair each old paragraph with its most similar new one; unpaired ones are adds/deletes
            changed = _pair_changed(pa[i1:i2], pb[j1:j2])
            s.paragraphs_changed += changed
            s.paragraphs_deleted += n_old - changed
            s.paragraphs_added += n_new - changed
    s.figures = _figures(old, new)
    s.html = _highlight(old, new)
    return s


def _pair_changed(old_ps: list[str], new_ps: list[str]) -> int:
    used: set[int] = set()
    changed = 0
    for op in old_ps:
        best, best_j = 0.0, None
        for j, np_ in enumerate(new_ps):
            if j in used:
                continue
            r = SequenceMatcher(None, op.split(), np_.split(), autojunk=False).ratio()
            if r > best:
                best, best_j = r, j
        if best_j is not None and best >= 0.5:
            used.add(best_j)
            changed += 1
    return changed
