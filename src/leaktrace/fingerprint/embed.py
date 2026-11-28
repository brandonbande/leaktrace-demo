"""M4 embedder: the base five-space method [5] (Ch3 Alg 3.2, lines 4–7).

Every ordinary space (U+0020) is replaced, in order, by the next symbol of the cyclic stream
separator ‖ payload-symbols, as in the Innamark reference (D-025). Nothing else changes, so the character count is identical (NFR1).
"""

from __future__ import annotations

from ..config import Alphabet, settings
from ..errors import AlreadyFingerprinted, InsufficientCapacity


def payload_symbols(payload: bytes, alphabet: Alphabet) -> list[str]:
    """Four 2-bit symbols per byte, as characters of the data alphabet."""
    shifts = (6, 4, 2, 0) if alphabet.msb_first else (0, 2, 4, 6)
    return [alphabet.data[(byte >> s) & 0b11] for byte in payload for s in shifts]


def payload_stream(payload: bytes, alphabet: Alphabet) -> list[str]:
    return [alphabet.separator, *payload_symbols(payload, alphabet)]


def embed(text: str, payload: bytes, alphabet: Alphabet | None = None, min_spaces: int | None = None) -> str:
    cfg = settings()
    alphabet = alphabet or cfg.alphabet
    min_spaces = cfg.min_spaces if min_spaces is None else min_spaces
    if any(ch in alphabet.chars for ch in text):
        raise AlreadyFingerprinted()
    spaces = text.count(" ")
    if spaces < min_spaces:
        raise InsufficientCapacity(spaces, min_spaces)
    stream = payload_stream(payload, alphabet)
    period = len(stream)
    out: list[str] = []
    k = 0
    for ch in text:
        if ch == " ":
            out.append(stream[k % period])
            k += 1
        else:
            out.append(ch)
    return "".join(out)
