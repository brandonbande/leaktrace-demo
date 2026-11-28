"""SPEC-003: canonicaliser."""

from hypothesis import given
from hypothesis import settings as hsettings
from hypothesis import strategies as st

from conftest import make_text
from leaktrace.canonical import canonicalise
from leaktrace.config import settings
from leaktrace.fingerprint.embed import embed

A = settings().alphabet
any_text = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=300)


@hsettings(max_examples=500, deadline=None)
@given(any_text)
def test_idempotent(text):  # AC1
    assert canonicalise(canonicalise(text)) == canonicalise(text)


@hsettings(max_examples=300, deadline=None)
@given(st.integers(0, 10_000), st.binary(min_size=7, max_size=7))
def test_fingerprint_blind(seed, payload):  # AC2
    text = make_text(150, seed)
    assert canonicalise(embed(text, payload)) == canonicalise(text)


def test_line_endings_equivalent():  # AC3
    assert canonicalise("a b\r\nc d\re f\ng") == canonicalise("a b\nc d\ne f\ng") == "a b\nc d\ne f\ng"


@hsettings(max_examples=300, deadline=None)
@given(any_text)
def test_no_alphabet_or_tab_survives(text):  # AC4
    out = canonicalise(text)
    assert "\t" not in out and not any(ch in A.chars for ch in out)


def test_paragraph_breaks_kept_as_one_blank_line():  # AC5
    assert canonicalise("Para one.\n\n\n\n  Para two.  \n\n\nPara three") == "Para one.\n\nPara two.\n\nPara three"


def test_zero_width_characters_kept():  # AC6
    assert canonicalise("a\u200bb  c") == "a\u200bb c"
