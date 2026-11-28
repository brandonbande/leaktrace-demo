# SPEC-010: Register, publish and download (web)

**Status:** done · **Milestone:** C3 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** UC-03, UC-04, UC-05 · FR1, FR3, FR11

## Problem / user story
As the admin, I want to register and publish a document; as a user, I want to download my own fingerprinted copy of the current version.

## Scope
- In: Admin page: upload .txt/.docx → register (SPEC-005), list documents, Publish toggle. Documents page (user): published documents with current version number and date; format picker (.docx/.txt); download via `st.download_button`, built with SPEC-006/007; each download logged.
- Out: upload replacement (SPEC-011).

## Acceptance criteria
- [ ] AC1: A registered document shows as v1 with a date. Under 87 spaces → "This document is too short to fingerprint (needs about 90 words)."
- [ ] AC2: Publishing makes it appear in every user's list at once; the publish is logged.
- [ ] AC3: Unpublished documents are invisible to users (page and service).
- [ ] AC4: Each download embeds the payload for (current version's doc_id16, user's index16) and writes `downloads` + a log entry with copy hash.
- [ ] AC5: Two users downloading the same version get different files; one user downloading twice gets identical text.
- [ ] AC6: Admin and auditor can't download fingerprinted copies (service denies).
- [ ] AC7: Common task: user logs in → document → Download in ≤ 3 clicks.

## Affected modules
app pages, services, M3–M5.
