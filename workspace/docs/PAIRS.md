# Pairs — the producer for the critical-extreme level

A window, a finality disagreement and a composition are two pieces plus an order. A filter cannot
invent that pair, so `compose_pairs` (`plugins/dsh-thinking/index.js`) derives candidate pairs from
the run's own artefacts and writes `<run>/PAIRS.tsv`. A pair is a candidate, never a claim: it names
the shared state, the ordering obligation and the test that would settle it.

## Atoms

From `<run>/AXIOMS.md`: §2 coupled states (one state, more than one writer), §3 lifecycle groups (a
removal verb whose sibling writer adds back), §4 interleaving windows (a write and an external call in
one function), §7 unbound value recipients (a payout to a parameter no typed-data string binds). Every
`analysed|refuted` ledger row is also an atom, so a pair can be *derived row × derived state*,
*window × row*, *unbound × exit*, or *row × row in one file*.

## The file

`PAIRS.tsv` columns: `pair_id  kind  defect_a  defect_b  shared_state  order  settles_with  score`.

- `order` is the obligation, not a fact: *which step lands first and what the second step reads before
  the first settles*.
- `settles_with` is the executed timeline that measures the composed delta, plus the control where the
  delta is zero.

`eval_rows` closes the loop: a `converted` row with `critical_shape=window|finality|composition` must
carry `compose_with=<pair id>`, and the id must exist as a row of the run's `PAIRS.tsv` — *"a
composition cites the derived pair, never an id typed from memory"*.

## Measured

| run | atoms | coupled | windows | unbound | pairs |
|---|---|---|---|---|---|
| `audits/relay-critical-20261125` | 199 | 0 (before the map) / 186 (after) | 9 | 6 | 77 |
| `audits/relay-blind-20261123` | 89 | 7 | 8 | 8 | 121 |
| `audits/relay-oracle-20261123` | 81 | 11 | 0 | 0 | 3 |

Top pairs on the relay-critical surface (`pair_id kind defect_a defect_b shared_state …`):
`_pullOrderFunds@RelayExecutor.sol:295 × AW-10`, `_burn@RelayHub.sol:493 × LR-07`,
`_mint@RelayHub.sol:478 × LR-07`, `_chargeFees@RelayExecutor.sol:319 × AW-08`.

Section 2 yields only generic map-artifact names on that surface (`hex`, `n`, `returnData`, `out`,
`value`), so pair quality there comes from windows and unbound atoms. That is why `axiom_report` must
run after the map: with no `map/*/PATHS.tsv` the run has `coupled=0` and the pair list is thin. Measured
consequence: `axiom_report` refused `audits/relay-critical-20261125` with `exit=3` until
`code_map.py --root targets/relay-settlement --out audits/relay-critical-20261125/map/relay-settlement
--langs all` and the periphery map were built (`mapped rows=1435 packages=2`).

## Five defects the runs found in the producer

1. prose tokens (`scenario`, `through`, `attacker`) outranked identifiers → `pairTokens` keeps only
   identifier shapes (camelCase, snake_case, ALLCAPS).
2. map-artifact names ranked as shared state → `PAIR_GENERIC_STATE` stoplist plus a length floor.
3. window rows carry `file:line fn`, so the parsed name was `rs`/`ts` → the line shape is parsed and a
   state is a line whose body contains ` <- `.
4. a repo-relative map file never equals a `targets/<repo>/…` ledger surface → `sameFile()` compares
   path tails.
5. `unbound × exit` matched only rows whose archetype said `exit` → an exit is any row whose text
   names payout/redeem/settle/sweep/claim/refund/release/withdraw.

## Use

1. `axiom_report run=<run>` (needs the map), then `compose_pairs run=<run>`.
2. Open the top `window × row` and `unbound × exit` pairs as critical-extreme units.
3. An arm fills `order` and `settles_with`; the executed timeline becomes the PoC, and the control
   where the delta is zero is the negative control.
4. A claim that survives cites `compose_with=<pair id>` and `critical_shape=` — and still has to pass
   every other gate (`docs/PARTICIPANTS.md`, `docs/PROGRAM-TERMS.md`, `docs/SOURCES.md`).
