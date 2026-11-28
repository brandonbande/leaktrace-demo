"""SPEC-001 AC9 / Ch3 A2: known-answer check against the Innamark reference (D-025).

Innamark publishes a cover text and the same text watermarked with the raw bytes b"Hello World!"
(samples/, see fixtures/innamark/NOTICE.md). Our embedder must reproduce that file byte for byte and
our extractor must read the payload back. This checks the alphabet, symbol mapping, digit order,
separator placement and cyclic repetition without running the reference software.
"""

import unicodedata
from pathlib import Path

from leaktrace.config import settings
from leaktrace.extract import decode_blocks, extract
from leaktrace.fingerprint.embed import embed

FIX = Path(__file__).parent / "fixtures" / "innamark"
COVER = (FIX / "lorem_ipsum.txt").read_text(encoding="utf-8")
REFERENCE = (FIX / "lorem_ipsum_watermarked.txt").read_text(encoding="utf-8")
PAYLOAD = b"Hello World!"


def test_embed_matches_reference_byte_for_byte():
    ours = embed(COVER, PAYLOAD, settings().alphabet, min_spaces=0)
    assert ours.encode("utf-8") == REFERENCE.encode("utf-8")


def test_extract_reads_reference_payload():
    cfg = settings()
    blocks = decode_blocks(extract(REFERENCE, cfg.alphabet), cfg.alphabet, block_symbols=4 * len(PAYLOAD))
    assert blocks and all(b == PAYLOAD for b in blocks)


def test_reference_uses_the_chapter3_alphabet():
    used = {f"U+{ord(c):04X}" for c in REFERENCE if unicodedata.category(c) == "Zs"}
    assert used == {"U+2004", "U+2008", "U+2009", "U+202F", "U+205F"}
    assert len(REFERENCE) == len(COVER)
