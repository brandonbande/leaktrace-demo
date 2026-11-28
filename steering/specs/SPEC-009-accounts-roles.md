# SPEC-009: Accounts, login and roles

**Status:** done · **Milestone:** C3 · **Owner:** Bee · **Kind:** new-feature
**Traces to:** UC-01, UC-02 · FR9, FR10 · D-011, D-013, D-014

## Problem / user story
As a user, I want to sign up and start right away; as admin or auditor, I want to log in to my own screens.

## Scope
- In: Streamlit Sign up / Log in / Log out; service functions `sign_up`, `log_in`, `log_out`; Argon2id; random unused index16 at sign-up (`recipients`); seeded admin and auditor (passwords from secrets); permission table `leaktrace/services/permissions.py`; DB-counted rate limits; session revalidation on each rerun; sign-up log entry.
- Out: password reset, e-mail verification, 2FA (D-011).

## Acceptance criteria
- [ ] AC1: Sign-up with name, email and password (≥ 10 chars, not in a common-password list) creates an active user, logs them in and shows every published document.
- [ ] AC2: An already used email → "An account with this email already exists." A weak password → a message saying what's needed.
- [ ] AC3: A wrong email or password → the same generic "Email or password is incorrect."
- [ ] AC4: Admin sees the Admin page, auditor sees the Auditor pages, and a user sees neither (pages hidden *and* service calls denied).
- [ ] AC5: A table-driven test calls every service function as anonymous, user, admin and auditor and asserts exactly the permissions in `architecture.md` §6.
- [ ] AC6: The 11th failed login for one email within 15 min and the 6th sign-up within an hour from one session are refused with "Too many attempts, try again in N minutes".
- [ ] AC7: Bumping a user's token_version ends their session on the next rerun.
- [ ] AC8: index16 is unique and random; the index→name link is readable only through auditor service functions.

## Affected modules
services, app pages, M3.
