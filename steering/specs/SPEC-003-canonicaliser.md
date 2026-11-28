# SPEC-003: Canonicaliser (M1)

**Status:** done · **Milestone:** C1 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** BRD §2.2 canonicalisation rule, FR2 · Ch3 M1 · D-017

## Problem / user story
As the system, I want one canonical form of any text so that ownership features never depend on whitespace or fingerprints.

## Scope
- In: `canonicalise(text) -> str`: Unicode NFC → every space-like character (Unicode Zs incl. U+00A0 and the alphabet, plus tab) to U+0020 → collapse runs of U+0020 → line endings to `\n` → trim each line → three or more newlines to two (keeps paragraph breaks) → trim the whole text (D-017).
- Out: anything that changes words or punctuation.

## Acceptance criteria
- [ ] AC1: Idempotent: `c(c(T)) == c(T)` (Hypothesis).
- [ ] AC2: Fingerprint-blind: `c(embed(T, P)) == c(T)` for every payload (Ch3 C3 exit criterion; Hypothesis).
- [ ] AC3: CRLF, CR and LF inputs give the same output.
- [ ] AC4: The output contains no alphabet character and no tab.
- [ ] AC5: Paragraph breaks survive as exactly one blank line, so paragraph diff counts (SPEC-012) work.
- [ ] AC6: Zero-width characters (Cf) are not treated as spaces and are left as they are (documented test).

## Affected modules
M1.
