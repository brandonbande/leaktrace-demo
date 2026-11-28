"""Fit t1, t2 (attribution) and θ1, θ2 (ownership) on the tuning split only (Ch3 §3.4.4)."""

from __future__ import annotations

import math

import numpy as np


def wilson_upper(k: int, n: int, z: float = 1.96) -> float:
    """Upper bound of the 95% Wilson interval for a rate of k/n."""
    if n == 0:
        return 1.0
    p = k / n
    denom = 1 + z * z / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre + margin) / denom


def attribution_outcome(row: dict, t1: float, t2: float) -> str:
    """identified_correct | false_accusation | inconclusive for one trial under thresholds."""
    if row["tag_index"] not in (None, ""):
        return "identified_correct" if int(row["tag_index"]) == int(row["leaker"]) else "false_accusation"
    if row["align_top"] in (None, "") or float(row["align_best"]) < t1 or float(row["align_margin"]) < t2:
        return "inconclusive"
    return "identified_correct" if int(row["align_top"]) == int(row["leaker"]) else "false_accusation"


def fit_attribution(rows: list[dict], max_false: float = 0.01) -> tuple[float, float]:
    """Most accurate (t1, t2) whose false-accusation rate has a 95% upper confidence bound <= max_false,
    counting only trials decided by alignment (tag decisions don't depend on t1/t2). Falls back to the
    strictest setting when the tuning data can't support that bound."""
    best = (0.95, 0.30)
    best_acc = -1.0
    aligned = [r for r in rows if r["tag_index"] in (None, "")]
    for t1 in np.round(np.arange(0.40, 0.96, 0.025), 3):
        for t2 in np.round(np.arange(0.0, 0.31, 0.01), 3):
            outs = [attribution_outcome(r, t1, t2) for r in rows]
            fa_aligned = sum(attribution_outcome(r, t1, t2) == "false_accusation" for r in aligned)
            acc = outs.count("identified_correct") / max(1, len(outs))
            if wilson_upper(fa_aligned, len(aligned)) <= max_false and (
                    acc > best_acc or (acc == best_acc and (t1, t2) > best)):
                best, best_acc = (float(t1), float(t2)), acc
    return best


def ownership_outcome(row: dict, th1: float, th2: float) -> str:
    """true_positive | false_positive | miss for a leak of a registered document;
    for an unregistered document: false_positive | true_negative."""
    registered = row["true_doc"] not in (None, "")
    if row["f3_match"]:
        return "true_positive" if row["f3_match"] == row["true_doc"] else "false_positive"
    if float(row["f1_other"]) >= th1 and float(row["f1_other"]) > float(row["f1_true"]):
        return "false_positive"
    if registered and float(row["f1_true"]) >= th1:
        return "true_positive"
    if float(row["f2_other"]) >= th2 and float(row["f2_other"]) > float(row["f2_true"]):
        return "false_positive"
    if registered and float(row["f2_true"]) >= th2:
        return "true_positive"
    return "miss" if registered else "true_negative"


def fit_ownership(rows: list[dict]) -> tuple[float, float]:
    best, best_tp = (0.95, 0.9), -1.0
    for th1 in np.round(np.arange(0.60, 1.001, 0.025), 3):
        for th2 in np.round(np.arange(0.05, 0.91, 0.025), 3):
            outs = [ownership_outcome(r, th1, th2) for r in rows]
            if outs.count("false_positive"):
                continue
            tp = outs.count("true_positive")
            if tp > best_tp or (tp == best_tp and (th1, th2) > best):
                best, best_tp = (float(th1), float(th2)), tp
    return best
