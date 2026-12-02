---
name: assumptions
description: Turn a target into falsifiable assumptions before hunting. Use at the start of any audit round, and whenever a claim feels true without the code. Refuses a line with no file:line, no actor, or no falsifier.
status: active
language: any
---

# Assumptions

An assumption is a sentence about **this** target that an execution could prove wrong.
If the sentence survives swapping the protocol name, it is a belief and it stays out.

## Write them

One line per assumption, in `audits/<run>/ASSUMPTIONS.md`:

```markdown
- <claim> (path/to/File.sol:LINE). actor=<who can break it>; breaks-if=<the observation that kills it>.
```

Good: ``pull` debits `_balances[maker][msg.sender]`, so only the app a maker shipped to can spend that balance (src/Aqua.sol:64). actor=app; breaks-if=a caller reaches pull through an app that never checks strategyHash.``

Bad: "External calls can re-enter." — no line, no actor, no falsifier.

Name the victim separately from the actor. If `actor` and the harmed party are
the same address — the signer who set the parameter, the operator who called the
function — write `self-harm=true` on the line: it is a configuration
requirement, not a reportable finding (`AGENTS.md` § "Reportability gate").

## Check them

```bash
python3 scripts/assumptions.py check audits/<run>/ASSUMPTIONS.md --root targets/<target>
```

Exit 1 means at least one line is a belief. Fix or delete it; a refused line does not
enter the run.

## Seed them from the map

```bash
python3 scripts/assumptions.py seed --edges <run>/EDGES.tsv --target targets/<target> --out <run>/ASSUMPTIONS.tsv
```

The seed fills `ref=` from the edge site and leaves `actor=`, `state=`,
`falsifier=` empty on purpose: those three are the work.

## Rules

- One assumption per line; no paragraph that hides three claims.
- The `ref=` must be a line you opened, inside the target checkout.
- An assumption without a falsifier is a hope.
- When a test refutes an assumption, keep the line and mark it `refuted at <date> (poc/<file>)` — the record is the value.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
