"""Two real-world scenarios (Ch3 §3.4.4), run end to end through the registry, CLI-equivalent calls and tracing."""

from __future__ import annotations

import dataclasses
import random
import tempfile
import time
from pathlib import Path

from leaktrace.config import Settings
from leaktrace.fingerprint.embed import embed
from leaktrace.fingerprint.payload import build_payload
from leaktrace.keys import Keys
from leaktrace.registry import connect, store, verify_chain
from leaktrace.tracing import trace_and_record

from . import attacks
from .corpus import make_doc


def _setup(conn, keys, cfg, doc_text, n):
    admin = store.create_user(conn, keys.ko, name="Owner", email="owner@example.com", password_hash=None, role="admin")
    nv = store.register_document(conn, keys.ko, cfg, title="Scenario", text=doc_text, master_docx=None, actor_id=admin)
    v = store.get_version(conn, nv.version_id)
    members = []
    for i in range(n):
        uid = store.create_user(conn, keys.ko, name=f"Member {i + 1:02d}", email=f"member{i + 1:02d}@example.com",
                                password_hash=None, role="user")
        idx = store.recipient_index(conn, uid)
        copy = embed(v["canonical_text"], build_payload(cfg.payload_version, nv.doc_id16, idx, keys.kf),
                     cfg.alphabet, cfg.min_spaces)
        store.record_download(conn, keys.ko, version_id=v["id"], document_id=nv.document_id, user_id=uid, fmt="txt",
                              copy_sha256="sim")
        members.append((uid, copy))
    return admin, nv, members


def scenario_1(cfg: Settings, keys: Keys, seed: int, trials: int, profiles: dict,
               timings: list | None = None) -> list[dict]:
    """Committee memo, 12 members, partial copy-paste leaks with light edits. Timings go to `timings`."""
    rows = []
    timings = timings if timings is not None else []
    rng = random.Random(f"{seed}:s1")
    channels = [p for p in profiles if p != "nfkc_normalise"] or ["lossless_paste"]
    with tempfile.TemporaryDirectory() as tmp:
        reg = connect(f"sqlite:///{Path(tmp) / 's1.db'}", create=True)
        doc = make_doc("memorandum", 1500, 0, seed + 101)
        with reg.begin() as conn:
            _setup(conn, keys, cfg, doc.text, 12)
        with reg.connect() as conn:
            members = conn.exec_driver_sql("SELECT u.id, u.name FROM users u WHERE u.role='user'").all()
        for t in range(trials):
            with reg.begin() as conn:
                v = conn.exec_driver_sql("SELECT canonical_text, doc_id16 FROM versions").first()
                uid, name = members[rng.randrange(len(members))]
                idx = store.recipient_index(conn, uid)
                copy = embed(v.canonical_text, build_payload(cfg.payload_version, v.doc_id16, idx, keys.kf),
                             cfg.alphabet, cfg.min_spaces)
                frac = rng.choice([0.25, 0.5, 1.0])
                channel = rng.choice(channels)
                leak = attacks.excerpt(copy, frac, rng)
                leak = attacks.copy_paste(leak, profiles[channel])
                leak = attacks.insertion(leak, 0.05, rng)
                leak = attacks.deletion(leak, 0.05, rng)
                leak = attacks.reflow(leak)
                t0 = time.perf_counter()
                report, _ = trace_and_record(conn, leak, keys.kf, keys.ko, None, cfg)
                ms = (time.perf_counter() - t0) * 1000
            rows.append({"scenario": 1, "trial": t, "excerpt": frac, "channel": channel, "leaker": name,
                         "owner_ok": report.version_id is not None, "status": report.status,
                         "correct": report.status == "identified" and report.recipient_user_id == uid,
                         "false_accusation": report.status == "identified" and report.recipient_user_id != uid})
            timings.append({"scenario": 1, "trial": t, "excerpt": frac, "time_ms": round(ms, 1)})
        with reg.connect() as conn:
            chain_ok = verify_chain(conn, keys.ko).ok
        for r in rows:
            r["chain_ok"] = chain_ok
    return rows


