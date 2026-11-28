# SPEC-012: Change summary, confirm and new version

**Status:** done · **Milestone:** C3 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** UC-06 steps 4–7, UC-08 · FR12, FR14 · Flow 3

## Problem / user story
As a user, I want to see exactly what I changed and add a note before my edit becomes the new version.

## Scope
- In: diff of canonical upload vs the version downloaded (and vs current, when stale): word added/deleted counts, paragraph added/deleted/changed counts, list of changed numbers and dates ("$1.2m → $1.5m"), full text with additions in green and deletions struck through in red. Required note → Confirm / Cancel. Confirm: strip the fingerprint (M1) → F1/F2/F3 → one transaction: new version (new doc_id16, base_version_id) + upload row + log entry → "vN saved". Cancel → logged "cancelled", nothing stored. Pending uploads expire after 15 min. "My history" page.
- Out: auditor compare page (SPEC-013, reuses this diff).

## Acceptance criteria
- [ ] AC1: Chipo scenario: deleting one section, changing "$1.2m" to "$1.5m" and adding a sentence shows 1 paragraph deleted, the added words, and "$1.2m → $1.5m".
- [ ] AC2: Confirm without a note is blocked with "Add a short note describing your change."
- [ ] AC3: The saved version contains none of the five alphabet spaces (FR12, C3 exit criterion).
- [ ] AC4: Cancel stores no version; an `uploads` row with status cancelled and a log entry exist.
- [ ] AC5: Stale case: the summary shows changes against both the downloaded and the current version.
- [ ] AC6: After save, every user's next download is of the new version.
- [ ] AC7: Document text in the highlighted view is HTML-escaped (test with `<script>` in the text).
- [ ] AC8: A pending upload older than 15 min can't be confirmed ("This upload expired, please upload again").
- [ ] AC9: "My history" shows only the user's own uploads, with status, version and note.

## Affected modules
M7 (diff), M1, M2, M3, services, app.
