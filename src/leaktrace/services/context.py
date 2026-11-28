from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from ..config import Settings, settings
from ..errors import ConfigError
from ..keys import PLACEHOLDERS, Keys, load_keys
from ..registry import Registry, connect


@dataclass
class Context:
    registry: Registry
    keys: Keys
    cfg: Settings
    seed_passwords: dict[str, str] = field(default_factory=dict)  # role -> password
    seed_emails: dict[str, str] = field(default_factory=dict)


def _secret(src: Mapping[str, str], name: str) -> str:
    value = src.get(name)
    if value is None or str(value).strip().lower() in PLACEHOLDERS:
        raise ConfigError(f"{name} is not set.")
    return str(value)


def build_context(src: Mapping[str, str], *, create_schema: bool = False) -> Context:
    """Validate every secret before anything runs (SPEC-016 AC2)."""
    keys = load_keys(src)
    url = _secret(src, "DATABASE_URL")
    passwords = {"admin": _secret(src, "SEED_ADMIN_PASSWORD"), "auditor": _secret(src, "SEED_AUDITOR_PASSWORD")}
    for role, pw in passwords.items():
        if len(pw) < 10:
            raise ConfigError(f"SEED_{role.upper()}_PASSWORD must be at least 10 characters.")
    emails = {"admin": src.get("SEED_ADMIN_EMAIL", "admin@example.com"),
              "auditor": src.get("SEED_AUDITOR_EMAIL", "auditor@example.com")}
    pool = int(src.get("DB_POOL_SIZE", 2))
    overflow = int(src.get("DB_MAX_OVERFLOW", 3))
    registry = connect(url, create=create_schema, pool_size=pool, max_overflow=overflow)
    return Context(registry, keys, settings(), passwords, emails)
