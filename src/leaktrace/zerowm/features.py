"""M2 zero-watermark features (Ch3 zero-watermark layer, Alg 3.1). Computed only on canonical text.

F3 = SHA-256 of the canonical text (exact integrity).
F1 = keyword feature after Jalil et al. [14]: for the most frequent keyword, the (previous word length,
     next word length) pair at each occurrence. Fragile; localises tampering.
F2 = winnowed hashes of n-word shingles. Tolerates edits and matches excerpts by containment.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field

from ..canonical import canonicalise
from ..config import Settings, settings

_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")


def words(text: str) -> list[str]:
    return _WORD.findall(text)


@dataclass(frozen=True)
class OwnershipFeatures:
    f3: str
    f1_keyword: str | None
    f1_profile: tuple[tuple[int, int], ...]
    f2: frozenset[int] = field(default_factory=frozenset)

    def to_json(self) -> dict:
        return {
            "f3": self.f3,
            "f1": {"keyword": self.f1_keyword, "profile": [list(p) for p in self.f1_profile]},
            "f2": sorted(self.f2),
        }

    @classmethod
    def from_json(cls, data: dict) -> OwnershipFeatures:
        return cls(
            f3=data["f3"],
            f1_keyword=data["f1"]["keyword"],
            f1_profile=tuple((int(a), int(b)) for a, b in data["f1"]["profile"]),
            f2=frozenset(int(h) for h in data["f2"]),
        )


def f3_hash(canonical: str) -> str:
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def choose_keyword(tokens: list[str], cfg: Settings) -> str | None:
    counts = Counter(
        t.lower() for t in tokens if len(t) >= cfg.keyword_min_len and t.isalpha() and t.lower() not in cfg.stopwords
    )
    if not counts:
        return None
    best = max(counts.values())
    return min(w for w, c in counts.items() if c == best)  # deterministic tie-break


def keyword_profile(tokens: list[str], keyword: str | None) -> tuple[tuple[int, int], ...]:
    if not keyword:
        return ()
    out = []
    for i, tok in enumerate(tokens):
        if tok.lower() == keyword:
            prev_len = len(tokens[i - 1]) if i > 0 else 0
            next_len = len(tokens[i + 1]) if i + 1 < len(tokens) else 0
            out.append((prev_len, next_len))
    return tuple(out)


def _shingle_hash(shingle: tuple[str, ...]) -> int:
    digest = hashlib.sha256(" ".join(shingle).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") >> 1  # fits a signed 64-bit column


def winnowed_shingles(tokens: list[str], n: int, window: int) -> frozenset[int]:
    lowered = [t.lower() for t in tokens]
    hashes = [_shingle_hash(tuple(lowered[i : i + n])) for i in range(len(lowered) - n + 1)]
    if not hashes:
        return frozenset()
    if len(hashes) <= window:
        return frozenset([min(hashes)])
    picked = set()
    for i in range(len(hashes) - window + 1):
        win = hashes[i : i + window]
        m = min(win)
        picked.add(m)
    return frozenset(picked)


def compute_features(text: str, cfg: Settings | None = None, *, already_canonical: bool = False) -> OwnershipFeatures:
    cfg = cfg or settings()
    canonical = text if already_canonical else canonicalise(text)
    tokens = words(canonical)
    keyword = choose_keyword(tokens, cfg)
    return OwnershipFeatures(
        f3=f3_hash(canonical),
        f1_keyword=keyword,
        f1_profile=keyword_profile(tokens, keyword),
        f2=winnowed_shingles(tokens, cfg.shingle_size, cfg.winnow_window),
    )
