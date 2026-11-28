"""SPEC-002 channel survival matrix: known-payload files, per-channel checks, automated Word/LibreOffice trips."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import tempfile
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from .canonical import is_space_like
from .config import Settings, settings
from .fingerprint.embed import embed
from .packager.docx_io import read_docx, text_to_docx
from .packager.files import read_text, sha256_hex
from .timeutil import utcnow_iso

# 0x1B = 00 01 10 11 and 0xE4 = 11 10 01 00: every data symbol appears in every byte.
SURVIVAL_PAYLOAD = bytes([0x1B, 0xE4, 0x1B, 0xE4, 0x1B, 0xE4, 0x1B])
CHANNELS = [
    "plain-text editor", "VS Code", "Microsoft Word", "LibreOffice Writer", "PDF viewer 1", "PDF viewer 2",
    "e-mail client 1", "e-mail client 2", "Microsoft Teams", "WhatsApp Web", "Google Docs",
    "auto: python-docx resave", "auto: LibreOffice docx resave", "auto: LibreOffice docx->pdf",
    "auto: PyMuPDF pdf->text (PyMuPDF)", "auto: PyMuPDF pdf->text (pdftotext)", "auto: LibreOffice docx->pdf (pdftotext)",
]
FIELDS = ["channel", "file", "at", "symbols_expected", "symbol_error_rate", *[f"survival_U+{c}" for c in
          ("2004", "2008", "2009", "202F", "205F")], "replacements", "status"]

SAMPLE = (
    "This test document is fictional. It exists only to measure whether five similar-looking space "
    "characters survive when the text passes through an application or a messaging channel. "
)


def sample_text(words: int = 400) -> str:
    base = SAMPLE.split(" ")
    out = [base[i % len(base)] for i in range(words)]
    paras = [" ".join(out[i : i + 60]) for i in range(0, words, 60)]
    return "\n\n".join(paras)


def make(out_dir: Path, cfg: Settings | None = None) -> dict:
    cfg = cfg or settings()
    out_dir.mkdir(parents=True, exist_ok=True)
    text = sample_text()
    marked = embed(text, SURVIVAL_PAYLOAD, cfg.alphabet, cfg.min_spaces)
    files = {"txt": out_dir / "survival.txt", "docx": out_dir / "survival.docx"}
    files["txt"].write_text(marked, encoding="utf-8")
    from .packager.files import package

    files["docx"].write_bytes(package(text, SURVIVAL_PAYLOAD, "docx", master_docx=text_to_docx(text), cfg=cfg))
    try:
        files["pdf"] = out_dir / "survival.pdf"
        files["pdf"].write_bytes(package(text, SURVIVAL_PAYLOAD, "pdf", cfg=cfg))
    except Exception as e:  # PDF is optional (needs PyMuPDF + a font)
        files.pop("pdf", None)
        print(f"PDF not written: {e}")
    expected = [ch for ch in marked if ch in cfg.alphabet.chars]
    manifest = {"payload_hex": SURVIVAL_PAYLOAD.hex(), "text_sha256": sha256_hex(marked.encode()),
                "expected_spaces": ["%04X" % ord(c) for c in expected], "files": {k: str(v) for k, v in files.items()}}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


@dataclass
class SurvivalRow:
    channel: str
    file: str
    symbols_expected: int
    ser: float
    survival: dict[str, float]
    replacements: dict[str, int]

    def csv(self) -> dict:
        row = {"channel": self.channel, "file": self.file, "at": utcnow_iso(),
               "symbols_expected": self.symbols_expected, "symbol_error_rate": round(self.ser, 4),
               "replacements": "; ".join(f"{k}:{v}" for k, v in sorted(self.replacements.items())), "status": "measured"}
        row.update({f"survival_U+{k}": round(v, 4) for k, v in self.survival.items()})
        return row


def check(received_text: str, manifest: dict, channel: str, file: str) -> SurvivalRow:
    expected = [chr(int(c, 16)) for c in manifest["expected_spaces"]]
    got = [ch for ch in received_text if is_space_like(ch)]
    matched: Counter[str] = Counter()
    replaced: Counter[str] = Counter()
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, expected, got, autojunk=False).get_opcodes():
        if tag == "equal":
            matched.update(expected[i1:i2])
        elif tag == "replace":
            for a, b in zip(expected[i1:i2], got[j1:j2]):
                replaced[f"U+{ord(a):04X}->U+{ord(b):04X}"] += 1
    totals = Counter(expected)
    survival = {f"{ord(c):04X}": matched[c] / totals[c] for c in sorted(totals, key=ord)}
    ser = 1 - sum(matched.values()) / max(1, len(expected))
    return SurvivalRow(channel, file, len(expected), ser, survival, dict(replaced))


def _rows(csv_path: Path) -> list[dict]:
    if not csv_path.exists():
        return []
    with csv_path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write(rows: list[dict], csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, restval="")
        w.writeheader()
        w.writerows(rows)


def append(row: SurvivalRow, csv_path: Path) -> None:
    """Add a measured row; a 'not yet run' placeholder for the same channel is dropped."""
    rows = [r for r in _rows(csv_path) if not (r["channel"] == row.channel and r["status"] != "measured")]
    _write([*rows, row.csv()], csv_path)


def list_all(csv_path: Path) -> None:
    """SPEC-002 AC4: every channel appears in the CSV, as measured or 'not yet run'."""
    rows = _rows(csv_path)
    seen = {r["channel"] for r in rows}
    _write([*rows, *({"channel": c, "status": "not yet run"} for c in CHANNELS if c not in seen)], csv_path)


def status(csv_path: Path) -> dict[str, str]:
    done = {r["channel"] for r in _rows(csv_path) if r["status"] == "measured"}
    return {c: ("measured" if c in done else "not yet run") for c in CHANNELS}


def _pdftotext(path: Path) -> str | None:
    tool = shutil.which("pdftotext")
    if not tool:
        return None
    out = subprocess.run([tool, "-enc", "UTF-8", str(path), "-"], check=True, capture_output=True, timeout=60)
    return out.stdout.decode("utf-8")


def _soffice() -> str | None:
    return shutil.which("soffice") or shutil.which("libreoffice")


def automated(out_dir: Path, manifest: dict) -> list[SurvivalRow]:
    """Python-docx resave and LibreOffice round trips (SPEC-002 AC3)."""
    from docx import Document

    rows = []
    src = Path(manifest["files"]["docx"])
    resaved = out_dir / "auto_python_docx.docx"
    Document(str(src)).save(str(resaved))
    rows.append(check(read_docx(resaved.read_bytes()), manifest, "auto: python-docx resave", str(resaved)))
    office = _soffice()
    if office:
        with tempfile.TemporaryDirectory() as tmp:
            for target, channel in (("docx", "auto: LibreOffice docx resave"), ("pdf", "auto: LibreOffice docx->pdf")):
                subdir = Path(tmp) / target
                subprocess.run([office, "--headless", "--convert-to", target, "--outdir", str(subdir), str(src)],
                               check=True, capture_output=True, timeout=180)
                produced = subdir / f"{src.stem}.{target}"
                kept = out_dir / f"auto_libreoffice.{target}"
                shutil.copy(produced, kept)
                try:
                    text = read_text(kept.read_bytes(), kept.name, allow_pdf=True).text
                except Exception as e:  # PDF reading needs PyMuPDF
                    print(f"{channel}: could not read output ({e})")
                    continue
                rows.append(check(text, manifest, channel, str(kept)))
                if target == "pdf" and (alt := _pdftotext(kept)) is not None:
                    rows.append(check(alt, manifest, f"{channel} (pdftotext)", str(kept)))
    own_pdf = manifest["files"].get("pdf")
    if own_pdf:
        pdf = Path(own_pdf)
        rows.append(check(read_text(pdf.read_bytes(), pdf.name, allow_pdf=True).text, manifest,
                          "auto: PyMuPDF pdf->text (PyMuPDF)", str(pdf)))
        if (alt := _pdftotext(pdf)) is not None:
            rows.append(check(alt, manifest, "auto: PyMuPDF pdf->text (pdftotext)", str(pdf)))
    return rows
