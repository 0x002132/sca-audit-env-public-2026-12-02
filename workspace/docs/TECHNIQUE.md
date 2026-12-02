# Technique — which instrument actually converts, measured

An audit round is a set of instruments (window, differential, capability, quote, history, execution,
invariant) and a set of rows. The question "which technique should staff the next unit" is answered
from the ledgers, not from habit: `technique_ledger`
(`plugins/dsh-technique/index.js`) classifies every historical row onto one controlled vocabulary and
prints the yield.

## Vocabulary

`window` · `differential` · `capability` · `quote` · `history` · `execution` · `invariant` —
plus `non-hunt` (scope, declaration, getter, interface rows) and `unclassified`.

A row is classified from its `archetype` and its claim text; `unclassified` is the share of rows whose
wording names no instrument, so the vocabulary's own gap is a number instead of an impression.

## Measured (2026-11-25, `action=build`)

`runs=40  rows=7,783  converted=48 (0.62%)`, written to `config/technique-ledger.{json,tsv}`:

| technique | rows | converted | yield | runs | mean evidence | status |
|---|---|---|---|---|---|---|
| window | 226 | 5 | 0.0221 | 24 | 3.09 | pays |
| invariant | 1,191 | 25 | 0.021 | 38 | 1.81 | pays |
| execution | 87 | 1 | 0.0115 | 16 | 2.54 | pays |
| unclassified | 2,363 | 17 | 0.0072 | 36 | 1.93 | pays |
| non-hunt | 2,924 | 0 | 0 | 19 | 1.01 | not-a-hunt |
| quote | 313 | 0 | 0 | 21 | 1.78 | dead-weight |
| capability | 301 | 0 | 0 | 29 | 2.41 | dead-weight |
| differential | 277 | 0 | 0 | 26 | 2.18 | dead-weight |
| history | 101 | 0 | 0 | 9 | 2.06 | unproven |

Reading: `window` and `invariant` are the only instruments that pay per row, and `window` pays at the
highest mean evidence. `quote`, `capability` and `differential` carry 891 rows and zero conversions on
this history: they are closure instruments (they defeat a claim) before they are finding instruments,
so staffing a round with them alone produces refutations. `unclassified` at 30.4% is the vocabulary
gap, and it converts too — a row whose instrument is unnamed is not a row without an instrument.

## Actions

| action | prints |
|---|---|
| `build` | the table above, written to `config/technique-ledger.{json,tsv}` |
| `show` | the table with the dead techniques and the unclassified share called out |
| `next run=<run>` | the technique that has converted and this run has not staffed; when every converting technique is staffed it says so and prints `group_next` — the gap is then a group or an unread component, not another instrument |
| `lessons run=<run>` | writes `<run>/LESSONS.md`: every refuted row's `defeat=<file:line>` grouped by technique, so the next arm inherits the kill rules instead of repeating them |

Measured `next` on `audits/relay-critical-20261125`: `rows=199 techniques_used=execution,differential,capability,quote,invariant,window`
→ *"next technique: none unstaffed — every technique that has ever converted is already in this run,
so the gap is a GROUP or an unread component, not another instrument"*, then the `group_next` line and
the instrument rule (≥2 instruments per round, two live arms never share a mode).

Measured `lessons`: `rows=199 lessons=60 techniques=7` (unclassified 21, capability 17, window 10,
quote 5, differential 4, invariant 2, execution 1), each line
`- \`LR-01\` defeat=\`RelayHub.sol:259\` - mechanism=M12 novelty=novel actor=unprivileged-eoa path=… why=…`.

## Rules

- A technique with many rows and no conversion is dead weight, not a habit: the table says which.
- Two live arms never share a mode (`team_register` refuses it), and one round staffs at least two
  instruments — six arms in one instrument produced 60 rows and 0 claims.
- A round is not closed by adding an instrument; it is closed by a group read or a pair derived (see
  `docs/PAIRS.md`, `docs/REPO-GRAPH.md`).

## The recent window (window_days, default 7)

A lifetime yield hides the generation it belongs to. `technique_ledger` splits every technique by the
mtime of each run's `COVERAGE.tsv` and prints `recent=<converted>/<rows>` beside the lifetime columns, with
four statuses instead of two: `pays-recent` (converted inside the window), `pays-stale` (its conversions
all predate the window), `dead-weight` (60+ rows, zero lifetime and zero recent conversions) and
`unproven`.

Measured 2026-11-26 over 41 runs / 8,683 rows / 61 converted (0.70 %):

    execution      113   3  0.026   2/102   pays-recent
    window         310   7  0.023   7/302   pays-recent
    invariant     1287  27  0.021  11/935   pays-recent
    unclassified  2791  21  0.007  20/2679  pays-recent
    differential   366   2  0.005   2/364   pays-recent
    capability     440   1  0.002   1/438   pays-recent
    quote          342   0  0.000   0/305   dead-weight
    history        107   0  0.000   0/107   dead-weight

The correction is the point: the earlier table called `capability` (0/301) and `differential` (0/277) dead
weight, and both have converted since (1/440 and 2/366) — the old label was a snapshot of a younger ledger.
`quote` and `history` are still zero across 449 rows, which is a measured reason to re-instrument them
rather than a memory of one round. `next` ranks unstaffed techniques by RECENT yield and names the staffed
ones that went quiet (`staffed but quiet in the last 7d: …`), so a run does not repeat an instrument that
stopped paying just because it paid once.
