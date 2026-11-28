# SPEC-013: Auditor: change log, compare, trace, verify

**Status:** done · **Milestone:** C3 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** UC-09, UC-10, UC-11, UC-12 · FR15, FR5, FR7

## Problem / user story
As the auditor, I want a read-only view of everything that happened, plus tools to compare versions, trace leaks and check the chain.

## Scope
- In: Change log page: document picker (or all), events newest first (downloads, accepted versions, rejected and cancelled uploads, sign-ups, traces, publishes, resets); version rows show version, user, UTC time, base version, change counts, note, check results, content hash, record hash; filters by user, status and date; 50 rows per page; CSV export (D-007). Compare page: any two versions, highlighted diff, author of each version. Trace page: upload or paste → SPEC-008. Verify chain page: pass, or first broken record.
- Out: editing anything.

## Acceptance criteria
- [ ] AC1: After the main scenario, the log shows Chipo's v1 download, then v2 by Chipo with time, counts, note "Updated budget figure", "all checks passed" and both hashes.
- [ ] AC2: Filters by user, status and date return only matching rows; pagination works past 50 rows.
- [ ] AC3: The CSV has the same columns and rows as the filtered view; export is limited to 10 per hour.
- [ ] AC4: Compare v1 vs v2 shows the highlighted difference and who made v2.
- [ ] AC5: Trace of a leaked v2 copy names the user who downloaded it; an untraceable text shows exactly "Attributed leaker not found".
- [ ] AC6: Verify chain passes after the scenario. After a row is edited directly in the DB, it shows the first broken record.
- [ ] AC7: Users and admins are denied every auditor service function. The auditor can't upload versions or download fingerprinted copies.
- [ ] AC8: No page shows Ko or Kf.

## Affected modules
services, app, M3, M7.
