"""Closed-set alignment (Ch3 Alg 3.3 lines 6–10).

The extracted stream is scored against the periodic stream expected for each known recipient, over every
cyclic offset, with a normalised edit-distance similarity (rapidfuzz) that tolerates lost symbols.
Identified only if best >= t1 and (best - second) >= t2; otherwise inconclusive.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable
from dataclasses import dataclass

from rapidfuzz.distance import Levenshtein

from ..config import Settings, settings
from ..fingerprint.embed import payload_stream


@dataclass(frozen=True)
class Candidate:
    key: Hashable
    payload: bytes


@dataclass(frozen=True)
class AlignResult:
    identified: Hashable | None
    best: float
    margin: float
    ranking: tuple[tuple[Hashable, float], ...]


def expected_symbols(payload: bytes, cfg: Settings) -> str:
    stream = payload_stream(payload, cfg.alphabet)
    return "".join(cfg.alphabet.symbol_of(ch) or "?" for ch in stream)


def best_cyclic_score(stream: str, period_symbols: str) -> float:
    n = len(stream)
    period = len(period_symbols)
    reps = period_symbols * (n // period + 3)
    best = 0.0
    for off in range(period):
        window = reps[off : off + n]
        score = Levenshtein.normalized_similarity(stream, window)
        if score > best:
            best = score
            if best == 1.0:
                break
    return best


def align_candidates(stream: str, candidates: Iterable[Candidate], cfg: Settings | None = None) -> AlignResult:
    cfg = cfg or settings()
    candidates = list(candidates)
    stream = stream[: cfg.align_max_symbols]
    if len(stream) < cfg.min_align_symbols or not candidates:
        return AlignResult(None, 0.0, 0.0, ())
    scored = sorted(
        ((c.key, best_cyclic_score(stream, expected_symbols(c.payload, cfg))) for c in candidates),
        key=lambda kv: kv[1],
        reverse=True,
    )
    best = scored[0][1]
    second = scored[1][1] if len(scored) > 1 else 0.0
    margin = best - second
    identified = scored[0][0] if best >= cfg.t1 and margin >= cfg.t2 else None
    return AlignResult(identified, round(best, 4), round(margin, 4), tuple((k, round(s, 4)) for k, s in scored))
