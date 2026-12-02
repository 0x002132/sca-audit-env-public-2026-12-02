# Disposition discipline (v4lend, 2026-11-06)

## Measured failure
- 28 published Cantina mechanisms on `f6d0fb4`. All 28 already appeared in our own
  artefacts (scan of 64,951 files). Zero discovery blind spots.
- 52 of 206 disposition rows (25.2%) were closed as "no finding" with no failed bypass
  attempt; only 6 of the 58 "no finding" rows cite a PoC or negative control.
- Verbatim closures that were wrong:
  - `round2/E-math/DISPOSITIONS.md`: LiquidityCalculator "plan-only, no custody; every
    division floors or is exact; the only bias is a dust-sized under-sizing" -> became
    #875 (bitmap walk gas DoS) and #1181 (bisection returns 0 next to a bound).
  - `round2/C-vault/DISPOSITIONS.md`: "net balance-delta ... can only under-count or
    revert, never invent value" -> #1055 (a lender deposit made inside the fee callback
    is counted as liquidation proceeds).
  - `round2/D-automators/DISPOSITIONS.md`: "Custody accounting is complete" -> #2999 and
    #2848.
  - `V4Vault.sol` row "read, no finding" -> #2949, #2722, #1454, #2985.

## Rule
A closure (`refuted`, `no finding`, `accepted design`, `duplicate`) is valid only with:
1. the constructed adversarial state: actor (a contract where the path needs one), call
   order, and the config precondition that makes it reachable;
2. the attempted bypass and the exact `file:line` that defeats it, or a failing PoC;
3. the archetype it was tested against (below).

Otherwise the status is `untested`. `read, no finding` is not a disposition.

## The four archetypes that produced every published finding
Sweep every entry point and state writer with these, in this order:
- **A. Transient state read as final.** PoolManager delta not yet settled, `TAKE_PAIR`
  in flight, pending protocol fee, trigger-cursor mid-walk, swap input not yet paid.
- **B. External callback inside the operation.** `receive()`, ERC721 received /
  PositionManager subscriber notify, ERC4626 hook, vault transform re-entry, any
  recipient that is a contract. The actor is a contract, never an EOA.
- **C. Boundary branch.** Bisection returning 0, rounding-to-zero index, a cap
  (`maxRedeem`, close factor, `minLoanSize`), an empty liquidity band, the tick-domain
  edge, an inclusive deadline.
- **D. Permissionless entry + owner-scoped config.** Who can call it, whose config it
  reads, whether `ownerOf`/approval is the only gate, and whether an unrelated caller
  can name someone else's token.

## Severity for this contest
Use the Cantina matrix, not the Hacken formula. Impact "core functionality broken /
owner protection lost" is High impact even when no funds move; Likelihood "any
participant, permissionless, cheap" is High. A class is not Low merely because no
tokens leave the protocol. Do not apply a fund-loss percentage bar to liveness classes.

## Tooling
`audits/v4lend-evm-2026/known_issues.py` holds the 28 mechanisms with their duplicate
ids and code surface. Run `python known_issues.py --check <hypotheses.json>` on a
candidate set before working on it.
