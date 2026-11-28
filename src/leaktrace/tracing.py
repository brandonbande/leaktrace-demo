"""Leak tracing pipeline (UC-11, Ch3 Alg 3.3) on top of the registry."""

from __future__ import annotations

from dataclasses import dataclass, field

import sqlalchemy as sa

from .attribution import Candidate, align_candidates, decode_stream
from .config import Settings, settings
from .extract import extract
from .fingerprint.payload import build_payload
from .packager.files import sha256_hex
from .registry import store
from .registry.schema import versions
from .zerowm import verify_ownership

NOT_FOUND = "Attributed leaker not found"
NOT_OWNED = "This text does not match any registered document"


@dataclass
class TraceReport:
    status: str                      # identified | inconclusive | not_owned
    message: str
    document_id: str | None = None
    version_id: str | None = None
    version_number: int | None = None
    ownership_feature: str | None = None
    ownership_score: float | None = None
    recipient_index: int | None = None
    recipient_user_id: str | None = None
    recipient_name: str | None = None
    method: str | None = None
    evidence: dict = field(default_factory=dict)

    def record(self) -> dict:
        return {"status": self.status, "document_id": self.document_id, "version_id": self.version_id,
                "ownership_feature": self.ownership_feature, "ownership_score": self.ownership_score,
                "recipient_index": self.recipient_index, "evidence": self.evidence}


def trace_text(conn: sa.Connection, text: str, kf: bytes, cfg: Settings | None = None) -> TraceReport:
    cfg = cfg or settings()
    match = verify_ownership(text, store.ownership_candidates(conn), cfg)
    if match is None:
        return TraceReport("not_owned", NOT_OWNED)
    v = store.get_version(conn, match.candidate)
    report = TraceReport("inconclusive", NOT_FOUND, document_id=v["document_id"], version_id=v["id"],
                         version_number=v["number"], ownership_feature=match.feature,
                         ownership_score=match.score)
    stream = extract(text, cfg.alphabet)
    report.evidence["symbols"] = len(stream)

    decoded = decode_stream(stream, kf, cfg)
    if decoded:
        report.evidence.update(blocks=decoded.blocks, agreeing=decoded.agreeing, decode=decoded.method)
        dv = store.version_by_doc_id16(conn, decoded.payload.doc_id16)
        if dv is not None and (decoded.payload.doc_id16, decoded.payload.index16) in _all_issued(conn, dv):
            return _identified(conn, report, dv, decoded.payload.index16, "tag")
        # A verified tag naming a copy we never issued is positive evidence against every issued recipient:
        # abstain instead of falling back to alignment (never accuse on weaker evidence than we already hold).
        report.evidence["decoded_not_issued"] = True
        return report

    # Closed set: every copy issued for any version of the matched document.
    doc_versions = conn.execute(sa.select(versions.c.id, versions.c.doc_id16, versions.c.number)
                                .where(versions.c.document_id == v["document_id"])).all()
    by_id = {r.id: r for r in doc_versions}
    cands = [Candidate((vid, idx), build_payload(cfg.payload_version, by_id[vid].doc_id16, idx, kf))
             for vid, _uid, idx in store.downloaders(conn, list(by_id))]
    result = align_candidates(stream, cands, cfg)
    report.evidence.update(align_best=result.best, align_margin=result.margin, candidates=len(cands))
    if result.identified is not None:
        vid, idx = result.identified
        return _identified(conn, report, store.get_version(conn, vid), idx, "alignment")
    return report


def _all_issued(conn, version_row) -> set[tuple[int, int]]:
    return {(version_row["doc_id16"], idx) for _, _, idx in store.downloaders(conn, [version_row["id"]])}


def _identified(conn, report: TraceReport, version_row, index16: int, method: str) -> TraceReport:
    user = store.user_for_index(conn, index16)
    report.status = "identified"
    report.method = method
    report.version_id = version_row["id"]
    report.version_number = version_row["number"]
    report.recipient_index = index16
    report.recipient_user_id = user.id if user else None
    report.recipient_name = user.name if user else None
    report.message = f"Copy of v{version_row['number']} issued to {report.recipient_name}"
    return report


def trace_and_record(conn, text: str, kf: bytes, ko: bytes, auditor_id: str | None,
                     cfg: Settings | None = None) -> tuple[TraceReport, str]:
    report = trace_text(conn, text, kf, cfg)
    tid = store.record_trace(conn, ko, auditor_id=auditor_id, input_sha256=sha256_hex(text.encode("utf-8")),
                             report=report.record())
    return report, tid
