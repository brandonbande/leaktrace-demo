# SPEC-006: Keyed 7-byte payload (M4)

**Status:** done · **Milestone:** C2 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** BRD §2.2 HMAC rule, FR3, NFR4 · Ch3 Alg 3.2

## Problem / user story
As the auditor, I want each copy's identifier to carry a keyed tag so that a forged or damaged identifier is detected rather than blamed on someone.

## Scope
- In: `build_payload(version, doc_id16, index16, Kf) -> 7 bytes` = version(1) ‖ doc_id16(2) ‖ index16(2) ‖ HMAC-SHA256(Kf, version‖doc_id16‖index16)[0:2]; `parse_payload(bytes, Kf) -> (doc_id16, index16) | InvalidTag`.
- Out: the optional Reed–Solomon variant (Ch3, C2), which is only built if the owner asks.

## Acceptance criteria
- [ ] AC1: Round trip: `parse_payload(build_payload(...))` returns the same doc_id16 and index16 for all tested values, including 0 and 65,535.
- [ ] AC2: Any single-byte change makes `parse_payload` return InvalidTag (exhaustive over positions, sampled values).
- [ ] AC3: A different Kf gives InvalidTag.
- [ ] AC4: Payloads for 50 recipients of one version are all distinct.
- [ ] AC5: Kf is passed in explicitly and never logged or stored (test).

## Affected modules
M4.
