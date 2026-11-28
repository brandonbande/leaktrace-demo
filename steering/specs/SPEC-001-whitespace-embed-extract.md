# SPEC-001: Whitespace embed and extract (base method)

**Status:** building · **Milestone:** C0 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** BRD FR3, FR4, NFR1, NFR3 · Ch3 §3.4.1 A1–A3, A5 · D-015

## Problem / user story
As the researcher, I want a Python reproduction of the base five-space whitespace method [5] so that the fingerprint layer rests on a verified implementation.

## Scope
- In: `embed(text, payload_bytes) -> text` and `extract(text) -> symbols` / `decode_blocks(symbols) -> list[bytes]` (M4 core, M6); alphabet profile and symbol↔bit mapping read from `config/leaktrace.toml`; capacity check; overhead measurement; reference-oracle parity test.
- Out: HMAC payload layout (SPEC-006), file formats (SPEC-007), recipient alignment (SPEC-008).

## Acceptance criteria
- [ ] AC1: For every text with ≥ 87 U+0020 and any payload, `decode_blocks(extract(embed(T, P)))` contains P in every complete block (Hypothesis, ≥ 1,000 generated texts + the fixed test texts).
- [ ] AC2: `len(embed(T, P)) == len(T)` and every character that is not U+0020 is unchanged, position for position.
- [ ] AC3: The k-th U+0020 becomes `stream[k mod |stream|]`, where stream = separator ‖ payload symbols (Innamark order, D-025; Ch3 Alg 3.2 line 5 writes payload ‖ separator, which is the same cycle shifted by one).
- [ ] AC4: `extract` ignores U+0020 and every character outside the alphabet; spaces an attacker inserts don't change the stream.
- [ ] AC5: Fewer than 87 U+0020 → `InsufficientCapacity`, nothing embedded.
- [ ] AC6: Input already holding an alphabet character → `AlreadyFingerprinted` (never double-mark).
- [ ] AC7: Tabs, NBSP (U+00A0), double spaces, CRLF and leading/trailing spaces are covered by tests; each behaviour is written in the test name and in `decisions.md` if it's a choice.
- [ ] AC8: Byte overhead = 2 bytes per replaced space in UTF-8 (measured, test asserts).
- [x] AC9: Oracle parity: output equals the reference Innamark output byte for byte. Met by the known-answer test on Innamark's published sample (`tests/test_reference_sample.py`, D-025); the live-CLI variant `pytest -m oracle` (needs a JVM and a patent licence) remains optional. Any deviation is recorded as a decision, never silently accepted.
- [ ] AC10: Changing the alphabet profile in config (e.g. a fallback from the 17 candidates) needs no code change.

## Contract
- `leaktrace.fingerprint.embed`, `leaktrace.extract.extract`, `leaktrace.extract.decode_blocks`; `Alphabet` loaded from config.

## Non-functional
- 5,000-word text embeds in < 50 ms. No I/O, no keys.

## Affected modules
M4, M6, config.

## Open questions
- Confirm [5] = Innamark and its character set (D-015).
