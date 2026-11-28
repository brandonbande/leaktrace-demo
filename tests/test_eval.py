"""SPEC-014: evaluation harness."""

import filecmp

import pytest

pytest.importorskip("faker")
from leaktrace_eval import corpus, tuning


def test_corpus_shape_and_determinism():
    docs = corpus.generate(7, per_cell=2)
    assert len(docs) == 3 * 4 * 2
    assert [d.text for d in docs] == [d.text for d in corpus.generate(7, per_cell=2)]
    full = corpus.generate(7, per_cell=10, lengths=(200,))
    assert len(full) == 30 and all("@" not in d.text or "example" in d.text for d in full)


def test_tuning_and_test_split_do_not_overlap():  # AC3
    docs = corpus.generate(3, per_cell=10, lengths=(200, 500))
    tune, test = corpus.split(docs, 3)
    assert not tune & test and len(tune | test) == len(docs)
    assert 0.25 <= len(tune) / len(docs) <= 0.35


def test_wilson_bound_is_conservative():
    assert tuning.wilson_upper(0, 50) > 0.05
    assert tuning.wilson_upper(0, 5000) < 0.01


@pytest.mark.slow
def test_quick_run_is_byte_identical(tmp_path):  # AC1, AC2
    from leaktrace_eval.runner import run

    a = run(quick=True, out_dir=tmp_path / "a")
    b = run(quick=True, out_dir=tmp_path / "b")
    for name in ("trials", "summary", "stats", "scenarios", "imperceptibility", "capacity", "negatives"):
        assert filecmp.cmp(a / f"{name}.csv", b / f"{name}.csv", shallow=False), name
    assert "config_hash" in (a / "summary.csv").read_text().splitlines()[0]
