"""SPEC-002: channel survival matrix (check, CSV listing, status)."""

import csv

from leaktrace import survival
from leaktrace.config import settings
from leaktrace.fingerprint.embed import embed


def _manifest():
    cfg = settings()
    marked = embed(survival.sample_text(), survival.SURVIVAL_PAYLOAD, cfg.alphabet, cfg.min_spaces)
    return marked, {"expected_spaces": ["%04X" % ord(c) for c in marked if c in cfg.alphabet.chars]}


def test_lossless_channel_keeps_all_five():  # AC2
    marked, m = _manifest()
    row = survival.check(marked, m, "x", "f")
    assert row.ser == 0 and set(row.survival) == {"2004", "2008", "2009", "202F", "205F"}
    assert all(v == 1.0 for v in row.survival.values())


def test_normalised_channel_records_replacements():  # AC2
    marked, m = _manifest()
    flat = "".join(" " if c in settings().alphabet.chars else c for c in marked)
    row = survival.check(flat, m, "x", "f")
    assert row.ser == 1.0 and all(v == 0 for v in row.survival.values())
    assert row.replacements and all(k.endswith("->U+0020") for k in row.replacements)


def test_csv_lists_every_channel_and_measured_replaces_placeholder(tmp_path):  # AC4
    path = tmp_path / "s.csv"
    survival.list_all(path)
    assert set(survival.status(path).values()) == {"not yet run"}
    marked, m = _manifest()
    survival.append(survival.check(marked, m, "WhatsApp Web", "f"), path)
    survival.list_all(path)
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert {r["channel"] for r in rows} == set(survival.CHANNELS)
    assert [r["status"] for r in rows if r["channel"] == "WhatsApp Web"] == ["measured"]
    assert survival.status(path)["WhatsApp Web"] == "measured"


def test_evaluation_ignores_placeholder_rows(tmp_path):  # AC6
    from leaktrace_eval.attacks import channel_profiles

    path = tmp_path / "s.csv"
    marked, m = _manifest()
    survival.append(survival.check(marked, m, "WhatsApp Web", "f"), path)
    survival.list_all(path)
    profiles = channel_profiles(path)
    assert "channel:WhatsApp Web" in profiles and "channel:Google Docs" not in profiles