def scenario_2(cfg: Settings, keys: Keys, seed: int, trials: int) -> list[dict]:
    """Draft audit report to 6–8 parties: heavy edits and format conversion, plus two controls."""
    rows = []
    rng = random.Random(f"{seed}:s2")
    with tempfile.TemporaryDirectory() as tmp:
        reg = connect(f"sqlite:///{Path(tmp) / 's2.db'}", create=True)
        doc = make_doc("internal report", 5000, 0, seed + 202)
        n_parties = rng.randint(6, 8)
        with reg.begin() as conn:
            _setup(conn, keys, cfg, doc.text, n_parties)
            v = conn.exec_driver_sql("SELECT canonical_text, doc_id16 FROM versions").first()
            members = conn.exec_driver_sql("SELECT id, name FROM users WHERE role='user'").all()
        for t in range(trials):
            uid, name = members[rng.randrange(len(members))]
            with reg.begin() as conn:
                idx = store.recipient_index(conn, uid)
                copy = embed(v.canonical_text, build_payload(cfg.payload_version, v.doc_id16, idx, keys.kf),
                             cfg.alphabet, cfg.min_spaces)
                level = rng.choice([0.2, 0.5])
                leak = attacks.deletion(attacks.insertion(copy, level, rng), level, rng)
                leak = attacks.docx_resave(attacks.reflow(leak))
                report, tid = trace_and_record(conn, leak, keys.kf, keys.ko, None, cfg)
                evidence = conn.exec_driver_sql(
                    "SELECT input_sha256, at, matched_version_id FROM trace_cases WHERE id = ?", (tid,)).first()
            rows.append({"scenario": 2, "trial": t, "case": f"leak_{int(level * 100)}pct", "leaker": name,
                         "owner_ok": report.version_id is not None, "status": report.status,
                         "correct": report.status == "identified" and report.recipient_user_id == uid,
                         "false_accusation": report.status == "identified" and report.recipient_user_id != uid,
                         "evidence_complete": bool(evidence and evidence.input_sha256 and evidence.at
                                                   and evidence.matched_version_id)})
        # Control A: a document the owner never distributed must not be accepted as owned.
        other = make_doc("internal report", 5000, 1, seed + 303).text
        with reg.begin() as conn:
            rep, _ = trace_and_record(conn, other, keys.kf, keys.ko, None, cfg)
        rows.append({"scenario": 2, "trial": -1, "case": "control_never_distributed", "owner_ok": rep.version_id is
                     not None, "status": rep.status, "correct": rep.status == "not_owned", "false_accusation":
                     rep.status == "identified", "evidence_complete": True})
        # Control B: a leak from someone not on the recipient list must be inconclusive.
        with reg.begin() as conn:
            outsider_copy = embed(v.canonical_text, build_payload(cfg.payload_version, v.doc_id16, 65000, keys.kf),
                                  cfg.alphabet, cfg.min_spaces)
            rep, _ = trace_and_record(conn, outsider_copy, keys.kf, keys.ko, None, cfg)
        rows.append({"scenario": 2, "trial": -2, "case": "control_outsider", "owner_ok": rep.version_id is not None,
                     "status": rep.status, "correct": rep.status == "inconclusive",
                     "false_accusation": rep.status == "identified", "evidence_complete": True})
        with reg.connect() as conn:
            chain_ok = verify_chain(conn, keys.ko).ok
        for r in rows:
            r["chain_ok"] = chain_ok
    return rows


def with_thresholds(cfg: Settings, thresholds: dict) -> Settings:
    return dataclasses.replace(cfg, t1=thresholds["t1"], t2=thresholds["t2"], f1_threshold=thresholds["theta1"],
                               f2_threshold=thresholds["theta2"])
