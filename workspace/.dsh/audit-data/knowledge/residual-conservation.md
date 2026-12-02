# Residual conservation (the High-severity method)

Severity comes from where the value goes, not from how clever the bug is.

At a custody boundary the question is arithmetic:

    sum(value in) - sum(value out) - declared_fee == 0

per currency, and any pool-manager credit opened inside the call must be closed before it
returns. Nonzero residual = candidate. Band depends on who captures it:

- captured by an actor who contributed nothing -> HIGH
- custody never closes, third parties cannot exit -> HIGH
- third party loses once -> MEDIUM
- it is the declared fee -> not a finding

## Why this and not flag-hunting

Flag-hunting ("is `hasX` called near `setX`") is the cheapest edge and produces Mediums: one
participant loses a fee once. It also saturates fast — every model finds the same one. The
conservation question cannot be answered by reading; it needs an executed scenario and a
balance snapshot, so the run cannot fake it with prose.

A balanced ledger does not prove fairness: a participant can lose while the net is zero.
This method catches leakage and unclosed custody, not mispricing.

## Fixtures

`DeltaLedger` (library, no inheritance) snapshots watched actors x tracked currencies and
prints a delta table. Native currency is tracked by passing `address(0)`. The pool manager's
internal credit is not a token balance and must be asserted through its nonce separately.
