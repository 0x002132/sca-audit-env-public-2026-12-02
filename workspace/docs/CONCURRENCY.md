# Concurrency: one run, many writers

A run is written by the Lead, every arm, and every subagent at the same time. That is the shared
surface: `<run>/TEAM/ARMS.jsonl`, `<run>/BOARD.jsonl`, one inbox per arm, one lane ledger per arm,
and the derived artefacts (`AXIOMS.md`, `PAIRS.tsv`, `ATLAS.json`, `REPO-GRAPH.*`, `GROUPS.tsv`,
`LESSONS.md`). Without an order, two writers destroy each other's work and the loss is silent.

Measured before the fix (`.state/probe/shared-writers.mjs`: 18 plugins, 64 write sites, 5 of them
read-modify-write): 40 concurrent appends through `writeFileSync(readText(p) + row)` left **1 row**
— 39 lost; 20 concurrent increments of a counter file left **1**; a whole-file `writeFileSync` can be
read mid-truncation. One real instance is already in this workspace's record: two arms wrote the
single run-root `COVERAGE.tsv` and ten rows of `relay-9` vanished until they were re-merged.

## The three primitives

`plugins/dsh-thinking/io.js` (no imports, so any plugin may depend on it without a cycle), re-exported
by `plugins/dsh-thinking/index.js`:

| primitive | what it guarantees | how |
|---|---|---|
| `appendLine(path, row)` | two concurrent appends keep both rows | one `appendFileSync` (O_APPEND) of one line, ≤7 KB; repairs a torn tail first |
| `atomicWrite(path, content)` | a reader sees the old file or the new one, never half | write `*.tmp.<pid>.<rand>` in the same directory, then `renameSync` |
| `lockAcquire(key)` / `withLock(key, fn)` | a compound read-modify-write runs alone | `openSync(lock, "wx")`, body `{key, agent, pid, ts, ttl}`, stale takeover by dead pid or expired TTL, release in `finally` |

`team_claim` is the model-facing half: `action=acquire|release|status|sweep|conflicts`. A refused
acquire is an ordering, not an error — the write queues behind the holder and the refusal names it.
`withLock` returns `{locked: true, holder, out}` instead of throwing, so a tool reports the queue.

## Who writes what, in what order

| artefact | single writer | lock key | order |
|---|---|---|---|
| `<run>/TEAM/ARMS.jsonl` | `team_register` (the check-and-append is one critical section) | `team.registry.<run>` | before any unit is dispatched |
| `<run>/BOARD.jsonl` | any agent, append-only | none (O_APPEND) | any time; it is the live cursor |
| `<run>/TEAM/<agent>.inbox.jsonl` | the sender appends; `clear` rewrites | `inbox.<run>.<agent>` | before the recipient's next turn |
| `<run>/COVERAGE.<lane>.tsv` | the arm that owns the lane | none (one file per arm) | while that arm hunts |
| `<run>/COVERAGE.tsv` | **Lead only**, through the merge tool | `coverage.merge.<run>` | after every lane file is final, before `eval_rows` |
| `<run>/AXIOMS.md` | `axiom_report` | none — derived, deterministic | after the map, before `compose_pairs` |
| `<run>/PAIRS.tsv` | `compose_pairs` | none — derived, deterministic | after `AXIOMS.md`, before an arm picks a pair |
| `<run>/ATLAS.json`, `REPO-GRAPH.*`, `GROUPS.tsv` | `atlas`, `repo_graph` | none — derived | at map time |
| `<run>/LESSONS.md`, `config/technique-ledger.*` | `technique_ledger` | none — derived | at close |
| `<run>/TARGET-TYPE.md`, `PROVENANCE.md`, `ROUND-CLOSE.md` | Lead only | `run.close.<run>` | one at a time; a new derived file is written before the old is retired |
| `.state/plugin-usage.jsonl`, `.state/guard-counters.json` | the hooks | none; counters are temp+rename | any time |

The round's write order follows the flow branches (`AGENTS-FLOW.md`): map → eyes → hypothesis →
mechanism → execution → claim → package → close → next. A branch never writes an artefact the branch
above it has not derived yet: `PAIRS.tsv` without `AXIOMS.md` is a pair typed from memory, and
`COVERAGE.tsv` without final lane files is a merge over a half-written ledger.

## What the detector reports

`team_claim action=conflicts run=<run>` — three witnesses, each one an artefact of a real collision
rather than a timing guess:

- **torn-JSONL** — a `*.jsonl` file whose last byte is not `\n`: an append was interrupted, so the
  next reader either loses the row or parses a fused line.
- **duplicate-id** — the same row id carrying two different `claim=` cells in two lane ledgers: two
  writers edited one row (the `relay-9` shape).
- **live-lock** — a lock held right now, with holder, pid and age; a stale one (dead pid or expired
  TTL) is swept, never waited on.

It prints `found=N live_locks=… jsonl_scanned=… lane_ledgers=…`, so "clean" carries the size of the
scan, and `COLLISION exit=1` / `OK exit=0`.

## Receipts

| what | command | result |
|---|---|---|
| lost rows, old append vs new | `node .state/probe/race.mjs` | `old=1/40 new=40/40`, `reads=70 torn_parses=0`, `counter unlocked=1/20 locked=20/20`, `VERDICT PASS` |
| registry serialised, lock, detector | `node .state/probe/team-claim.mjs` | `accepted=1 refused=1`, `acquired=1 locked=19`, `found=3 torn=true duplicate-id=true COLLISION`, after repair `OK exit=0`, `VERDICT PASS` |
| the live run | `node .state/probe/conflicts-real.mjs` | `found=0 live_locks=0 jsonl_scanned=1 lane_ledgers=15`, `OK exit=0` |

## What is not covered, and why

- `scripts/merge_coverage.py` writes `COVERAGE.tsv` and cannot take a plugin lock. The ordering is
  therefore a rule (Lead-only merge) plus detection: `team_claim action=conflicts` reports the damage
  a second writer does, which is how the `relay-9` loss was found.
- A whole-file artefact is last-writer-wins by content: two `axiom_report` runs on the same map derive
  the same bytes, so the rename cannot interleave a mixed file; a run whose map changed between them
  is a stale-map question (`axiom_report` refuses without `PATHS.tsv`).
- A subagent that writes with its own shell (`>`, `tee`) bypasses every primitive here. The mediation
  hooks refuse the reading forms; the write forms stay possible, and `duplicate-id` / `torn-JSONL` are
  what catch their result.
