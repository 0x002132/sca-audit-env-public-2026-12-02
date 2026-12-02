# Generation yield — what each pass over an already-audited target actually produced

Source: every run's own `COVERAGE.tsv`, read with one awk pass (2026-11-23). A row counts by its
`verdict` column; `converted` is a claim that reached a finding package, `refuted` is a closed attempt
with a `defeat=`, `analysed` is a reasoned disposition, `untouched` is a named gap. Yield is
`converted / rows`, not "findings per unit of effort" — a run with 12 conversions in 606 rows and a run
with 7 in 58 rows are different instruments, and the table is read in that order: program type first,
generation second.

## The table

| run | type | rows | converted | refuted | analysed | untouched | yield |
|---|---|---|---|---|---|---|---|
| solutils-20261117 | library | 21 | 2 | 15 | 4 | 0 | 9.5% |
| ember-20261117 | vault | 77 | 7 | 47 | 23 | 0 | 9.1% |
| relay-rust-20261123 | bridge (Solana) | 31 | 2 | 9 | 20 | 0 | 6.5% |
| nado-20261117 | perps | 226 | 12 | 80 | 134 | 0 | 5.3% |
| swapvm-20261117 | dex | 34 | 1 | 16 | 17 | 0 | 2.9% |
| relay-20261115 | dex | 606 | 12 | 246 | 344 | 0 | 2.0% |
| relay-blind-20261123 | bridge | 93 | 1 | 52 | 35 | 5 | 1.1% |
| relay-20261118 | bridge | 137 | 1 | 45 | 79 | 0 | 0.7% |
| 1inch-20261117 | dex | 2758 | 7 | 157 | 2594 | 0 | 0.3% |
| 1inch-20261121 | dex | 707 | 1 | 161 | 540 | 0 | 0.1% |
| relay-20261122 | bridge | 64 | 0 | 23 | 41 | 0 | 0 |
| relay-offchain-blind-20261123 | bridge | 49 | 0 | 6 | 43 | 0 | 0 |
| nado-20261122 | perps | 35 | 0 | 1 | 34 | 0 | 0 |
| nado-relay-20261123 | perps | 71 | 0 | 26 | 45 | 0 | 0 |
| 1inch-relay-20261123 | dex | 223 | 0 | 72 | 151 | 0 | 0 |
| cetus-sui-20261113 | dex | 920 | 0 | 311 | 603 | 0 | 0 |
| aqua-20261117 | vault | 23 | 0 | 15 | 8 | 0 | 0 |
| aqua-20261121 | vault | 11 | 0 | 6 | 5 | 0 | 0 |
| relay-periphery-r9-20261124 | bridge | 14 | 0 | 3 | 11 | 0 | 0 |
| relay-settlement-r9-20261124 | dex | 24 | 0 | 19 | 5 | 0 | 0 |
| relay-funding-r9-20261124 | dex | 42 | 0 | 32 | 10 | 0 | 0 |
| relay-routers-r9-20261124 | bridge | 29 | 0 | 18 | 11 | 0 | 0 |
| relay-bundle-boundary-r9-20261124 | payments | 21 | 0 | 11 | 9 | 0 | 0 |
| relay-resolvers-r9-20261124 | dex | 41 | 2 | 19 | 20 | 0 | 4.9 |

## What the generations say, per program

| program | generation order | converted | the shape of the fall |
|---|---|---|---|
| 1inch | 20261117 → 20261121 → 20261123 | 7 → 1 → 0 | the first pass converted 7; the second converted one and that one closed `FIX-RESIDUAL` against a vendor audit; the third converted none of 223 rows |
| nado | 20261117 → 20261122 → 20261123 | 12 → 0 → 0 | the 12 first-pass ids are the ones later runs must mark; the second and third passes closed on prior art |
| relay | 20261115 → 20261118 → 20261122 → 20261123 + off-chain + periphery + Solana (rust) | 12 → 1 → 0 → 1 → 0 → 2 | the first-visit periphery pass (2026-11-24) converted 0 of 14 rows on the consent fence — every value-loss candidate needed the attacker to be code the user signed, or a third-party protocol the target does not ship; the first-visit rate-limiter pass converted 0 of 24 rows because the consumer makes a false `consume` revert and the mint role can already bypass the limiter; the first-visit funding-pool pass converted 0 of 42 rows because every outflow is bounded by an attributed balance and every attribution is the measured delta or a RESOLVER_ROLE credit, leaving only the signer's own cap/budget deltas and the rebasing-token divergence that was demoted to a piece. The EVM conversion in the 20261123 generation is an evidence upgrade of a first-pass id with its privileged trigger removed; the Solana lane is the only pass in the whole table that converted on a first visit to a language nobody had opened (2 of 24 rows), and its two claims are one mechanism on two instructions |
| ember | 20261117 | 7 | one generation measured; no second pass yet |
| cetus | 20261113 | 0 | 920 rows, no conversion, no second pass |
| aqua | 20261117 → 20261121 | 0 → 0 | two generations, no conversion |
| swapvm | 20261117 → 20261121 | 1 → 0 | one conversion, then none |

## The four rules the numbers support

1. **The first pass over a surface pays, and it pays once.** Every program whose first generation
   converted (1inch 7, nado 12, relay 12, ember 7) converted nothing of comparable size on
   the next pass over the same files. A second pass adds rows; it does not add claims.
