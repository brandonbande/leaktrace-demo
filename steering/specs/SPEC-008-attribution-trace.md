# SPEC-008: Attribution and leak tracing (M6, M7)

**Status:** done · **Milestone:** C2 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** BRD FR4, FR5, FR6, §3.2 inconclusive rule · Ch3 Alg 3.3 · UC-11

## Problem / user story
As the auditor, I want to paste or upload a leaked copy and learn which version it is and who it was issued to, or a clear abstention.

## Scope
- In: `trace(text, registry, Kf) -> TraceReport`: M1 → ownership cascade (SPEC-004) finds the version → M6 stream → decode every complete block, majority vote per byte, accept if the tag verifies → else cyclic alignment (rapidfuzz) against the expected stream of each recipient of that version → identified only if score ≥ t1 and margin ≥ t2. Each run is stored in `trace_cases` with a log entry. CLI `leaktrace trace <file|->`.
- Out: auditor web page (SPEC-013).

## Acceptance criteria
- [ ] AC1: The correct recipient is named for 100% of unedited copies, for 10 and for 50 recipients (C2 exit criterion).
- [ ] AC2: Unwatermarked text, text whose fingerprint was stripped, and a copy issued to someone outside the version's downloaders all return status inconclusive. 0 false accusations over the C2 test set.
- [ ] AC3: An inconclusive report shows exactly "Attributed leaker not found" and contains no names, indices, ranking or scores. Evidence for the researcher is written only to `trace_cases.evidence` (auditor-only).
- [ ] AC4: No ownership match → "This text does not match any registered document", with no recipient step.
- [ ] AC5: Excerpts (10%, 25%, 50%, 75%) are traced through the alignment path when no complete block survives (tests at each length; the accuracy target is evaluated in SPEC-014).
- [ ] AC6: t1, t2 come from config (provisional until SPEC-014 tunes them).
- [ ] AC7: Tracing a 5,000-word document for 50 recipients takes < 1 s on the dev laptop.

## Affected modules
M6, M7, M3, CLI.
