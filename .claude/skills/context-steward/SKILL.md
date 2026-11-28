---
name: context-steward
description: Saves tokens by managing the conversation context. Use when the user switches topic or area of focus (new feature, different service, unrelated question), when the conversation has grown long (many turns, big tool outputs, or Claude Code warns about context), after finishing a task, or when the user says "clear", "compact", "new topic", "switch to". Writes a short handoff to disk, then tells the user to /clear (topic switch) or /compact with a focus line (long context).
---

# Context Steward

Claude cannot run `/clear` or `/compact` itself — only the user can. Your job is to make
both cheap and lossless: persist what matters, then hand the user the exact command.

## 1. Detect the situation (every prompt)
| Signal | Action |
|---|---|
| New prompt is about a different spec, service, or unrelated problem than the last few turns | **Topic switch** → §2 |
| Claude Code's context warning, many large tool outputs, or > ~25 turns on one task | **Long context** → §3 |
| Same topic, context fine | Do nothing. Don't mention this skill. |
| Unsure whether it's a switch | Assume it's a continuation; don't interrupt. |

Small side questions (a one-line answer) are not a switch — answer them and stay put.

## 2. Topic switch → handoff + /clear
1. Write/overwrite `steering/session-handoff.md` (≤ 40 lines):
   ```
   # Handoff — YYYY-MM-DD HH:MM
   ## Was working on: SPEC-xxx / <area>
   ## State: done / in progress / blocked
   ## Files touched: path — why
   ## Next steps: 1. … 2. …
   ## Gotchas learned: (non-obvious facts not in steering docs)
   ```
2. If a real decision or change happened and isn't recorded, add it to `decisions.md` / `history.md` first.
3. Reply with exactly:
   > Switching to **<new topic>**. Handoff saved to `steering/session-handoff.md`.
   > Run `/clear`, then paste: `<one-line restated new request>`
4. Do **not** start the new task in this context (that wastes the tokens you're trying to save), unless the user says "just do it".

## 3. Long context → /compact with focus
1. Update `steering/session-handoff.md` as above (it survives even a bad summary).
2. Reply with:
   > Context is long (~N tokens). Run:
   > `/compact Keep: SPEC-xxx goal, files <a,b,c>, current failing test <x>, next step <y>. Drop: exploration output, resolved errors.`
3. Then continue only once the user has compacted, or if they decline.

## 4. Start of a fresh session
If `steering/session-handoff.md` exists and the user's request continues it, read it first instead of re-exploring the repo. Delete its contents once the task it describes is done.

## 5. Habits that keep context small (always)
- Read file ranges, not whole files; grep before reading.
- Don't re-read files you just edited. Don't paste large outputs back to the user.
- Pipe noisy commands through `| tail -50` or `| grep`.
- Delegate broad searches to a subagent so only the conclusion lands in context.
