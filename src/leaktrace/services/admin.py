"""UC-13 Reset demo and first-run seeding (SPEC-015)."""

from __future__ import annotations

import tomllib
from pathlib import Path

import sqlalchemy as sa
from argon2 import PasswordHasher

from ..config import ROOT
from ..registry import store
from ..registry.chain import append_event
from ..registry.schema import DATA_TABLES, install_guards, remove_guards, users, versions
from .context import Context
from .permissions import Actor, ServiceError, guarded

SEED_FILE = ROOT / "config" / "seed.toml"
CONFIRM_WORD = "RESET"


def _load_seed() -> dict:
    return tomllib.loads(SEED_FILE.read_text(encoding="utf-8"))


def _seed(conn, ctx: Context, event: str, actor_id: str | None, reset_by: str | None = None) -> None:
    """Seed accounts and the demo document, then write one genesis entry describing them."""
    seed = _load_seed()
    hasher = PasswordHasher()
    ids = {}
    for acc in seed["accounts"]:
        role = acc["role"]
        ids[role] = store.create_user(conn, ctx.keys.ko, name=acc["name"], email=ctx.seed_emails[role],
                                      password_hash=hasher.hash(ctx.seed_passwords[role]), role=role, log=False)
    doc = seed["document"]
    text = (SEED_FILE.parent / doc["file"]).read_text(encoding="utf-8")
    nv = store.register_document(conn, ctx.keys.ko, ctx.cfg, title=doc["title"], text=text, master_docx=None,
                                 actor_id=ids["admin"], log=False, published=bool(doc.get("published", True)))
    v = store.get_version(conn, nv.version_id)
    seq = append_event(conn, ctx.keys.ko, event, actor_id=actor_id or ids["admin"], document_id=nv.document_id,
                       subject={"accounts": {r: i for r, i in ids.items()}, "document_id": nv.document_id,
                                "version_id": nv.version_id, "number": 1, "doc_id16": nv.doc_id16,
                                "content_sha256": v["features"]["f3"], "published": bool(doc.get("published", True)),
                                **({"reset_by": reset_by} if reset_by else {})})
    conn.execute(versions.update().where(versions.c.id == nv.version_id).values(ownership_seq=seq))


def ensure_seeded(ctx: Context) -> bool:
    """First run on an empty database: seed once. Returns True if it seeded."""
    with ctx.registry.begin() as conn:
        if conn.execute(sa.select(sa.func.count()).select_from(users)).scalar():
            return False
        _seed(conn, ctx, "demo_seeded", None)
    return True


@guarded("admin.reset")
def reset_demo(ctx: Context, actor: Actor, confirmation: str) -> None:
    if (confirmation or "").strip() != CONFIRM_WORD:
        raise ServiceError("not_confirmed", f'Type {CONFIRM_WORD} to confirm. Nothing was changed.')
    with ctx.registry.begin() as conn:
        remove_guards(conn)
        for table in DATA_TABLES:
            conn.execute(table.delete())
        install_guards(conn)
        _seed(conn, ctx, "demo_reset", None, reset_by=actor.email)


def seed_path() -> Path:
    return SEED_FILE
