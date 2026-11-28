---
name: kickoff
description: Start a new project from this template. Use when the user describes a new idea, says "kickoff", "start a project", "new build", or the steering docs still contain <PLACEHOLDER> text. Runs the spec-driven planning phase — brief, design, specs, sprint plan — before any code.
---

# Kickoff — idea to approved specs

Follow `SYSTEM_PROMPT.md` throughout. No application code in this skill; planning only.

1. **Interview (one round, ≤8 questions).** Ask only what you can't infer: users and roles, the daily task each does, must-haves for M1, non-goals, expected users/load, budget/hosting target, personal data held, whether there is an operator/admin side. Offer a sensible default for each.
2. **Brief** → fill `steering/product.md`. Show it; wait for approval.
3. **Design** → fill `steering/architecture.md` (components with CPU/memory limits, domain model, contracts, RBAC permission table, rate limits, data, scaling). If there is an operator side, tailor `steering/admin-console.md`; otherwise delete it and say so. Record real choices as `D-xxx` in `decisions.md`. Show; wait for approval.
4. **Specs** → one `steering/specs/SPEC-xxx-<name>.md` per feature from the template, `Kind: new-feature`, testable acceptance criteria incl. negative and permission paths. Order them in `sprint-plan.md` (M1 = thinnest vertical slice).
5. **Project files** → fill `AGENTS.md` placeholders (name, layout, ports, invariants); set the compose `name:` and a unique port block.
6. **Hand over the test plan.** Tell the user: "Specs are ready. Write your hidden test cases in `steering/holdout/test-plan.md` in your editor — I can't see that folder. Say *build M1* when ready."
7. Add a `history.md` entry. Stop. From here the scope lock applies: no new feature suggestions.