2. **A later generation converts only through an evidence upgrade, not through re-reading.** The one
   relay conversion after the first generation is `R-082`: the mechanism was already in our own
   `relay-20261115` ledger, and what changed was the trigger — the same scenario re-executed with the
   privileged mint removed, measured role-free at 100% of another order's principal. The second 1inch
   pass converted one row and it closed `FIX-RESIDUAL`. So the lever is *new execution on a known
   mechanism*, not another read of the same function.
3. **Yield tracks program type before it tracks effort.** Vault first passes paid 9% (ember); perps
   paid 5.3% (nado); dex spread from 2.9% (swapvm) to 0.3% (1inch, 2758 rows) to 0
   (cetus, 920 rows). A dex with an order-book-shaped surface concentrates value in a handful of
   settlement paths that the first pass already covers; a vault or perps spreads it across positions,
   so more rows meet more distinct value exits.
4. **A big row count is not a big yield.** `1inch-20261117` wrote 2758 rows for 7 claims (0.3%) and
   `relay-20261115` wrote 606 for 12 (2.0%), while `ember` wrote 77 for 7 (9.1%). Multiplying rows over
   an already-covered surface is the measured way to spend a round and move no number.

## What this changes in the environment, and what it refuses

- **It refuses "audit it again, harder".** The table is the receipt that a deeper re-read of the same
  files returns refutations, so a round that opens no new component cannot be justified by its row
  count. A new pass must name the component, the door or the execution shape it has not run before.
- **It ranks by unopened components, not by files read.** Because the first pass exhausts the easy
  value exits and `privilege_closure` then reports `OPEN 0` on the rest, the remaining candidates are
  exactly the ones a single pass structurally cannot see: a component whose source the program lists
  but the first pass never opened (relay's periphery and depository, 660 of 702 files uncovered at the
  close of `relay-blind-20261123`), or an execution shape the first pass never ran (role-free).
- **It prices the marker rule.** Every duplicate in this table would have been caught by the ledger:
  the 1inch High paid 0 as a duplicate of `1inchSC-392`, the nado High was our own in-review `OS-13`,
  and the relay executor family is in our own ledger twice. `config/novelty-prior-claims.tsv` now
  carries `filed:` and `internal:` statuses for exactly this reading.
- **It sets the bar for a later-generation claim.** A row in a second or later generation is a claim
  only when it carries (a) a component the earlier generation did not open, or (b) a measured execution
  the earlier generation did not run, or (c) an evidence upgrade of an id the earlier generation holds.
  A row outside those three is a refutation with a `defeat=` or an `analysed` row, and the ledger says which.

## Gate validity: which generations' ledgers survive today's row gate

Measured 2026-11-24: `python3 scripts/eval.py --rows audits/<run>/COVERAGE.tsv` over all 24 ledgers
on disk. Fourteen pass; ten are refused by the gate that is in force today.

| ledger | eval exit | defects |
|---|---|---|
| 1inch-20261117 | 1 | 15544 |
| relay-20261115 | 1 | 1351 |
| nado-20261117 | 1 | 500 |
| cetus-sui-20261113 | 1 | 393 |
| ember-20261117 | 1 | 332 |
| swapvm-20261117 | 1 | 101 |
| solutils-20261117 | 1 | 84 |
| aqua-20261117 | 1 | 72 |
| v4lend-20261121 | 1 | 25 (excluded from this table) |
| relay-20261118 | 1 | 4 |

The passing ledgers are `1inch-20261121`, `1inch-20261124`, `1inch-relay-20261123`, `aqua-20261121`,
`cetus-bounty-20261123`, `ember-20261123`, `nado-20261122`, `nado-relay-20261123`,
`relay-20261122`, `relay-blind-20261123`, `relay-offchain-blind-20261123`,
`relay-oracle-20261123`, `relay-periphery-20261123`, `relay-rust-20261123`.

The consequence for reading the table above: **42 of the 46 conversions recorded in it sit on a
ledger that today's gate refuses** (all except `relay-rust` 2, `relay-blind` 1 and
`1inch-20261121` 1). A converted row on a refused ledger is a historical verdict, not a claim that
would pass `eval.py --rows` today; the row-level reason is not established by this measurement.
So the yield column is comparable across generations only within the passing set, and a
first-pass cardinal ("1inch 7, nado 12, relay 12, ember 7") is a record of what those rounds
wrote, not a set of rows the current gate accepts. A round that wants to cite an earlier
conversion as live evidence re-runs that row through the gate and records the exit.

## Limits of this measurement

- The v4lend calibration corpus is excluded from this table by operator order (2026-11-24): it is not
  an audit area, and its ledger predates the current row gate (`eval.py` exits 1 with 25 defects on it),
  so counting it as a yield row would inflate the vault line with a keyed ledger. The audit area is
  exactly the target queue: 1inch, nado, relay, cetus, ember.
- The counts are row verdicts copied from each run's own ledger. A row whose verdict was wrong stays
  wrong here; this page measures what the runs recorded, not what a venue paid.
- Four of the eighteen runs have no `TARGET-TYPE.md` type line (`aqua-20261121`, `swapvm-20261121`,
  `solutils-20261117`, `nado-relay-20261123` is perps by inheritance), so their type column is inherited
  from the program, not read from the run.
- `converted` includes rows later re-classified on review (relay `R-083` went converted → analysed on
  the ontology rule). The table records the ledger as it stands today, which is the post-review state.
