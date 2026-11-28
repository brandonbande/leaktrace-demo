"""SPEC-001: base whitespace method."""

import pytest
from hypothesis import HealthCheck, given
from hypothesis import settings as hsettings
from hypothesis import strategies as st

from conftest import make_text
from leaktrace.config import settings
from leaktrace.errors import AlreadyFingerprinted, InsufficientCapacity
from leaktrace.extract import decode_blocks, extract
from leaktrace.fingerprint.embed import embed, payload_stream

CFG = settings()
A = CFG.alphabet

# Texts with at least 87 ordinary spaces: words joined by single spaces plus assorted other characters.
word = st.text(alphabet=st.characters(blacklist_categories=("Zs", "Cs", "Cc"), blacklist_characters="\n\t"),
               min_size=1, max_size=8)
texts = st.lists(word, min_size=90, max_size=400).map(" ".join)
payloads = st.binary(min_size=7, max_size=7)


@hsettings(max_examples=1000, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(texts, payloads)
def test_round_trip_every_block_carries_payload(text, payload):  # AC1
    marked = embed(text, payload)
    blocks = decode_blocks(extract(marked))
    assert blocks and all(b == payload for b in blocks)


@hsettings(max_examples=300, deadline=None)
@given(texts, payloads)
def test_length_and_non_space_characters_unchanged(text, payload):  # AC2
    marked = embed(text, payload)
    assert len(marked) == len(text)
    for a, b in zip(text, marked):
        if a != " ":
            assert a == b
        else:
            assert b in A.chars


def test_kth_space_follows_cyclic_stream():  # AC3
    text = make_text(200)
    payload = bytes(range(7))
    stream = payload_stream(payload, A)
    marked = embed(text, payload)
    replaced = [m for t, m in zip(text, marked) if t == " "]
    assert replaced == [stream[k % len(stream)] for k in range(len(replaced))]


def test_extract_ignores_ordinary_and_inserted_spaces():  # AC4
    marked = embed(make_text(150), b"\x01\x02\x03\x04\x05\x06\x07")
    attacked = marked.replace(".", ". extra  words  ", 3) + "     trailing"
    assert extract(attacked) == extract(marked)


def test_insufficient_capacity_below_87_spaces():  # AC5
    text = " ".join(["word"] * 87)  # 86 spaces
    with pytest.raises(InsufficientCapacity):
        embed(text, bytes(7))
    assert embed(" ".join(["word"] * 88), bytes(7))


def test_already_fingerprinted_text_is_refused():  # AC6
    marked = embed(make_text(120), bytes(7))
    with pytest.raises(AlreadyFingerprinted):
        embed(marked, bytes(7))


@pytest.mark.parametrize(
    "name,fragment",
    [
        ("tab_is_not_an_embedding_slot", "a\tb"),
        ("nbsp_is_not_an_embedding_slot", "a b"),
        ("double_space_uses_two_slots", "a  b"),
        ("crlf_untouched", "a\r\nb"),
        ("leading_and_trailing_spaces_are_slots", " ab "),
    ],
)
def test_edge_cases_only_u0020_is_replaced(name, fragment):  # AC7
    base = make_text(120)
    text = fragment + " " + base
    marked = embed(text, bytes(7))
    for a, b in zip(text, marked):
        if a == " ":
            assert b in A.chars
        else:
            assert a == b, name


def test_utf8_overhead_two_bytes_per_replaced_space():  # AC8
    text = make_text(300)
    marked = embed(text, bytes(range(7)))
    assert len(marked.encode()) - len(text.encode()) == 2 * text.count(" ")


def test_alphabet_profile_comes_from_config(tmp_path):  # AC10
    from leaktrace.config import load_settings

    cfg_text = open(load_settings.__globals__["DEFAULT_CONFIG"], encoding="utf-8").read()
    alt = tmp_path / "alt.toml"
    alt.write_text(cfg_text.replace('data = ["2004", "2008", "2009", "202F"]', 'data = ["2005", "2006", "2007", "200A"]'))
    cfg = load_settings(alt)
    marked = embed(make_text(150), b"ABCDEFG", cfg.alphabet, cfg.min_spaces)
    assert " " in marked or " " in marked
    assert decode_blocks(extract(marked, cfg.alphabet), cfg.alphabet)[0] == b"ABCDEFG"
