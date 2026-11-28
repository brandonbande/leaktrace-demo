# SPEC-011: Upload replacement checks

**Status:** done · **Milestone:** C3 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** UC-06, UC-07 · FR13 · Flow 2

## Problem / user story
As the system, I want every replacement upload checked so that only the uploader's own, matching, fingerprinted copy can become a new version.

## Scope
- In: Upload replacement on the document page; `check_upload(doc, file)` running, in this order: same document → fingerprint found → issued to this user → capacity → current version (warn). Rejected attempts are stored as `uploads` rows with reason + check results, plus a log entry.
- Out: summary, confirm and save (SPEC-012).

## Acceptance criteria (each reject path has its own automated test, per the PDF)
- [ ] AC1: An unrelated document → rejected "This does not match the document".
- [ ] AC2: Text pasted into a blank file (no fingerprint) → hard reject "No fingerprint found. Download the current version and edit that copy.", flagged for the auditor. This check runs before the user check.
- [ ] AC3: Bob uploads Chipo's copy → rejected "Copy issued to another user", flagged.
- [ ] AC4: An edited file with < 87 ordinary spaces → rejected "Too short to fingerprint future copies".
- [ ] AC5: Chipo edits v1 after Bob saved v2 → warning "You edited v1; current is v2", and she can continue.
- [ ] AC6: A copy edited normally (Chipo scenario) passes all checks.
- [ ] AC7: Only .txt/.docx up to 2 MB is accepted; anything else gets a plain message and isn't stored.
- [ ] AC8: Uploads are limited to 20 per hour per user.
- [ ] AC9: The user identity comes only from the server-side session, never from the file or the form.

## Affected modules
services, M1, M6, M7, M3, app.
