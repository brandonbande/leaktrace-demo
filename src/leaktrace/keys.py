"""Ko (owner signing key) and Kf (fingerprint MAC key) — NFR4. Read from env or Streamlit secrets only.

Keys are base64 strings of at least 32 random bytes. Placeholders and short keys are refused.
"""

from __future__ import annotations

import base64
import binascii
import os
from collections.abc import Mapping
from dataclasses import dataclass

from .errors import ConfigError

PLACEHOLDERS = {"", "change-me", "changeme", "placeholder", "secret"}


@dataclass(frozen=True)
class Keys:
    ko: bytes
    kf: bytes

    def __repr__(self) -> str:  # never print key material
        return "Keys(<hidden>)"


def _decode(name: str, value: str | None) -> bytes:
    if value is None or value.strip().lower() in PLACEHOLDERS:
        raise ConfigError(f"{name} is not set. Generate one and put it in the environment or Streamlit secrets.")
    try:
        raw = base64.b64decode(value.strip(), validate=True)
    except (binascii.Error, ValueError):
        raise ConfigError(f"{name} must be base64 (32+ random bytes).") from None
    if len(raw) < 32:
        raise ConfigError(f"{name} is too short: use at least 32 random bytes.")
    return raw


def load_keys(source: Mapping[str, str] | None = None) -> Keys:
    src = source if source is not None else os.environ
    ko = _decode("LEAKTRACE_KO", src.get("LEAKTRACE_KO"))
    kf = _decode("LEAKTRACE_KF", src.get("LEAKTRACE_KF"))
    if ko == kf:
        raise ConfigError("LEAKTRACE_KO and LEAKTRACE_KF must be different keys.")
    return Keys(ko=ko, kf=kf)
