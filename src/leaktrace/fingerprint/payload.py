"""M4 keyed payload (BRD §2.2, Ch3): version(1) ‖ docID16(2) ‖ index16(2) ‖ tag(2).

tag = first two bytes of HMAC-SHA256(Kf, version ‖ docID16 ‖ index16).
"""

from __future__ import annotations

import hashlib
import hmac
import struct
from dataclasses import dataclass

from ..errors import InvalidTag


@dataclass(frozen=True)
class Payload:
    version: int
    doc_id16: int
    index16: int


def _tag(kf: bytes, body: bytes) -> bytes:
    return hmac.new(kf, body, hashlib.sha256).digest()[:2]


def build_payload(version: int, doc_id16: int, index16: int, kf: bytes) -> bytes:
    if not (0 <= version <= 0xFF and 0 <= doc_id16 <= 0xFFFF and 0 <= index16 <= 0xFFFF):
        raise ValueError("payload field out of range")
    body = struct.pack(">BHH", version, doc_id16, index16)
    return body + _tag(kf, body)


def parse_payload(data: bytes, kf: bytes) -> Payload:
    if len(data) != 7:
        raise InvalidTag()
    body, tag = data[:5], data[5:]
    if not hmac.compare_digest(_tag(kf, body), tag):
        raise InvalidTag()
    version, doc_id16, index16 = struct.unpack(">BHH", body)
    return Payload(version, doc_id16, index16)
