"""M3 registry schema (architecture §4). One SQLAlchemy Core schema for SQLite and Postgres (D-008).

Timestamps are ISO-8601 UTC strings ("...Z"): identical on both dialects and safe to hash.
"""

from __future__ import annotations

import sqlalchemy as sa

metadata = sa.MetaData()

users = sa.Table(
    "users", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("name", sa.String(120), nullable=False),
    sa.Column("email", sa.String(254), nullable=False, unique=True),
    sa.Column("password_hash", sa.String(255)),          # null for CLI-only fictional recipients
    sa.Column("role", sa.String(16), nullable=False),     # user | admin | auditor
    sa.Column("token_version", sa.Integer, nullable=False, server_default="0"),
    sa.Column("created_at", sa.String(32), nullable=False),
)

recipients = sa.Table(
    "recipients", metadata,
    sa.Column("index16", sa.Integer, primary_key=True, autoincrement=False),
    sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False, unique=True),
)

documents = sa.Table(
    "documents", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("title", sa.String(200), nullable=False),
    sa.Column("published", sa.Boolean, nullable=False, server_default=sa.false()),
    sa.Column("current_version_id", sa.String(36)),
    sa.Column("created_at", sa.String(32), nullable=False),
)

versions = sa.Table(
    "versions", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("document_id", sa.String(36), sa.ForeignKey("documents.id"), nullable=False),
    sa.Column("number", sa.Integer, nullable=False),
    sa.Column("doc_id16", sa.Integer, nullable=False, unique=True),
    sa.Column("canonical_text", sa.Text, nullable=False),
    sa.Column("master_docx", sa.LargeBinary),             # fingerprint-free .docx master, if any
    sa.Column("features", sa.JSON, nullable=False),       # {"f3", "f1", "f2"}
    sa.Column("base_version_id", sa.String(36)),
    sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
    sa.Column("note", sa.Text),
    sa.Column("ownership_seq", sa.Integer),               # change_log entry anchoring this record
    sa.Column("created_at", sa.String(32), nullable=False),
    sa.UniqueConstraint("document_id", "number", name="uq_versions_doc_number"),
)

downloads = sa.Table(
    "downloads", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("version_id", sa.String(36), sa.ForeignKey("versions.id"), nullable=False),
    sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
    sa.Column("format", sa.String(8), nullable=False),
    sa.Column("copy_sha256", sa.String(64), nullable=False),
    sa.Column("at", sa.String(32), nullable=False),
    sa.Index("ix_downloads_version", "version_id"),
    sa.Index("ix_downloads_user", "user_id"),
)

uploads = sa.Table(
    "uploads", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("document_id", sa.String(36), sa.ForeignKey("documents.id"), nullable=False),
    sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
    sa.Column("status", sa.String(16), nullable=False),   # pending | accepted | rejected | cancelled | expired
    sa.Column("reason", sa.Text),
    sa.Column("flagged", sa.Boolean, nullable=False, server_default=sa.false()),
    sa.Column("check_results", sa.JSON, nullable=False),
    sa.Column("base_version_id", sa.String(36)),
    sa.Column("current_version_id", sa.String(36)),
    sa.Column("new_version_id", sa.String(36)),
    sa.Column("counts", sa.JSON),
    sa.Column("note", sa.Text),
    sa.Column("canonical_text", sa.Text),                 # held only while pending
    sa.Column("upload_docx", sa.LargeBinary),             # held only while pending
    sa.Column("at", sa.String(32), nullable=False),
    sa.Index("ix_uploads_user_at", "user_id", "at"),
)

trace_cases = sa.Table(
    "trace_cases", metadata,
    sa.Column("id", sa.String(36), primary_key=True),
    sa.Column("auditor_id", sa.String(36), sa.ForeignKey("users.id")),
    sa.Column("input_sha256", sa.String(64), nullable=False),
    sa.Column("matched_version_id", sa.String(36)),
    sa.Column("ownership_feature", sa.String(4)),
    sa.Column("ownership_score", sa.Float),
    sa.Column("status", sa.String(16), nullable=False),   # identified | inconclusive | not_owned
    sa.Column("recipient_index", sa.Integer),
    sa.Column("evidence", sa.JSON, nullable=False),
    sa.Column("at", sa.String(32), nullable=False),
)

change_log = sa.Table(
    "change_log", metadata,
    sa.Column("seq", sa.Integer, primary_key=True, autoincrement=False),
    sa.Column("at", sa.String(32), nullable=False),
    sa.Column("event_type", sa.String(32), nullable=False),
    sa.Column("actor_id", sa.String(36)),
    sa.Column("document_id", sa.String(36)),
    sa.Column("subject", sa.Text, nullable=False),        # canonical JSON
    sa.Column("prev_hash", sa.String(64), nullable=False),
    sa.Column("record_hash", sa.String(64), nullable=False),
    sa.Column("signature", sa.String(64), nullable=False),
    sa.Index("ix_change_log_at", "at"),
    sa.Index("ix_change_log_document", "document_id"),
)

rate_events = sa.Table(
    "rate_events", metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
    sa.Column("key", sa.String(200), nullable=False),
    sa.Column("at", sa.String(32), nullable=False),
    sa.Index("ix_rate_events_key_at", "key", "at"),
)

DATA_TABLES = [rate_events, trace_cases, uploads, downloads, change_log, versions, documents, recipients, users]

_SQLITE_GUARDS = [
    "CREATE TRIGGER IF NOT EXISTS change_log_no_update BEFORE UPDATE ON change_log "
    "BEGIN SELECT RAISE(ABORT, 'change_log is append-only'); END",
    "CREATE TRIGGER IF NOT EXISTS change_log_no_delete BEFORE DELETE ON change_log "
    "BEGIN SELECT RAISE(ABORT, 'change_log is append-only'); END",
]
_PG_GUARDS = [
    "CREATE OR REPLACE FUNCTION change_log_append_only() RETURNS trigger AS $$ "
    "BEGIN RAISE EXCEPTION 'change_log is append-only'; END; $$ LANGUAGE plpgsql",
    "DROP TRIGGER IF EXISTS change_log_no_modify ON change_log",
    "CREATE TRIGGER change_log_no_modify BEFORE UPDATE OR DELETE ON change_log "
    "FOR EACH ROW EXECUTE FUNCTION change_log_append_only()",
]


def install_guards(conn: sa.Connection) -> None:
    stmts = _PG_GUARDS if conn.dialect.name == "postgresql" else _SQLITE_GUARDS
    for s in stmts:
        conn.exec_driver_sql(s)


def remove_guards(conn: sa.Connection) -> None:
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql("DROP TRIGGER IF EXISTS change_log_no_modify ON change_log")
    else:
        conn.exec_driver_sql("DROP TRIGGER IF EXISTS change_log_no_update")
        conn.exec_driver_sql("DROP TRIGGER IF EXISTS change_log_no_delete")


def create_schema(conn: sa.Connection) -> None:
    metadata.create_all(conn)
    install_guards(conn)
