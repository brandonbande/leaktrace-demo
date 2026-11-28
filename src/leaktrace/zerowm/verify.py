"""M7 ownership cascade (FR6): F3 exact hash, then F1 accuracy rate, then F2 containment."""

from __future__ import annotations

from collections.abc import Hashable, Iterable
from dataclasses import dataclass
from difflib import SequenceMatcher

from ..canonical import canonicalise
from ..config import Settings, settings
from .features import OwnershipFeatures, compute_features, keyword_profile, words


@dataclass(frozen=True)
class OwnershipMatch:
    candidate: Hashable
    feature: str  # "F3" | "F1" | "F2"
    score: float


def f1_accuracy(suspect_profile: tuple, record_profile: tuple) -> float:
    if not suspect_profile or not record_profile:
        return 0.0
    return SequenceMatcher(None, list(suspect_profile), list(record_profile), autojunk=False).ratio()


def f2_containment(suspect: frozenset[int], record: frozenset[int]) -> float:
    if not suspect:
        return 0.0
    return len(suspect & record) / len(suspect)


def verify_ownership(
    text: str,
    candidates: Iterable[tuple[Hashable, OwnershipFeatures]],
    cfg: Settings | None = None,
) -> OwnershipMatch | None:
    cfg = cfg or settings()
    candidates = list(candidates)
    canonical = canonicalise(text)
    suspect = compute_features(canonical, cfg, already_canonical=True)
    for key, rec in candidates:
        if rec.f3 == suspect.f3:
            return OwnershipMatch(key, "F3", 1.0)

    tokens = words(canonical)
    best_f1: OwnershipMatch | None = None
    for key, rec in candidates:
        if not rec.f1_keyword or len(rec.f1_profile) < cfg.f1_min_occurrences:
            continue
        prof = keyword_profile(tokens, rec.f1_keyword)
        if len(prof) < cfg.f1_min_occurrences:
            continue
        score = f1_accuracy(prof, rec.f1_profile)
        if score >= cfg.f1_threshold and (best_f1 is None or score > best_f1.score):
            best_f1 = OwnershipMatch(key, "F1", round(score, 4))
    if best_f1:
        return best_f1

    best_f2: OwnershipMatch | None = None
    for key, rec in candidates:
        score = f2_containment(suspect.f2, rec.f2)
        if score >= cfg.f2_threshold and (best_f2 is None or score > best_f2.score):
            best_f2 = OwnershipMatch(key, "F2", round(score, 4))
    return best_f2
