# Ledger currency — a claim written under an older contract is re-verified, never cited

`scripts/ledger_currency.py` asks `scripts/eval.py` whether a run's converted rows survive the
contract the workspace enforces **today**.  It does not re-implement the rules: it calls
`eval.load()` and `eval.check()` and reports the gate's own refusal set, so the answer cannot drift
the way a hand-copied rule set does (first version did exactly that and overstated a run's
divergence).

```
python3 scripts/ledger_currency.py --run audits/<run>            # one run
python3 scripts/ledger_currency.py --sweep-root audits           # every run with a COVERAGE.tsv
python3 scripts/ledger_currency.py --run audits/<run> --check    # exit 1 on a legacy claim
```

Three states:

| state | meaning |
|---|---|
| `CURRENT` | every row survives today's gate; a converted row here is a claim the current contract checked |
| `PARTIAL` | some rows are refused, but no converted row is; the run's analysis is incomplete, not its claim |
| `LEGACY-CLAIM` | at least one converted row is refused **today** — that claim was produced under an older contract and is not a current claim |

`--check` exits 1 only on `LEGACY-CLAIM`: a partial ledger is a coverage gap, a legacy claim is a
claim whose evidence was never gated.

## Why the distinction exists

The row contract gained requirements during this workspace's life: the victim half (`victim=`,
`victim_delta=<number>`, `control=`, `privilege=<closure verdict>`) on 2026-11-22, the novelty
marker (`novelty=novel|variant:<ref>|fix-residual:<ref>`, closed classes refused) on the same day,
the integer `evidence` cell, the `[PASS]` requirement, and the precondition-set rule for `attempt`.
A ledger written before those requirements stores a trace path in `evidence`, prose in `attempt`,
and no victim number at all.  Such a row is not wrong evidence — it is evidence no current gate
ever examined.

## Measured 2026-11-22 (the day the mechanism was added)

```
audits/1inch-20261121: CURRENT rows=707 valid=707 refused=0 converted=1 converted_refused=0
audits/aqua-20261121: CURRENT rows=11 valid=11 refused=0 converted=0 converted_refused=0
audits/aqua-20261117: PARTIAL rows=23 valid=0 refused=23 converted=0 converted_refused=0
audits/cetus-sui-20261113: PARTIAL rows=920 valid=508 refused=393 converted=0 converted_refused=0
audits/1inch-20261117: LEGACY-CLAIM rows=2758 valid=43 refused=2715 converted=7 converted_refused=7
audits/ember-20261117: LEGACY-CLAIM rows=77 valid=0 refused=77 converted=7 converted_refused=7
audits/nado-20261117: LEGACY-CLAIM rows=226 valid=80 refused=146 converted=12 converted_refused=12
audits/relay-20261115: LEGACY-CLAIM rows=606 valid=61 refused=545 converted=12 converted_refused=12
audits/relay-20261118: LEGACY-CLAIM rows=137 valid=136 refused=1 converted=1 converted_refused=1
audits/solutils-20261117: LEGACY-CLAIM rows=21 valid=0 refused=21 converted=2 converted_refused=2
audits/swapvm-20261117: LEGACY-CLAIM rows=34 valid=0 refused=34 converted=1 converted_refused=1
audits/v4lend-20261121: LEGACY-CLAIM rows=58 valid=49 refused=7 converted=7 converted_refused=7
```

Eight runs carry converted claims that today's gate refuses; one run (1inch-20261121) carries a
claim it accepts.  The environment's own history therefore contains what the operator described as
informative/defective claims: they were written when the gate was weaker.

## What the mechanism refuses to do

- It does not rewrite the old ledger.  Rule 26: the rows are evidence of what the run did; only
  the claim status changes.
- It is not in `config/gate-health.tsv`.  While legacy runs exist the check is red by design, and a
  gate that is red for three recorded runs becomes a gate nobody reads (`gate_health.py` would
  itself say so).  It is a per-run adjudication, run when a run's claim is about to be cited.
- It does not read a `victim`/`victim_delta` column.  The current contract keeps both inside
  `claim=`, and a column is a template, not a measurement.
