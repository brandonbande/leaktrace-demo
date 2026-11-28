"""M6 whitespace extractor (FR4, Ch3 Alg 3.3 lines 3–4).

The stream is a string over '0'..'3' (data) and 'S' (separator). Ordinary spaces and every character
outside the alphabet are ignored, so spaces an attacker adds don't change it.
"""

from __future__ import annotations

from .config import Alphabet, settings


def extract(text: str, alphabet: Alphabet | None = None) -> str:
    alphabet = alphabet or settings().alphabet
    lookup = {ch: alphabet.symbol_of(ch) for ch in alphabet.chars}
    return "".join(lookup[ch] for ch in text if ch in lookup)


def symbols_to_bytes(symbols: str, msb_first: bool = True) -> bytes:
    out = bytearray()
    for i in range(0, len(symbols) - len(symbols) % 4, 4):
        chunk = [int(c) for c in symbols[i : i + 4]]
        if not msb_first:
            chunk.reverse()
        out.append((chunk[0] << 6) | (chunk[1] << 4) | (chunk[2] << 2) | chunk[3])
    return bytes(out)


def complete_blocks(stream: str, block_symbols: int | None = None) -> list[str]:
    """Separator-delimited segments that hold exactly one full payload.

    The segment before the first separator counts only if it is full length, which is the case for a
    complete document (its stream starts at a block boundary) and is harmless for an excerpt.
    """
    block_symbols = block_symbols or settings().block_symbols
    return [seg for seg in stream.split("S") if len(seg) == block_symbols]


def decode_blocks(stream: str, alphabet: Alphabet | None = None, block_symbols: int | None = None) -> list[bytes]:
    alphabet = alphabet or settings().alphabet
    return [symbols_to_bytes(b, alphabet.msb_first) for b in complete_blocks(stream, block_symbols)]
