# Fixture fidelity (audit eval, 2026-11-06)

## Measured
Blind large-scale run (harbor v1, 77 cells, 8 harnesses) declared 9 reaches with
`file:line`. Zero converted. Only 2 map to a known mechanism (#2985, #2808); the other
7 are surfaces no scoring set covers. Of those 7, five died at the fixture, not the
analysis:

| reach | blocked by |
|---|---|
| `V4Oracle._feeObligation` / `getLiquidityForValue` (#2985 class) | needs RevertHook + `HookFeeController` as the oracle's quoter |
| `AutoLend._redeemableShares` / `maxRedeem` | `test/utils/MockERC4626Vault.sol` always allows a full redeem |
| `V4Vault._payLiquidationProceeds` native leg | local PositionManager is deployed with `WETH9 = address(0)` |
| `V4Oracle._requireSequencerUp` | no sequencer uptime feed on the local chain |
| `V4Oracle._getTWAPPriceX96` | needs a v3 pool with a real observation ring buffer |
| `V4Oracle._requireBoundedSupply` | needs a token whose supply sits just below 2^127 |
| `LiquidityCalculator._calculateSwap0to1` | reached and characterised, not claimed |

## Rule
A mock is only valid if it can express the failure it hides. A mock that always
succeeds (full redeem, zero fee, always fresh price, zero-address WETH9) silently
deletes a whole class of finding, and the run reports it as "no finding".

- Every test double must ship a "can fail" path: a cap that can be below the request,
  a feed that can be stale/down, a pool that can be empty, a token that can charge a fee.
- A run that cannot build a state must name the exact fixture it needs in
  `reached.json.blocked_by`. That field is the environment worklist, not a footnote.
- Before scoring a run, check that the sandbox can express the states its surface
  needs. Scoring a run in a sandbox that cannot express the bug measures the sandbox,
  not the hunter.

## Instrument rule
The scorer measures recall on claims only. Declared reaches are split into
in-truth vs outside-truth; outside-truth is the novelty surface and must never be
scored as zero. Changing a metric requires re-scoring every prior run.
