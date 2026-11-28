"""Blind decoding with tag check (Ch3 Alg 3.3 lines 4–5): majority vote per byte, then HMAC tag."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from ..config import Settings, settings
from ..errors import InvalidTag
from ..extract import decode_blocks
from ..fingerprint.payload import Payload, parse_payload


@dataclass(frozen=True)
class DecodeResult:
    payload: Payload
    blocks: int        # complete blocks found
    agreeing: int      # blocks whose own tag verified to this payload
    method: str        # "vote" | "block"


def _vote(blocks: list[bytes]) -> bytes:
    return bytes(Counter(b[i] for b in blocks).most_common(1)[0][0] for i in range(len(blocks[0])))


def decode_stream(stream: str, kf: bytes, cfg: Settings | None = None) -> DecodeResult | None:
    cfg = cfg or settings()
    blocks = decode_blocks(stream, cfg.alphabet, cfg.block_symbols)
    if not blocks:
        return None
    valid: Counter[Payload] = Counter()
    for b in blocks:
        try:
            valid[parse_payload(b, kf)] += 1
        except InvalidTag:
            pass
    try:
        voted = parse_payload(_vote(blocks), kf)
        return DecodeResult(voted, len(blocks), valid.get(voted, 0), "vote")
    except InvalidTag:
        pass
    if valid:
        payload, count = valid.most_common(1)[0]
        return DecodeResult(payload, len(blocks), count, "block")
    return None
