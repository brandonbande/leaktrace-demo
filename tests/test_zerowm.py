"""SPEC-004: zero-watermark features and ownership cascade."""

import random

from conftest import make_text
from leaktrace.canonical import canonicalise
from leaktrace.zerowm import compute_features, verify_ownership


def _edit(text: str, rate: float, seed: int, mode: str) -> str:
    rng = random.Random(seed)
    words = text.split(" ")
    n = max(1, int(len(words) * rate))
    for _ in range(n):
        i = rng.randrange(len(words))
        if mode == "insert":
            words.insert(i, rng.choice(["extra", "inserted", "noise", "words"]))
        else:
            words.pop(i)
    return " ".join(words)


def test_features_do_not_touch_original_bytes():  # AC1
    text = make_text(300, 1)
    before = text.encode()
    compute_features(text)
    assert text.encode() == before


def test_unmodified_documents_verified_by_f3():  # AC2
    docs = [make_text(200 + 10 * i, seed=i) for i in range(20)]
    cands = [(i, compute_features(d)) for i, d in enumerate(docs)]
    for i, d in enumerate(docs):
        m = verify_ownership(d, cands)
        assert m and m.candidate == i and m.feature == "F3"


def test_edited_documents_verified_by_f1_or_f2():  # AC3
    docs = [make_text(500, seed=100 + i) for i in range(10)]
    cands = [(i, compute_features(d)) for i, d in enumerate(docs)]
    for i, d in enumerate(docs):
        for mode in ("insert", "delete"):
            m = verify_ownership(_edit(d, 0.2, i, mode), cands)
            assert m and m.candidate == i and m.feature in ("F1", "F2") and m.score > 0


def test_no_unrelated_document_accepted():  # AC4: 0 matches over >= 50 unrelated documents, all pairs
    owned = [make_text(300, seed=1000 + i) for i in range(50)]
    others = [make_text(300, seed=5000 + i) for i in range(50)]
    cands = [(i, compute_features(d)) for i, d in enumerate(owned)]
    assert all(verify_ownership(o, cands) is None for o in others)


def test_excerpt_matched_by_containment():  # AC5
    doc = make_text(1000, seed=7)
    cands = [("doc", compute_features(doc))]
    words = canonicalise(doc).split(" ")
    excerpt = " ".join(words[200 : 200 + len(words) // 4])
    m = verify_ownership(excerpt, cands)
    assert m and m.candidate == "doc" and m.feature == "F2"
