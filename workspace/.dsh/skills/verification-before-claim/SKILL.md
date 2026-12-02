---
name: verification-before-claim
description: Use when about to say a row is proven, a gate passes, a fix works, or a round is done. Requires the command, its fresh output and the exit code in the same message as the claim; borrowed from obra/superpowers and rewired to this workspace's gates.
area: cross-cutting
language: any
status: proven
sources: ["22f0b463e7a5e579904dd6211a520321035526f7", "audit-loop-v3.md", "gates-are-filters.md", "close_lint.py"]
---

# Verification before claim

A claim of success without a fresh command is a guess with a confident voice.

## When this fires

- Before writing "proven", "fixed", "passes", "done", "aman".
- Before `stop:` in a close.
- After an arm returns "success".
- Whenever the previous run's output is being reused as evidence.

## Mechanism

One claim, one command, one exit code, same message:

```
claim: <sentence>
cmd:   <exact command>
out:   <the line that decides it>
exit:  <0|1|2>
```

If the command did not run in this message, the claim is downgraded to
`pending:` with the command that would settle it. That is cheaper than a retraction
and it is the only form this workspace accepts.

What counts per claim class:

| claim | requires | not sufficient |
|---|---|---|
| row proven | `eval.py --rows` exit 0 with that row id | reading the row |
| gate passes | the gate's own exit code | a lint that checks the linter |
| fix works | the failing test now passes, and failed before | code changed |
| reachable | `reach.py` prints a public path | "it looks public" |
| tool installed | `provision.py verify <tool>` exit 0 | a download log |
| round closed | `close_lint.py` exit 0 with `stop:` | a summary paragraph |
| arm done | VCS diff + gate exit | the arm's own report |

## Procedure

1. Name the claim in one sentence.
2. Name the command that would falsify it.
3. Run it fresh; do not reuse a previous run.
4. Paste the deciding line and the exit code beside the claim.
5. If exit != 0, write the failure, not the intention.
6. Only then write `stop:` or `recommendation:`.

## Detection in a new repo

- A claim word with no adjacent `exit=`, `file:line`, `HTTP`, `sha256` or
  `evidence/` path is unverified text. `scripts/claim_lint.py` flags it.
- A close without `gate:` fails `scripts/close_lint.py`.
- "Should pass", "probably fine", "seems to work" are refused by
  `scripts/hedge_lint.py`.

## Proof

- `python3 scripts/claim_lint.py <draft.md>` exits 0 only when every claim has a
  pointer; a draft with "We found a critical vulnerability" and nothing else
  exits 1.
- `python3 scripts/close_lint.py <close.md>` exits 1 on a missing `gate:` line,
  `exit=0` on a close that carries it.

## Refusals

- Do not claim a gate passes because a script exists.
- Do not claim a test passes because it passed before the edit.
- Do not treat an arm's report as verification.
- Do not write "verified" without the command in the same message.

## Sources

- `obra/superpowers` commit `22f0b463e7a5e579904dd6211a520321035526f7`
  (2026-11-03), `skills/verification-before-completion/SKILL.md` — the iron law
  and the gate function.
- `anthropics/skills` commit `2c5958ecac7cee2b583967a2c4981d0f4a75c579`
  (2026-11-06) — skill packaging shape.
- `docs/audit-loop-v3.md`, `docs/gates-are-filters.md` — which gates are
  authoritative here and what they cannot prove.
- `scripts/claim_lint.py`, `scripts/close_lint.py` — the mechanical form.

## Directive

Run the command, paste the line, write the exit code, then make the claim. If the
command has not run, write `pending:` and the command. Never end on "should".
