"""UC-01 Create account, UC-02 Log in (SPEC-009)."""

from __future__ import annotations

import re

import sqlalchemy as sa
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from ..registry import store
from ..registry.schema import users
from . import ratelimit
from .context import Context
from .permissions import Actor, ServiceError

_HASHER = PasswordHasher()
_DUMMY_HASH = _HASHER.hash("timing-equaliser-not-a-password")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
COMMON_PASSWORDS = frozenset(["password", "password1", "password12", "password123", "password1234", "1234567890", "123456789", "12345678", "qwertyuiop", "qwerty12345", "iloveyou12", "letmein123", "welcome123", "admin12345", "administrator", "abc1234567", "passw0rd123", "1q2w3e4r5t", "football12", "baseball12", "sunshine12", "princess12", "monkey1234", "dragon1234", "trustno123", "changeme12", "zimbabwe123", "harare2026", "password2026", "qwerty123456", "11111111111", "0000000000", "aaaaaaaaaa"])

GENERIC_LOGIN_ERROR = "Email or password is incorrect."


def password_problem(password: str, email: str = "") -> str | None:
    if len(password) < 10:
        return "Use a password of at least 10 characters."
    if password.lower() in COMMON_PASSWORDS or len(set(password)) < 4:
        return "That password is too common. Choose something harder to guess."
    if email and password.lower() == email.lower():
        return "Your password can't be the same as your email."
    return None


def _actor(row) -> Actor:
    return Actor(id=row.id, role=row.role, name=row.name, email=row.email, token_version=row.token_version)


def sign_up(ctx: Context, name: str, email: str, password: str, client_key: str) -> Actor:
    name, email = (name or "").strip(), (email or "").strip().lower()
    if not name or len(name) > 120:
        raise ServiceError("invalid", "Enter your name (up to 120 characters).")
    if not _EMAIL.match(email) or len(email) > 254:
        raise ServiceError("invalid", "Enter a valid email address.")
    problem = password_problem(password, email)
    if problem:
        raise ServiceError("weak_password", problem)
    with ctx.registry.begin() as conn:
        ratelimit.check_and_hit(conn, ctx.cfg, "signup", client_key)
    with ctx.registry.begin() as conn:
        if conn.execute(sa.select(users.c.id).where(users.c.email == email)).first():
            raise ServiceError("email_taken", "An account with this email already exists.")
        try:
            uid = store.create_user(conn, ctx.keys.ko, name=name, email=email,
                                    password_hash=_HASHER.hash(password), role="user")
        except sa.exc.IntegrityError:
            raise ServiceError("email_taken", "An account with this email already exists.") from None
        row = conn.execute(sa.select(users).where(users.c.id == uid)).first()
    return _actor(row)


def log_in(ctx: Context, email: str, password: str) -> Actor:
    email = (email or "").strip().lower()
    with ctx.registry.begin() as conn:
        ratelimit.check(conn, ctx.cfg, "login_failures", email)
        row = conn.execute(sa.select(users).where(users.c.email == email)).first()
    try:
        ok = _HASHER.verify(row.password_hash if row and row.password_hash else _DUMMY_HASH, password or "")
    except (VerificationError, InvalidHashError):
        ok = False
    if not ok or row is None or row.password_hash is None:
        with ctx.registry.begin() as conn:  # committed on its own so the failure counts
            ratelimit.hit(conn, "login_failures", email)
        raise ServiceError("bad_credentials", GENERIC_LOGIN_ERROR)
    with ctx.registry.begin() as conn:
        if _HASHER.check_needs_rehash(row.password_hash):
            conn.execute(users.update().where(users.c.id == row.id).values(password_hash=_HASHER.hash(password)))
        ratelimit.prune(conn)
    return _actor(row)


def resolve_actor(ctx: Context, user_id: str | None, token_version: int | None) -> Actor | None:
    """Re-check the session against the DB on every page run (SPEC-009 AC7)."""
    if not user_id:
        return None
    with ctx.registry.connect() as conn:
        row = conn.execute(sa.select(users).where(users.c.id == user_id)).first()
    if row is None or row.token_version != token_version or row.password_hash is None:
        return None
    return _actor(row)


def end_all_sessions(ctx: Context, user_id: str) -> None:
    with ctx.registry.begin() as conn:
        conn.execute(users.update().where(users.c.id == user_id).values(token_version=users.c.token_version + 1))
