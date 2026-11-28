"""Bootstrap 95% CIs and Wilcoxon signed-rank tests with effect sizes (Ch3 §3.4.5)."""

from __future__ import annotations

import numpy as np
from scipy import stats as sps


def bootstrap_ci(values, seed: int, n: int = 2000) -> tuple[float, float, float, float]:
    """mean, sd, CI low, CI high."""
    x = np.asarray(values, dtype=float)
    if x.size == 0:
        return (float("nan"),) * 4
    rng = np.random.default_rng(seed)
    means = rng.choice(x, size=(n, x.size), replace=True).mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(x.mean()), float(x.std(ddof=1)) if x.size > 1 else 0.0, float(lo), float(hi)


def wilcoxon(a, b) -> dict:
    """Paired test of a vs b with matched-pairs rank-biserial correlation as effect size."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = a - b
    nz = d[d != 0]
    if nz.size == 0:
        return {"n": int(d.size), "statistic": float("nan"), "p_value": 1.0, "effect_r": 0.0}
    res = sps.wilcoxon(a, b, zero_method="wilcox")
    ranks = sps.rankdata(np.abs(nz))
    r = (ranks[nz > 0].sum() - ranks[nz < 0].sum()) / ranks.sum()
    return {"n": int(nz.size), "statistic": float(res.statistic), "p_value": float(res.pvalue), "effect_r": float(r)}
