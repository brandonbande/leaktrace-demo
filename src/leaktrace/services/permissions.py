"""One permission table, deny by default (architecture §7). Pages hide controls; this enforces."""

from __future__ import annotations

import functools
from dataclasses import dataclass

ROLES = ("user", "admin", "auditor")

PERMISSIONS: dict[str, frozenset[str]] = {
    "documents.list": frozenset({"user", "admin", "auditor"}),
    "documents.download": frozenset({"user"}),
    "uploads.check": frozenset({"user"}),
    "uploads.confirm": frozenset({"user"}),
    "uploads.cancel": frozenset({"user"}),
    "uploads.mine": frozenset({"user"}),
    "admin.documents": frozenset({"admin"}),
    "admin.register": frozenset({"admin"}),
    "admin.publish": frozenset({"admin"}),
    "admin.reset": frozenset({"admin"}),
    "audit.log": frozenset({"auditor"}),
    "audit.export": frozenset({"auditor"}),
    "audit.versions": frozenset({"auditor"}),
    "audit.compare": frozenset({"auditor"}),
    "audit.trace": frozenset({"auditor"}),
    "audit.verify": frozenset({"auditor"}),
}

GUARDED: dict[str, str] = {}  # function qualname -> permission (filled by @guarded, used by the guard test)


@dataclass(frozen=True)
class Actor:
    id: str
    role: str
    name: str
    email: str
    token_version: int = 0


class ServiceError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class PermissionDenied(ServiceError):
    def __init__(self):
        super().__init__("forbidden", "You don't have access to this.")


class TooManyAttempts(ServiceError):
    def __init__(self, minutes: int):
        super().__init__("rate_limited", f"Too many attempts, try again in {minutes} minutes.")
        self.minutes = minutes


def allowed(actor: Actor | None, permission: str) -> bool:
    return actor is not None and actor.role in PERMISSIONS.get(permission, frozenset())


def guarded(permission: str):
    if permission not in PERMISSIONS:
        raise KeyError(permission)

    def wrap(fn):
        @functools.wraps(fn)
        def inner(ctx, actor, *args, **kwargs):
            if not allowed(actor, permission):
                raise PermissionDenied()
            return fn(ctx, actor, *args, **kwargs)

        GUARDED[f"{fn.__module__}.{fn.__name__}"] = permission
        inner.permission = permission
        return inner

    return wrap
