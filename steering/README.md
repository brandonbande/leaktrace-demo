# Steering

The project's memory. Agents read it before work and update it after.

| File | Holds | Rule |
|---|---|---|
| `product.md` | Brief: problem, users, scope, non-goals, load targets | Changed only by the owner or an accepted decision |
| `architecture.md` | System design | Updated in the same change that alters structure |
| `specs/SPEC-xxx.md` | One feature each, with acceptance criteria | Status moves `draft → approved → building → done` |
| `sprint-plan.md` | Order of specs, milestones | Re-plan by appending |
| `decisions.md` | Why things are the way they are | **Append-only**; supersede, never rewrite |
| `history.md` | What changed, newest first | **Append-only** at the top |
| `test-results.md` | Holdout results as SPEC refs only | Written by the evaluator |
| `holdout/` | Hidden test plan | Agents blocked by deny rules in `.claude/settings.json`; owner edits it in their own editor |
