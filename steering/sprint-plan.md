# Sprint Plan — Leak-Tracing Demo System

**Status:** approved design · specs drafted 2026-11-28 · Milestones = PDF cycles (D-005)
Each cycle ends with its exit criterion met, tests green, a tagged commit and a supervisor review (Ch3 §3.4.3).

| Cycle | Specs | Goal | Exit criteria |
|---|---|---|---|
| C0 | SPEC-001, SPEC-002 | Reproduce the base five-space method; channel survival matrix | extract(embed(T, P)) = P for 100% of test texts; character count unchanged; Word keeps all five spaces after save; matrix complete |
| C1 | SPEC-003, SPEC-004, SPEC-005 | Ownership layer + registry (UC-04, UC-12; CLI register, verify-chain) | v1 verified as owned in 100% of cases; no unrelated document accepted; chain check passes and catches an edited row |
| C2 | SPEC-006, SPEC-007, SPEC-008 | Fingerprint layer + tracing (CLI distribute, trace) | Correct recipient for 100% of unedited copies (10 and 50 recipients); no false accusation |
| C3 | SPEC-009 … SPEC-013 | Streamlit web demo (UC-01…03, 05–12) | Every Flow 2 reject path has a passing test; saved versions contain none of the five spaces; canonical(original) = canonical(every copy) |
| C4 | SPEC-014, SPEC-015, SPEC-016, SPEC-017 | Evaluation harness, reset, hosting (UC-13, full scenario) | Seeds reproduce results exactly; main scenario + 5 control cases pass on the hosted demo |

Order inside a cycle follows the spec number. Start with "build C0".

Re-plans are appended below with a date and reason.
