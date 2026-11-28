"""Loads config/leaktrace.toml into typed settings. One file holds every parameter (NFR5)."""

from __future__ import annotations

import hashlib
import os
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "config" / "leaktrace.toml"


@dataclass(frozen=True)
class Alphabet:
    data: tuple[str, str, str, str]
    separator: str
    msb_first: bool = True

    @property
    def chars(self) -> frozenset[str]:
        return frozenset((*self.data, self.separator))

    def symbol_of(self, ch: str) -> str | None:
        """Map a character to its stream symbol: '0'..'3' for data, 'S' for separator."""
        if ch == self.separator:
            return "S"
        try:
            return str(self.data.index(ch))
        except ValueError:
            return None


@dataclass(frozen=True)
class Settings:
    alphabet: Alphabet
    min_spaces: int
    payload_version: int
    keyword_min_len: int
    shingle_size: int
    winnow_window: int
    f1_threshold: float
    f2_threshold: float
    f1_min_occurrences: int
    stopwords: frozenset[str]
    t1: float
    t2: float
    align_max_symbols: int
    min_align_symbols: int
    max_upload_mb: int
    max_words: int
    max_pdf_pages: int
    pending_upload_minutes: int
    page_size: int
    rate_limits: dict[str, tuple[int, int]]
    master_seed: int
    source_hash: str

    PAYLOAD_BYTES = 7

    @property
    def block_symbols(self) -> int:
        return self.PAYLOAD_BYTES * 4

    @property
    def period(self) -> int:
        return self.block_symbols + 1


def _char(code: str) -> str:
    return chr(int(code, 16))


def load_settings(path: str | Path | None = None, overrides: dict | None = None) -> Settings:
    path = Path(path or os.environ.get("LEAKTRACE_CONFIG") or DEFAULT_CONFIG)
    raw_bytes = path.read_bytes()
    raw = tomllib.loads(raw_bytes.decode("utf-8"))
    for section, values in (overrides or {}).items():
        raw.setdefault(section, {}).update(values)
    a = raw["alphabet"]
    data = tuple(_char(c) for c in a["data"])
    if len(data) != 4 or len(set(data)) != 4:
        raise ValueError("alphabet.data must list four distinct code points")
    alphabet = Alphabet(data=data, separator=_char(a["separator"]), msb_first=a.get("bit_order") != "lsb_first")
    if alphabet.separator in data or " " in alphabet.chars:
        raise ValueError("alphabet separator must differ from data symbols and from U+0020")
    z, t, lim = raw["zerowm"], raw["attribution"], raw["limits"]
    return Settings(
        alphabet=alphabet,
        min_spaces=int(raw["capacity"]["min_spaces"]),
        payload_version=int(raw["payload"]["version"]),
        keyword_min_len=int(z["keyword_min_len"]),
        shingle_size=int(z["shingle_size"]),
        winnow_window=int(z["winnow_window"]),
        f1_threshold=float(z["f1_threshold"]),
        f2_threshold=float(z["f2_threshold"]),
        f1_min_occurrences=int(z["f1_min_occurrences"]),
        stopwords=frozenset(w.lower() for w in z["stopwords"]),
        t1=float(t["t1"]),
        t2=float(t["t2"]),
        align_max_symbols=int(t["align_max_symbols"]),
        min_align_symbols=int(t["min_align_symbols"]),
        max_upload_mb=int(lim["max_upload_mb"]),
        max_words=int(lim["max_words"]),
        max_pdf_pages=int(lim.get("max_pdf_pages", 200)),
        pending_upload_minutes=int(lim["pending_upload_minutes"]),
        page_size=int(lim["page_size"]),
        rate_limits={k: (int(v[0]), int(v[1])) for k, v in raw.get("rate_limits", {}).items()},
        master_seed=int(raw["seeds"]["master"]),
        source_hash=hashlib.sha256(raw_bytes + repr(sorted((overrides or {}).items())).encode()).hexdigest()[:12],
    )


@lru_cache(maxsize=1)
def settings() -> Settings:
    return load_settings()
