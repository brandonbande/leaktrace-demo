"""M9 command line (FR8): register, publish, distribute, trace, verify-chain, reset, survival, evaluate.

Runs against a local SQLite registry (D-008). Keys come from LEAKTRACE_KO / LEAKTRACE_KF.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import sqlalchemy as sa
import typer

from .config import settings
from .errors import LeakTraceError
from .fingerprint.payload import build_payload
from .keys import load_keys
from .packager import package, read_text, sha256_hex
from .packager.docx_io import strip_docx
from .registry import connect, store, verify_chain
from .registry.chain import append_event
from .registry.schema import DATA_TABLES, documents, install_guards, remove_guards, users
from .tracing import trace_and_record

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Leak-tracing research prototype (CLI).")
survival_app = typer.Typer(no_args_is_help=True, help="Channel survival matrix (SPEC-002).")
app.add_typer(survival_app, name="survival")

DbOpt = typer.Option(None, "--db", help="Registry URL (default: sqlite file from REGISTRY_SQLITE_PATH or registry.db)")
OPERATOR_EMAIL = "operator@example.com"


def _db_url(db: str | None) -> str:
    return db or f"sqlite:///{os.environ.get('REGISTRY_SQLITE_PATH', 'registry.db')}"


def _fail(msg: str) -> None:
    typer.secho(msg, fg=typer.colors.RED, err=True)
    raise typer.Exit(1)


def _keys():
    try:
        return load_keys()
    except LeakTraceError as e:
        _fail(e.message)


def _operator(conn, ko) -> str:
    uid = conn.execute(sa.select(users.c.id).where(users.c.email == OPERATOR_EMAIL)).scalar()
    return uid or store.create_user(conn, ko, name="Local operator", email=OPERATOR_EMAIL, password_hash=None,
                                    role="admin")


@app.command()
def register(file: Path, title: str = typer.Option(None, help="Document title"), db: str = DbOpt):
    """Register a .txt/.docx document as v1 (UC-04)."""
    keys, cfg = _keys(), settings()
    reg = connect(_db_url(db), create=True)
    try:
        read = read_text(file.read_bytes(), file.name, cfg)
        master = strip_docx(read.docx_bytes, cfg.alphabet) if read.docx_bytes else None
        with reg.begin() as conn:
            nv = store.register_document(conn, keys.ko, cfg, title=title or file.stem, text=read.text,
                                         master_docx=master, actor_id=_operator(conn, keys.ko))
    except LeakTraceError as e:
        _fail(e.message)
    typer.echo(json.dumps({"document_id": nv.document_id, "version": nv.number, "doc_id16": nv.doc_id16}))


@app.command()
def publish(document_id: str, db: str = DbOpt):
    """Publish a registered document to all users (UC-03)."""
    keys = _keys()
    reg = connect(_db_url(db), create=True)
    with reg.begin() as conn:
        store.set_published(conn, keys.ko, document_id=document_id, published=True, actor_id=_operator(conn, keys.ko))
    typer.echo("published")


@app.command()
def distribute(document_id: str, recipients: int = typer.Option(10, min=1, max=65536),
               fmt: str = typer.Option("txt", "--format", help="txt | docx | pdf"),
               out: Path = typer.Option(Path("copies")), db: str = DbOpt):
    """Write one fingerprinted copy per fictional recipient and log each copy's hash (FR3)."""
    keys, cfg = _keys(), settings()
    reg = connect(_db_url(db), create=True)
    out.mkdir(parents=True, exist_ok=True)
    with reg.begin() as conn:
        doc = conn.execute(sa.select(documents).where(documents.c.id == document_id)).mappings().first()
        if doc is None:
            _fail("No such document.")
        v = store.get_version(conn, doc["current_version_id"])
        for i in range(1, recipients + 1):
            email = f"recipient{i:03d}@example.com"
            uid = conn.execute(sa.select(users.c.id).where(users.c.email == email)).scalar() or store.create_user(
                conn, keys.ko, name=f"Recipient {i:03d}", email=email, password_hash=None, role="user")
            idx = store.recipient_index(conn, uid)
            try:
                data = package(v["canonical_text"], build_payload(cfg.payload_version, v["doc_id16"], idx, keys.kf),
                               fmt, master_docx=v["master_docx"], cfg=cfg)
            except LeakTraceError as e:
                _fail(e.message)
            path = out / f"v{v['number']}_recipient{i:03d}.{fmt}"
            path.write_bytes(data)
            store.record_download(conn, keys.ko, version_id=v["id"], document_id=document_id, user_id=uid, fmt=fmt,
                                  copy_sha256=sha256_hex(data))
    typer.echo(f"{recipients} copies written to {out}/")


