---
name: loop-engineering
description: Use when an audit must keep going after a reply, when a round "finishes" and nothing resumes, or when someone proposes installing another agent harness (ralph, DeepCode, claw, evo) to fix stopping. Designs the outer loop as a file-driven driver, not a closing sentence.
area: cross-cutting
language: any
sources: ["loop-engine.md", "loop_next.py", "harness-v2", "gates-are-filters.md"]
status: proven
---

# Loop engineering

A reply ends the turn. The runtime waits for a human. Nothing in a closing
sentence changes that: removing the closing moves the boundary, it does not
remove it. What continues work is an **outer loop** that reads state from files
and sends the next objective when nobody is talking.

## When this fires

- A round closes and no work resumes.
- The agent writes "next I will ..." and stops.
- Someone wants to install a harness (ralph-loop, DeepCode, claw, evo) to fix it.
- `LOOP.jsonl` is empty while rounds are "done".

## Mechanism

Two loops, one owner each:

| loop | owner | unit | ends when |
|---|---|---|---|
| inner | the model | one tool call | the turn is over |
| outer | a driver process | one objective | the artifact says stop |

The outer loop is a function of files, never of the model's opinion:

```
objective -> act -> artifact -> gate exit -> LOOP.jsonl -> next objective
```

Invariants:

1. **Objective is immutable** for the round; a new objective is a new round.
2. **Verifier is external** (`eval.py`, `close_lint.py`, `map_gate.py`) — the
   model may not declare its own pass.
3. **State lives in files** (`LOOP.jsonl`, `coverage.tsv`, `.state/loop.stop`),
   so a fresh context can resume.
4. **Budget is counted**, not felt: max rounds and stagnation run-length.
5. **Two ways to go quiet**, both explicit: `.state/loop.stop` (stalled or
   budget) and `.state/loop.done` (driver returned done).

## Procedure

1. `python3 scripts/loop_next.py --run <run> --record` — one objective, plus
   `continue`/`stop` and the measured reason.
2. Do that objective; write the artifact it names.
3. Run its gate; paste the exit code into the close.
4. Close with the machine fields, not a question:
   `rows_total=… converted=… analysed=… blocked=… untouched=…`,
   `gate: <cmd> -> exit 0`, `gaps: G1 ticket=…`,
   `recommendation: next=<action> owner=<who>`, `stop: <gate> exit=<code>`.
5. `--record` again. Three identical objectives write `.state/loop.stop`; that is
   the anti-spin rule, and it lives in the driver, not in the model.

## Detection in a new repo

- Heartbeat: `.opencode/plugins/harness-v2/index.ts:338` (`HARNESS_LOOP_MS`,
  default 300 s), tick at `:481`, stall guard at `:504`.
- Driver: `scripts/loop_next.py`; contract in `docs/loop-engine.md:27-61`.
- If the plugin fails to load, the heartbeat does not exist. Check
  `~/.local/share/opencode/log/opencode.log` for `failed to load plugin` before
  blaming the model for stopping.

## Installing what other people built

Read the code, then choose the smallest surface:

| thing | how it installs here | verdict |
|---|---|---|
| skill (`SKILL.md`) | copy the folder to `.opencode/skills/<id>/`, add to `config/skill-dispatch.json`, run `skill_contract_lint.py` | adopt if it names a mechanism, not a gate |
| plugin (TypeScript) | `.opencode/plugins/<id>/index.ts` + reload | adopt only if it adds a gate or a tool |
| MCP server | `opencode.jsonc` `mcp` entry, `enabled: false` until reviewed | adopt only if it serves data |
| full harness (ralph, DeepCode, claw, evo) | not installable as a second runtime | borrow the pattern, never the runtime |

Measured 2026-11-14 (GitHub stars / last push): `obra/superpowers` 317,215 /
2026-11-03, `anthropics/skills` 194,112 / 2026-11-06, `vercel-labs/skills`
39,257 / 2026-11-12, `HKUDS/DeepCode` 16,844 / 2026-11-02,
`cobusgreyling/loop-engineering` 11,766 / 2026-11-13,
`algorithmicsuperintelligence/openevolve` 7,775 / 2026-11-08,
`Human-Agent-Society/reef` 7,816 / 2026-11-13, `UfoMiao/zcf` 6,069 /
2026-10-29, `disler/claude-code-hooks-mastery` 3,974 / 2026-03-04,
`jennyzzt/dgm` 2,506 / 2025-08-13, `tickernelz/opencode-mem` 1,858 /
2026-11-09, `valkor-ai/loom` 1,496 / 2026-11-10,
`vercel-labs/ralph-loop-agent` 846 / 2026-09-16, `pskoett/self-improving-agent`
790 / 2026-10-22.

Why they are not installed: each one defines its own completion criterion, and
a second criterion is a competing gate. `AGENTS.md` already owns severity,
coverage and the close; a foreign loop would sit beside it and disagree.

## Proof

- `scripts/loop_next.py --run <run>` prints one objective and `exit=0` (continue) or `exit=2` (stop).
- A close without `stop:` fails `scripts/close_lint.py`; a close with a question
  fails it too.
- Stagnation is testable: record the same objective three times and
  `.state/loop.stop` appears.

## Refusals

- Do not claim a round is complete; there is no complete audit.
- Do not let the model write `.state/loop.stop` to end work it dislikes.
- Do not install a second harness to compensate for a plugin that failed to
  load.
- Do not add a "keep going?" question; that is a permission loop.

## Sources

- `docs/loop-engine.md:27-61` — the contract this skill implements.
- `scripts/loop_next.py` — the driver; exit 0 continue, 2 stop.
- `.opencode/plugins/harness-v2/index.ts:338,481,504` — heartbeat, tick, stall guard.
- Measured 2026-11-14: `cobusgreyling/loop-engineering` 11,766★,
  `HKUDS/DeepCode` 16,844★, `vercel-labs/ralph-loop-agent` 846★,
  `algorithmicsuperintelligence/openevolve` 7,775★, `jennyzzt/dgm` 2,506★.
- `docs/gates-are-filters.md` — why a second completion criterion is refused.

## Directive

Read `loop_next.py` output, do the objective, run its gate, write the fields,
record, repeat. If the driver is not running, fix the plugin or the timer; do
not write a closing paragraph and call it a stop.
