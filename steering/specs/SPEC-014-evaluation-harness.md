# SPEC-014: Evaluation harness (M8)

**Status:** done · **Milestone:** C4 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** BRD FR8, NFR2, NFR5 · Ch3 §3.4.4, §3.4.5

## Problem / user story
As the researcher, I want every experiment in Chapter 3 to run from one command and reproduce exactly so that Chapter 4's results can be trusted.

## Scope
- In: corpus generator (Faker + Jinja2): 3 types × 4 lengths (200/500/1,500/5,000 words) × 10 = 120 documents; recipient sets of 10 and 50; attacks: copy-paste (channel profiles from SPEC-002 + NFKC/collapse worst case), insertion (5/10/20/50%), deletion (5/10/20/50%) and excerpts (10/25/50/75%), formatting (python-docx/LibreOffice scripted); 5 seeds each; 30% tuning split fits t1, t2, θ1, θ2; metrics from Ch3 Table 3.12; baselines B1 (base method alone) and B2 (keyword zero-watermark alone); bootstrap 95% CI and Wilcoxon signed-rank with effect sizes; scenarios 1 and 2 scripted. CLI `leaktrace evaluate --config config/leaktrace.toml`.
- Out: Chapter 4 charts and write-up (Sarah).

## Acceptance criteria
- [ ] AC1: Two runs with the same config and seed produce byte-identical result CSVs.
- [ ] AC2: Each result CSV is stamped with a config hash, commit id and library versions.
- [ ] AC3: Thresholds are fitted only on the tuning split; reported metrics use only the held-out 70% (test asserts no overlap).
- [ ] AC4: Every metric in Ch3 Table 3.12 is computed, plus B1 and B2.
- [ ] AC5: Scenario 1 (12 members) and scenario 2 (6–8 parties + an outsider and a never-distributed document) run end to end and report their success measures.
- [ ] AC6: A full run finishes on the dev laptop (8 GB) and each single trial is < 1 s.
- [ ] AC7: Corpus and results contain only synthetic data (`@example.com`, fictional names).

## Affected modules
M8, all of M1–M7 (read-only use).
