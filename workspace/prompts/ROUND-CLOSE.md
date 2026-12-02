# Closing a round: there is no "complete audit"

This file applies to **every** target and every round. It is not a report about one
project. `docs/audit-loop-v3.md` remains the only definition of a unit, a verdict
and a gate; this is the shape a close must take and the claims it may not make.

## The claim that is never allowed

"Complete audit", "round complete", "audit finished" and their translations are
refused. An audit is a bounded examination with declared gaps. The strongest true
sentence is:

> examined rows R1–Rn, gate exit 0, gaps G1–Gm with tickets.

A green test suite is not coverage. A passing probe is not a proof. "No exploitable
bug" is a **negative result**, and a negative is only as good as the rows behind it.

## Why a round ends in "skip"

A skip is a cost decision, not a fact. It appears when the next test is expensive,
the current evidence is comfortable (suite green, no crash), and the model prefers a
clean narrative to an unfinished row. The three usual shapes:

1. **The next test needs a harness that does not exist yet** → that is `blocked`
   with `ticket=<harness>`, never `skipped`.
2. **The grid was small and the result was clean** → that is a bounded claim:
   "no violation in grid G (axes and ranges named)".
3. **The remaining surface is integration, not the file under test** → that is a new
   row set, not a reason to stop.

A skip that names no ticket is a gap disguised as a conclusion, and the gate treats
it as one.

## The close format (all fields required)

```
rows_total=.. converted=.. analysed=.. blocked=.. untouched=..
gate: <command>  -> exit 0
gaps: G1 <what> ticket=<...>; G2 <what> ticket=<...>
stop: <gate> exit=0, gaps declared
```

Every row: `surface(file:line) | archetype | mechanism=M<id> | attempt={...} |
evidence | verdict | claim`. A row with no `attempt` set is `untouched`, whatever
the prose says. `refuted` needs `attempt=` and `defeat=file:line`; `blocked` needs
`ticket=`; `converted` needs an executed test, a negative control and a screenshot
where the surface is a page.

## Turning prose into rows

Each elimination sentence becomes a row, not a conclusion:

| prose shape | row |
|---|---|
| "the delta is floored, rounding favours the pool" | that line, `analysed`, `attempt={dust, full exit, parameter sweep}`, `why=<direction>` |
| "the fee is deducted before the state write" | that line, `analysed`, `guard=<line>`, `attempt={fee-on-deposit, claim}` |
| "branch conserves in = gain + fees" | that branch, `analysed`, `attempt={in/out equivalence}` |
| "real but not reachable because a role check exists" | `analysed` + `CLAIMS.parked.tsv` row with score and the reachability gate named |
| "did not run X" | `blocked`, `ticket=X harness` |

A mechanism id comes from `config/defi-mechanisms.tsv` (or the target-type
catalogue), so two rounds can be compared by mechanism rather than by adjective.

## Checks

`scripts/close_lint.py <report.md>` fails on: a "complete" claim, `skipped` without
`ticket=`, a menu phrase, a missing coverage line, a missing gate exit, a missing
gap list, or a missing `stop:` line. `scripts/directive_lint.py` covers the same
files for choice-shaped sentences; `scripts/hedge_lint.py` covers "maybe" prose.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause. Deleting that sentence is a defect.

## A skip is a row, not a paragraph

A close never contains a prose list of what was left out. Each skipped site becomes a
row with a verdict, so the next reader can act on it:

| what was skipped | verdict | required field |
|---|---|---|
| harness or fixture missing | `blocked` | `ticket=<fixture name>` |
| the site is real but the grid is small | `converted` with a bounded claim + `boundary=` | negative control |
| the surface opens new rows nobody has read | `untouched` rows, one per site | `actor= path= guard= why=` |

"There was no time" is not a verdict. "Equivalent swap path not fuzzed" is a `blocked`
row whose ticket names the fuzz target; writing it in prose leaves the next auditor
with nothing to run.

## A close recommends, it does not ask

The last line states one action and who takes it. It never requests permission.

```
recommendation: next=run vaults rebalance grid (harnesses/templates/foundry) owner=lead
```

Banned in a close: "say go", "go ahead", "let me know", "bilang saja", "kalau mau
lanjut", "kabari", "mau lanjut?", any sentence whose purpose is to obtain approval.
The operator's approval is not a dependency; the gate exit is.

## Keep the honesty that is already there

A grid result is "no violation in this grid", not "proved safe". A claim that depends on
a build flag names the flag (`--build-env mainnet`) and what breaks if the mapping
changes. The dependency is a sentence in the close, and it is a row in `gaps:`.

## Limits are rows; an ambiguous invariant is a reformulation

A limits section is required — a close without one is a close that hides its own
bounds. It is still not prose. Every limit names the row it bounds:

```
- sample size 200/test because tick math times out at 2 000 (measured 612 s): row=CL-11
- compute_swap_step not fuzzed with a token-sum invariant: ambiguous across two assets;
  replaced by price invariant (reserves ratio + product never falls): row=CL-12 next=run
```

"I deliberately stopped because the invariant is ambiguous" is a formulation defect.
The invariant is the thing to change: state it in the numeraire (price monotonicity,
reserve product, round-trip profitability) and continue. A stop is only ever a gate
result, written `stop: <gate> exit=<code>`.

Template: `harnesses/templates/move/swap_price_invariant.move.tmpl`.
