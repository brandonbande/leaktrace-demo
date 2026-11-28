"""`leaktrace evaluate`: corpus → attacks → raw scores → thresholds fitted on the tuning split → metrics on the
held-out split, baselines B1/B2, statistics and scenarios. Result CSVs are byte-identical for the same config,
seed and commit (timings go to a separate efficiency.csv, which is not deterministic)."""

from __future__ import annotations

import csv
import dataclasses
import json
import platform
import random
import subprocess
import time
import tracemalloc
from collections import defaultdict
from importlib import metadata
from pathlib import Path

from leaktrace.config import ROOT, load_settings
from leaktrace.fingerprint.embed import embed
from leaktrace.keys import Keys

from . import attacks, corpus, engine, imperceptibility, scenarios, stats, tuning

INSERT_LEVELS = (0.05, 0.10, 0.20, 0.50)
DELETE_LEVELS = (0.05, 0.10, 0.20, 0.50)
EXCERPTS = (0.10, 0.25, 0.50, 0.75)


def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=5, check=True).stdout.strip()
    except Exception:
        return "nogit"


def _versions() -> dict:
    out = {"python": platform.python_version()}
    for pkg in ("rapidfuzz", "numpy", "scipy", "faker", "jinja2", "python-docx", "pillow"):
        try:
            out[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            pass
    return out


def _write(path: Path, rows: list[dict], stamp: dict) -> None:
    if not rows:
        return
    fields = list(dict.fromkeys(k for r in rows for k in r)) + ["config_hash", "commit"]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({**{k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()}, **stamp})


def _attack_plan(quick: bool, profiles: dict) -> list[tuple[str, float | str, bool]]:
    """(attack, level, seeded?)"""
    plan: list[tuple[str, float | str, bool]] = [("none", 0, False)]
    ins = INSERT_LEVELS if not quick else (0.10, 0.50)
    dels = DELETE_LEVELS if not quick else (0.10, 0.50)
    exc = EXCERPTS if not quick else (0.25,)
    plan += [("insertion", lv, True) for lv in ins]
    plan += [("deletion", lv, True) for lv in dels]
    plan += [("excerpt", lv, True) for lv in exc]
    plan += [("formatting", name, False) for name in attacks.FORMATTING]
    plan += [("copy_paste", name, False) for name in profiles]
    return plan


def _apply(attack: str, level, text: str, rng: random.Random, profiles: dict) -> str:
    if attack == "none":
        return text
    if attack == "insertion":
        return attacks.insertion(text, level, rng)
    if attack == "deletion":
        return attacks.deletion(text, level, rng)
    if attack == "excerpt":
        return attacks.excerpt(text, level, rng)
    if attack == "formatting":
        return attacks.FORMATTING[level](text, rng)
    return attacks.copy_paste(text, profiles[level])


def run(config_path: Path | None = None, quick: bool = False, out_dir: Path = Path("results"),
        seeds: int | None = None) -> Path:
    cfg = load_settings(config_path)
    seed = cfg.master_seed
    n_seeds = seeds or (1 if quick else 5)
    stamp = {"config_hash": cfg.source_hash, "commit": _commit()}
    run_dir = out_dir / f"eval-{'quick' if quick else 'full'}-{stamp['config_hash']}"
    run_dir.mkdir(parents=True, exist_ok=True)
    kf = engine.eval_keys(seed)
    docs = corpus.generate(seed, per_cell=2 if quick else 10)
    tune_ids, test_ids = corpus.split(docs, seed)
    assert not tune_ids & test_ids
    profiles = attacks.channel_profiles(ROOT / "results" / "survival.csv")
    recipient_sets = (10,) if quick else (10, 50)
    print(f"{len(docs)} documents ({len(tune_ids)} tuning / {len(test_ids)} test), seeds={n_seeds}, "
          f"recipients={recipient_sets}, channel profiles={list(profiles)}")

    registry_feats = {}
    regs: dict[tuple[str, int], engine.Registered] = {}
    rng_ids = random.Random(f"{seed}:docids")
    id16 = rng_ids.sample(range(1, 65536), len(docs))
    imp_rows, cap_rows, eff_rows = [], [], []
    for d, did16 in zip(docs, id16):
        for n in recipient_sets:
            regs[(d.id, n)] = engine.register(d, did16, n, kf, cfg)
        registry_feats[d.id] = regs[(d.id, recipient_sets[0])].features
        first_copy = regs[(d.id, recipient_sets[0])].copies[1]
        imp_rows.append({"doc": d.id, "type": d.type, "length": d.length, **imperceptibility.measure(d.text, first_copy)})
        cap_rows.append({"doc": d.id, "type": d.type, "length": d.length, **imperceptibility.capacity(d.text)})

    # ---- trials: raw scores, thresholds applied later ----
    plan = _attack_plan(quick, profiles)
    trials: list[dict] = []
    t_start = time.perf_counter()
    for d in docs:
        split = "tune" if d.id in tune_ids else "test"
        for n in recipient_sets:
            reg = regs[(d.id, n)]
            for attack, level, seeded in plan:
                for s in range(n_seeds if seeded else 1):
                    rng = random.Random(f"{seed}:{d.id}:{n}:{attack}:{level}:{s}")
                    leaker = rng.choice(reg.recipients)
                    leak = _apply(attack, level, reg.copies[leaker], rng, profiles)
                    own = engine.ownership_scores(leak, d.id, registry_feats, cfg)
                    att = engine.attribution_scores(leak, reg, kf, cfg)
                    trials.append({"doc": d.id, "type": d.type, "length": d.length, "split": split,
                                   "recipients": n, "attack": attack, "level": level, "seed": s, "leaker": leaker,
                                   "true_doc": d.id, **dataclasses.asdict(own), **dataclasses.asdict(att)})
        print(f"  {d.id}: done ({time.perf_counter() - t_start:.0f}s)")

    # Unwatermarked, unregistered documents: ownership must be rejected and nobody accused.
    negatives = corpus.generate(seed + 1, per_cell=1 if quick else 3)
    neg_rows = []
    for nd in negatives:
        own = engine.ownership_scores(nd.text, None, registry_feats, cfg)
        neg_rows.append({"doc": nd.id, "split": "tune" if hash(nd.id) % 10 < 3 else "test", "true_doc": "",
                         **dataclasses.asdict(own)})
    neg_rows.sort(key=lambda r: r["doc"])
    for r in neg_rows:  # deterministic split (hash() is salted per process)
        r["split"] = "tune" if int(r["doc"].split("-")[-1]) % 3 == 0 else "test"

    # ---- fit thresholds on the tuning split only ----
    tune_trials = [t for t in trials if t["split"] == "tune"]
    t1, t2 = tuning.fit_attribution(tune_trials) if tune_trials else (cfg.t1, cfg.t2)
    own_tune = tune_trials + [r for r in neg_rows if r["split"] == "tune"]
    th1, th2 = tuning.fit_ownership(own_tune) if own_tune else (cfg.f1_threshold, cfg.f2_threshold)
    thresholds = {"t1": t1, "t2": t2, "theta1": th1, "theta2": th2, "fitted_on": "tune", "tune_docs": len(tune_ids)}
    (run_dir / "thresholds.json").write_text(json.dumps(thresholds, indent=2, sort_keys=True) + "\n")

    # ---- metrics on the held-out split ----
    test_trials = [t for t in trials if t["split"] == "test"]
    for t in test_trials:
        t["outcome"] = tuning.attribution_outcome(t, t1, t2)
        t["b1_outcome"] = ("inconclusive" if t["blind_index"] in (None, "") else
                           "identified_correct" if int(t["blind_index"]) == int(t["leaker"]) else "false_accusation")
        t["ownership"] = tuning.ownership_outcome(t, th1, th2)
        t["b2_ownership"] = tuning.ownership_outcome({**t, "f2_true": 0.0, "f2_other": 0.0}, th1, 9.9)
    neg_test = [r for r in neg_rows if r["split"] == "test"]
    for r in neg_test:
        r["ownership"] = tuning.ownership_outcome(r, th1, th2)
        r["b2_ownership"] = tuning.ownership_outcome({**r, "f2_true": 0.0, "f2_other": 0.0}, th1, 9.9)

    summary = []
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for t in test_trials:
        groups[(t["attack"], str(t["level"]), t["recipients"])].append(t)
    for (attack, level, n), rows in sorted(groups.items()):
        for method, key in (("integrated", "outcome"), ("B1_base_method", "b1_outcome")):
            acc = [1.0 if r[key] == "identified_correct" else 0.0 for r in rows]
            fa = [1.0 if r[key] == "false_accusation" else 0.0 for r in rows]
            inc = [1.0 if r[key] == "inconclusive" else 0.0 for r in rows]
            m, sd, lo, hi = stats.bootstrap_ci(acc, seed)
            summary.append({"attack": attack, "level": level, "recipients": n, "method": method, "trials": len(rows),
                            "top1_accuracy": m, "accuracy_sd": sd, "ci95_low": lo, "ci95_high": hi,
                            "false_accusation_rate": sum(fa) / len(fa), "inconclusive_rate": sum(inc) / len(inc)})
        for method, key in (("integrated_ownership", "ownership"), ("B2_keyword_only", "b2_ownership")):
            tp = [1.0 if r[key] == "true_positive" else 0.0 for r in rows]
            m, sd, lo, hi = stats.bootstrap_ci(tp, seed)
            summary.append({"attack": attack, "level": level, "recipients": n, "method": method, "trials": len(rows),
                            "top1_accuracy": m, "accuracy_sd": sd, "ci95_low": lo, "ci95_high": hi,
                            "false_accusation_rate": sum(1 for r in rows if r[key] == "false_positive") / len(rows),
                            "inconclusive_rate": sum(1 for r in rows if r[key] == "miss") / len(rows)})
    if neg_test:
        summary.append({"attack": "unregistered_document", "level": "", "recipients": "", "method":
                        "integrated_ownership", "trials": len(neg_test), "top1_accuracy": "", "accuracy_sd": "",
                        "ci95_low": "", "ci95_high": "",
                        "false_accusation_rate": sum(r["ownership"] == "false_positive" for r in neg_test) / len(neg_test),
                        "inconclusive_rate": ""})

    # Paired comparisons per document: integrated vs B1 (recipient), integrated vs B2 (ownership).
    per_doc = defaultdict(lambda: defaultdict(list))
    for t in test_trials:
        per_doc[t["doc"]]["int"].append(t["outcome"] == "identified_correct")
        per_doc[t["doc"]]["b1"].append(t["b1_outcome"] == "identified_correct")
        per_doc[t["doc"]]["own"].append(t["ownership"] == "true_positive")
        per_doc[t["doc"]]["b2"].append(t["b2_ownership"] == "true_positive")
    docs_sorted = sorted(per_doc)
    mean = lambda xs: sum(xs) / len(xs)
    stat_rows = [
        {"comparison": "integrated_vs_B1_recipient_accuracy", **stats.wilcoxon(
            [mean(per_doc[d]["int"]) for d in docs_sorted], [mean(per_doc[d]["b1"]) for d in docs_sorted])},
        {"comparison": "integrated_vs_B2_ownership_tp", **stats.wilcoxon(
            [mean(per_doc[d]["own"]) for d in docs_sorted], [mean(per_doc[d]["b2"]) for d in docs_sorted])},
    ]

    # Minimum excerpt length for >= 95% accuracy (per recipient-set size).
    for n in recipient_sets:
        ok = [lv for lv in (EXCERPTS if not quick else (0.25,))
              if (rows := groups.get(("excerpt", str(lv), n))) and
              mean([r["outcome"] == "identified_correct" for r in rows]) >= 0.95]
        stat_rows.append({"comparison": f"min_excerpt_for_95pct_accuracy_{n}_recipients",
                          "n": "", "statistic": min(ok) if ok else "none", "p_value": "", "effect_r": ""})

    # ---- efficiency (non-deterministic: separate file) ----
    from leaktrace.fingerprint.payload import build_payload
    for length in corpus.LENGTHS:
        d = next(x for x in docs if x.length == length)
        reg = regs[(d.id, recipient_sets[-1])]
        p = build_payload(cfg.payload_version, reg.doc_id16, 1, kf)
        t0 = time.perf_counter()
        marked = embed(d.text, p, cfg.alphabet, cfg.min_spaces)
        t_embed = time.perf_counter() - t0
        leak = attacks.deletion(marked, 0.2, random.Random(1))
        t0 = time.perf_counter()
        engine.attribution_scores(leak, reg, kf, cfg)
        t_trace = time.perf_counter() - t0
        tracemalloc.start()  # memory measured on a separate pass: tracing slows the timed code
        engine.attribution_scores(leak, reg, kf, cfg)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        eff_rows.append({"length": length, "recipients": len(reg.recipients), "embed_ms": round(t_embed * 1000, 2),
                         "trace_ms": round(t_trace * 1000, 2), "peak_kib": peak // 1024})

    # ---- scenarios (use the tuned thresholds) ----
    tuned = scenarios.with_thresholds(cfg, thresholds)
    scen_keys = Keys(ko=engine.eval_keys(seed + 7), kf=kf)
    scen_times: list[dict] = []
    scen = scenarios.scenario_1(tuned, scen_keys, seed, 6 if quick else 60, profiles, scen_times)
    scen += scenarios.scenario_2(tuned, scen_keys, seed, 4 if quick else 40)

    for name, rows in (("trials", trials), ("negatives", neg_rows), ("summary", summary), ("stats", stat_rows),
                       ("imperceptibility", imp_rows), ("capacity", cap_rows), ("scenarios", scen)):
        _write(run_dir / f"{name}.csv", rows, stamp)
    _write(run_dir / "efficiency.csv", eff_rows, stamp)          # timings: not deterministic
    _write(run_dir / "scenario_timing.csv", scen_times, stamp)   # timings: not deterministic
    (run_dir / "run.json").write_text(json.dumps({**stamp, "quick": quick, "seeds": n_seeds, "documents": len(docs),
                                                  "libraries": _versions(), "thresholds": thresholds},
                                                 indent=2, sort_keys=True) + "\n")
    print(f"results in {run_dir}/ (thresholds {thresholds})")
    return run_dir