@app.command()
def trace(file: str = typer.Argument(..., help="Leaked file (.txt/.docx/.pdf) or - for stdin"), db: str = DbOpt):
    """Trace a leaked copy or excerpt (UC-11)."""
    keys = _keys()
    reg = connect(_db_url(db), create=True)
    if file == "-":
        text = sys.stdin.read()
    else:
        try:
            text = read_text(Path(file).read_bytes(), Path(file).name, allow_pdf=True).text
        except LeakTraceError as e:
            _fail(e.message)
    with reg.begin() as conn:
        report, tid = trace_and_record(conn, text, keys.kf, keys.ko, _operator(conn, keys.ko))
    out = {"status": report.status, "result": report.message, "trace_id": tid}
    if report.version_id:
        out.update(version=report.version_number, ownership=f"{report.ownership_feature} {report.ownership_score}")
    if report.status == "identified":
        out.update(recipient=report.recipient_name, method=report.method)
    typer.echo(json.dumps(out, indent=2))


@app.command("verify-chain")
def verify_chain_cmd(db: str = DbOpt):
    """Recompute every record hash and signature (UC-12)."""
    keys = _keys()
    reg = connect(_db_url(db), create=True)
    with reg.connect() as conn:
        r = verify_chain(conn, keys.ko)
    if r.ok:
        typer.secho(f"PASS: {r.checked} entries verified", fg=typer.colors.GREEN)
    else:
        _fail(f"BROKEN at entry {r.broken_seq}: {r.reason} ({r.checked} entries verified before it)")


@app.command()
def reset(yes: bool = typer.Option(False, "--yes", help="Confirm"), db: str = DbOpt):
    """Empty the local registry and start a new chain."""
    if not yes:
        _fail("Add --yes to confirm. Nothing was changed.")
    keys = _keys()
    reg = connect(_db_url(db), create=True)
    with reg.begin() as conn:
        remove_guards(conn)
        for t in DATA_TABLES:
            conn.execute(t.delete())
        install_guards(conn)
        append_event(conn, keys.ko, "registry_reset", actor_id=None, subject={"by": "cli"})
    typer.echo("registry reset")


@survival_app.command("make")
def survival_make(out: Path = typer.Option(Path("results/survival"))):
    """Write known-payload test files (.txt/.docx/.pdf) and a manifest."""
    from . import survival

    m = survival.make(out)
    typer.echo(json.dumps(m["files"], indent=2))


@survival_app.command("check")
def survival_check(file: Path, channel: str = typer.Option(..., help="Channel name, e.g. 'WhatsApp Web'"),
                   manifest: Path = typer.Option(Path("results/survival/manifest.json")),
                   csv_path: Path = typer.Option(Path("results/survival.csv"), "--csv")):
    """Extract spaces from a file that went through a channel and append a matrix row."""
    from . import survival

    text = read_text(file.read_bytes(), file.name, allow_pdf=True).text
    row = survival.check(text, json.loads(manifest.read_text()), channel, str(file))
    survival.append(row, csv_path)
    typer.echo(json.dumps(row.csv(), indent=2))


@survival_app.command("auto")
def survival_auto(out: Path = typer.Option(Path("results/survival")),
                  csv_path: Path = typer.Option(Path("results/survival.csv"), "--csv")):
    """Run the automated Word/LibreOffice round trips."""
    from . import survival

    m = survival.make(out)
    for row in survival.automated(out, m):
        survival.append(row, csv_path)
        lost = {k: v for k, v in row.survival.items() if v < 1}
        typer.echo(f"{row.channel}: SER={row.ser:.4f} " + (f"LOST {lost}" if lost else "all five spaces kept"))
    survival.list_all(csv_path)


@survival_app.command("status")
def survival_status(csv_path: Path = typer.Option(Path("results/survival.csv"), "--csv")):
    """Show which BRD channels are measured."""
    from . import survival

    survival.list_all(csv_path)
    for ch, st in survival.status(csv_path).items():
        typer.echo(f"{st:12}  {ch}")


@app.command()
def evaluate(config: Path = typer.Option(None, help="Config file (default config/leaktrace.toml)"),
             quick: bool = typer.Option(False, help="Small smoke run"),
             out: Path = typer.Option(Path("results"))):
    """Run the evaluation harness (SPEC-014)."""
    try:
        from leaktrace_eval.runner import run
    except ImportError as e:
        _fail(f"Install the eval extras: pip install -e '.[eval]' ({e})")
    run(config_path=config, quick=quick, out_dir=out)


if __name__ == "__main__":
    app()
