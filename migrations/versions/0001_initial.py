"""Initial registry schema (SPEC-005) with append-only guards on change_log.

Revision ID: 0001
Revises:
Create Date: 2026-11-28
"""

from alembic import op

from leaktrace.registry.schema import install_guards, metadata, remove_guards

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    metadata.create_all(bind, checkfirst=True)  # idempotent: safe if the app already created the tables
    install_guards(bind)


def downgrade() -> None:
    bind = op.get_bind()
    remove_guards(bind)
    metadata.drop_all(bind)
