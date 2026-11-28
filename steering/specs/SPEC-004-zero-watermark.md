# SPEC-004: Zero-watermark features and ownership cascade (M2, M7 ownership)

**Status:** done · **Milestone:** C1 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** BRD FR2, FR6 · Ch3 Alg 3.1, zero-watermark layer · UC-04, UC-07 same-document, UC-11

## Problem / user story
As the administrator, I want each version to get a content-derived ownership record so that its ownership can be proved later without changing the document.

## Scope
- In: F3 = SHA-256(canonical text). F1 = keyword feature after Jalil et al. [14]: the keyword is the most frequent word of ≥ 4 letters outside a config stop-list, and the feature is the sequence of (length of previous word, length of next word) for each occurrence; matched by accuracy rate. F2 = winnowed hashes of 5-word shingles (window w from config); matched by containment. `verify_ownership(text, candidates) -> OwnershipResult(version, feature, score) | None`, trying F3, then F1 (≥ θ1), then F2 (≥ θ2).
- Out: thresholds tuned on the corpus (SPEC-014 tunes them; provisional θ1 = 0.90, θ2 = 0.50 in config until then).

## Acceptance criteria
- [ ] AC1: Features are computed only from `canonicalise(text)`; the original file bytes are unchanged (byte-for-byte test, FR2).
- [ ] AC2: An unmodified document is verified by F3 in 100% of the C1 test set.
- [ ] AC3: A document with ≤ 20% word insertions or deletions is verified by F1 or F2, and the result names the feature and score.
- [ ] AC4: No unrelated document is accepted as owned: 0 matches over all pairs of ≥ 50 unrelated synthetic documents (C1 exit criterion).
- [ ] AC5: An excerpt of ≥ 25% of a document is matched by F2 containment.
- [ ] AC6: Every parameter (stop-list, shingle size 5, window, θ1, θ2) comes from config.

## Affected modules
M2, M7 (ownership part).
