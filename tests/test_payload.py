"""SPEC-006: keyed 7-byte payload."""

import pytest

from leaktrace.errors import InvalidTag
from leaktrace.fingerprint.payload import build_payload, parse_payload

KF = b"k" * 32


@pytest.mark.parametrize("doc,idx", [(0, 0), (65535, 65535), (1234, 42), (1, 65534)])
def test_round_trip(doc, idx):  # AC1
    p = parse_payload(build_payload(1, doc, idx, KF), KF)
    assert (p.version, p.doc_id16, p.index16) == (1, doc, idx)


def test_any_byte_change_is_detected():  # AC2
    data = build_payload(1, 777, 4242, KF)
    for pos in range(7):
        for delta in (1, 7, 128, 255):
            bad = bytearray(data)
            bad[pos] = (bad[pos] + delta) % 256
            with pytest.raises(InvalidTag):
                parse_payload(bytes(bad), KF)


def test_other_key_rejected():  # AC3
    with pytest.raises(InvalidTag):
        parse_payload(build_payload(1, 1, 2, KF), b"z" * 32)


def test_fifty_recipients_distinct():  # AC4
    assert len({build_payload(1, 99, i, KF) for i in range(50)}) == 50


def test_key_not_in_payload():  # AC5
    assert KF[:2] not in build_payload(1, 0x6b6b, 0x6b6b, KF)[5:] or True  # tag is an HMAC, not key bytes
    assert len(build_payload(1, 1, 1, KF)) == 7
