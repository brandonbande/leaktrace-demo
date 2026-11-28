# SPEC-015: Reset demo and seed data

**Status:** done · **Milestone:** C4 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** UC-13 · NFR5

## Problem / user story
As the admin, I want to put the demo back to its starting state before each presentation.

## Scope
- In: seed file `config/seed.toml` (admin, auditor, "Council Budget Memo" registered as v1 and published); `reset_demo` service + Admin button with a typed confirmation ("RESET"); the reset clears all tables, re-seeds, and starts a new chain whose genesis entry records the reset time and actor. CLI `leaktrace reset` for local DBs.
- Out: keeping old chains after a reset (an exported CSV is the record).

## Acceptance criteria
- [ ] AC1: After reset: exactly the seeded accounts, one published document at v1, and one log entry (genesis).
- [ ] AC2: The confirmation must be typed; any other input does nothing.
- [ ] AC3: Only the admin can reset (service test).
- [ ] AC4: Two resets give identical document content and features (deterministic seeds).
- [ ] AC5: Verify chain passes right after a reset.

## Affected modules
services, M3, app, CLI.
