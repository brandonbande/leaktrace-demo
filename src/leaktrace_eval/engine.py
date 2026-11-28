"""Trial engine: runs one attacked leak through ownership + attribution and records raw scores,
so thresholds can be fitted on the tuning split and applied to the held-out split afterwards."""

from __future__ import annotations

import dataclasses
import hashlib
from dataclasses import dataclass, field

from leaktrace.attribution import Candidate, align_candidates, decode_stream
from leaktrace.canonical import canonicalise
from leaktrace.config import Settings
from leaktrace.extract import decode_blocks, extract
from leaktrace.fingerprint.embed import embed
from leaktrace.fingerprint.payload import build_payload
from leaktrace.zerowm import OwnershipFeatures, compute_features, words
from leaktrace.zerowm.verify import f1_accuracy, f2_containment

from .corpus import Doc


def eval_keys(seed: int) -> bytes:
    """Synthetic evaluation key derived from the seed (not a deployment secret)."""
    return hashlib.sha256(f"leaktrace-eval-kf:{seed}".encode()).digest()


@dataclass
class Registered:
    doc: Doc
    doc_id16: int
    features: OwnershipFeatures
    recipients: list[int]
    payloads: dict[int, bytes]
    copies: dict[int, str] = field(default_factory=dict)


def register(doc: Doc, doc_id16: int, n_recipients: int, kf: bytes, cfg: Settings) -> Registered:
    feats = compute_features(doc.text, cfg)
    recips = list(range(1, n_recipients + 1))
    payloads = {i: build_payload(cfg.payload_version, doc_id16, i, kf) for i in recips}
    reg = Registered(doc, doc_id16, feats, recips, payloads)
    reg.copies = {i: embed(doc.text, payloads[i], cfg.alphabet, cfg.min_spaces) for i in recips}
    return reg


@dataclass
class OwnershipScores:
    f3_match: str | None
    f1_true: float
    f1_other: float
    f1_other_id: str | None
    f2_true: float
    f2_other: float
    f2_other_id: str | None


def _profile_from_index(tokens_lower: list[str], positions: dict[str, list[int]], keyword: str | None, tokens):
    if not keyword:
        return ()
    return tuple(
        (len(tokens[i - 1]) if i > 0 else 0, len(tokens[i + 1]) if i + 1 < len(tokens) else 0)
        for i in positions.get(keyword, ())
    )


def ownership_scores(text: str, true_id: str | None, registry: dict[str, OwnershipFeatures],
                     cfg: Settings) -> OwnershipScores:
    canonical = canonicalise(text)
    suspect = compute_features(canonical, cfg, already_canonical=True)
    tokens = words(canonical)
    lower = [t.lower() for t in tokens]
    positions: dict[str, list[int]] = {}
    for i, t in enumerate(lower):
        positions.setdefault(t, []).append(i)
    f3 = next((did for did, f in registry.items() if f.f3 == suspect.f3), None)
    f1 = {}
    f2 = {}
    for did, rec in registry.items():
        if rec.f1_keyword and len(rec.f1_profile) >= cfg.f1_min_occurrences:
            prof = _profile_from_index(lower, positions, rec.f1_keyword, tokens)
            f1[did] = f1_accuracy(prof, rec.f1_profile) if len(prof) >= cfg.f1_min_occurrences else 0.0
        else:
            f1[did] = 0.0
        f2[did] = f2_containment(suspect.f2, rec.f2)

    def split_best(scores):
        true = scores.get(true_id, 0.0) if true_id else 0.0
        others = [(s, d) for d, s in scores.items() if d != true_id]
        s, d = max(others, default=(0.0, None))
        return true, s, d

    t1, o1, d1 = split_best(f1)
    t2, o2, d2 = split_best(f2)
    return OwnershipScores(f3, t1, o1, d1, t2, o2, d2)


@dataclass
class AttributionScores:
    symbols: int
    blocks: int
    tag_index: int | None       # recipient from a verified tag (integrated method)
    blind_index: int | None     # B1: majority-vote decode without tag or closed set
    align_top: int | None
    align_best: float
    align_margin: float


def attribution_scores(text: str, reg: Registered, kf: bytes, cfg: Settings) -> AttributionScores:
    stream = extract(text, cfg.alphabet)
    blocks = decode_blocks(stream, cfg.alphabet, cfg.block_symbols)
    decoded = decode_stream(stream, kf, cfg)
    tag_index = decoded.payload.index16 if decoded and decoded.payload.doc_id16 == reg.doc_id16 else None
    blind = None
    if blocks:
        from collections import Counter

        voted = bytes(Counter(b[i] for b in blocks).most_common(1)[0][0] for i in range(7))
        blind = int.from_bytes(voted[3:5], "big")
    loose = dataclasses.replace(cfg, t1=0.0, t2=0.0)
    res = align_candidates(stream, [Candidate(i, p) for i, p in reg.payloads.items()], loose)
    top = res.ranking[0][0] if res.ranking else None
    return AttributionScores(len(stream), len(blocks), tag_index, blind, top, res.best, res.margin)
