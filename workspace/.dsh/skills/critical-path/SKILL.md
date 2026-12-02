---
name: critical-path
description: Use before any claim is written — start from the value exit, keep only the four shapes that can be critical (steal, permanent lock, bad debt, protection loss), park anything that cannot move funds or authority, and prove it with the victim's delta plus a control.
area: cross-cutting
language: solidity
status: draft
sources: ["docs/target-type-and-maps.md", "config/defi-mechanisms.tsv", "docs/audit-loop-v3.md"]
---

# critical-path

Severity is chosen at the start, not written at the end. This skill keeps a round on
the four shapes that can be critical and refuses the rest before a PoC is built.

## When this fires

- A value exit exists: `transfer`, `transferFrom`, `mint`, `burn`, `withdraw`,
  `redeem`, `liquidate`, `swap`, `bridge`, `execute`, `upgrade`.
- The target holds other people's assets, debt, or authority.
- A candidate is about to be written as "medium/low" — the shape was never chosen.

## Mechanism

A candidate is critical when one of four shapes holds under a state the actor can
reach. All four are the same failure: the check and the execution disagree about
whose state it is.

| shape | invariant it breaks | proof that pays |
|---|---|---|
| steal | value leaves without a matching debit | victim balance before/after, same block, no approval |
| permanent lock | no exit path remains for the owner | every exit reverts or is gated by an actor who cannot act |
| bad debt | debt exceeds collateral after the protocol's own liquidation | protocol balance after liquidation, shortfall > 0 |
| protection loss | a guard the code claims to enforce is bypassed | the guarded action executes while the guard says it must not |

Every other shape is parked: a 1-wei rounding, a centralisation note with no fund
movement, a gas inefficiency, a missing event.

## A lock is a universal claim (do this before any freeze row)

A revert proves a precondition, never a permanent state. Before writing
`unreachable`, `frozen`, `permanent lock` or `no public path`, enumerate the
removers of the state, not the call sites of one function:

1. `rg -n "<storage field>"` and list every `add`, `remove`, `take`, `merge`.
2. For each removal helper, read its **signature**, not its call site: a
   `fun take_asset<CoinType, T>` removes whatever type the caller supplies.
3. Instantiate the generic at the type the claim needs (the reward coin, the
   third key) and run that call. A helper that drops the key when the remaining
   balance is zero refutes the lock.
4. Record `removers=<fn@line, fn@line, ...>` in the row `claim=` and give one
   attempted call per remover. No `removers=` means no `converted` row: the
   row stays `analysed` with the enumeration in `why=`.

Receipt: a Cetus vault row claimed `finalize_exit` unreachable because
`bag::remove` was "only instantiated for A/B" (`vaults.move:2910,2933`); `:2933`
sits inside `take_harvest_asset_by_amount<CoinType, T>` and `:2937-2940` removes
the key at zero balance, so `flash_loan_all<RewardCoin, PoolCoin>` empties it.
The row is now refused by `eval.py`: `freeze/lock claim without removers=`.

## Procedure

1. **Name the exit.** One function, one line, where value or authority leaves.
2. **Name the owner.** Whose balance or authority changes, and which actor must not
   be able to cause it.
3. **Pick the shape.** One of the four; otherwise park the row with a score.
4. **Build the precondition.** Balances, shares, allowance, oracle price,
   timestamps, role set. This is `attempt=`.
5. **Run it.** Executed test at full trace, then the same test with the defect
   removed; the delta must vanish.
6. **Score.** 5 when the loss is unbounded or the lock permanent, 4 when bounded but
   real. 3 and below go to `CLAIMS.parked.tsv` via `priority_gate.py --park`.

## Detection in a new repo

1. `python ./scripts/code_map.py --root <repo> --out maps/<name>`, then read
   `PATHS.tsv` for the exit names above.
2. For each exit, read the guard on that path and the guard on the admin path; take
   the role set from `PURPOSE.tsv`, not from a `require` line.
3. Write one `SITES.tsv` row per exit. A row with no value exit is outside this
   skill.

## Proof

A critical claim carries: the invariant as an equation or a recomputable sentence;
the actor and why it is unprivileged (role set, not a guard line); the state delta
in units; the control that removes the defect and shows the delta vanishing; and the
gate exit (`eval.py --rows` or `map_gate`), never a green suite.

Runners: `forge test -vvvv`, `sui move test`, `cargo test`, `go test`,
`bash scripts/harness_doctor.sh` to see which exist. A missing runner is
`blocked: ticket=<harness>`, not a skipped row.

## Refusals (precondition)

A revert is not a finding. Do not write `converted` when the harm exists only
because a documented step was skipped: run that step once (`recovery=`), and if
it succeeds, the row is `refuted` or `analysed`. `report_generator.lint_report`
refuses an impact whose only content is an abort, and `eval.py` refuses a
freeze claim without `removers=` and `recovery=`.

## Refusals

- "Anyone can call it" without a value or authority delta is design, not a bug.
- "The owner could rug" without a code path that moves value is a note; park it.
- "Rounding is imprecise" without a direction and a measured loss is noise.
- A guard cited as a refutation is a condition; only `attempt=` plus
  `defeat=file:line` closes the row.

## Sources

- `docs/target-type-and-maps.md` — type table and V1–V24 mismatch rows.
- `config/defi-mechanisms.tsv` — 26 mechanisms with invariant, exploit and control.
- `docs/audit-loop-v3.md` — row, verdict and gate definitions.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.
