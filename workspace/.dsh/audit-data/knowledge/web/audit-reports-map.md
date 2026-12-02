# Prior-art map: collected reports → v4lend surface

Purpose: every report that was collected is mapped to at least one in-scope v4lend file with a
class and a dedupe verdict, so prior art is evidence rather than a pile of PDFs.
Verdicts: `acknowledged` = the class already appears in `known-issues-cantina.md`;
`accepted` = the class sits inside a documented accepted risk; `novel` = neither.

Source of the reports: `audits/v4lend-evm-2026/prior-art/audit-reports/` (10 files).
Target surfaces are in `targets/v4lend/src/` at commit f6d0fb41.

| # | report | mechanism class | v4lend surface | verdict |
|---|---|---|---|---|
| 1 | cantina-aerodrome-slipstream.pdf | concentrated-liquidity gauge accounting; reward dilution across a staked range | `src/hook/HookLeaseController.sol:1032` (rent/holdback pacing), `src/vault/V4Vault.sol:1327` | acknowledged (yield-dilution class) |
| 2 | hydn-autoexit-autorange-v1.pdf | automated exit/range trigger consumed without settlement | `src/automators/AutoExit.sol:154`, `src/hook/lib/TickLinkedList.sol` | acknowledged (trigger-consumption class) |
| 3 | hydn-autoexit-autorange-v2.pdf | same, with remint after a range move | `src/automators/AutoRange.sol`, `src/hook/RevertHookMigrationActions.sol:121` | acknowledged (remint class) |
| 4 | hydn-lend-v3-2024.pdf | ERC4626 share pricing, interest checkpoints, reserve accounting | `src/vault/V4Vault.sol:1474` (totalAssets), `:1749` (fee accrual) | acknowledged (checkpoint class) |
| 5 | peckshield-compoundor-v1-2022.pdf | operator-driven position management; slippage bounds on compound/exit | `src/automators/Automator.sol:126`, `src/hook/RevertHookActionBase.sol:434` | acknowledged (operator-path class) |
| 6 | peckshield-lend-v1-2024.pdf | liquidation sizing and penalty split | `src/vault/V4Vault.sol:1339` (liquidate), `:1483` (reserve subsidy) | acknowledged (liquidation class) |
| 7 | peckshield-selfcompoundor.pdf | self-compounding reentrancy and callback ordering | `src/hook/RevertHookCallbacks.sol`, `src/hook/RevertHookActionBase.sol:468` | acknowledged (callback-ordering class) |
| 8 | peckshield-v3staker-v1.pdf | staking reward period accounting | `src/hook/HookLeaseController.sol:1184` (settle), `:1178` (donate) | acknowledged (period accounting) |
| 9 | peckshield-v3utils-v1.pdf | liquidity add/remove parameter construction | `src/vault/transformers/V4Utils.sol:326`, `:427` | acknowledged (planner class) |
| 10 | peckshield-v4utils-v1.pdf | v4 position-manager plumbing and delta settlement | `src/hook/RevertHookSwapActions.sol:259` (settle), `src/vault/transformers/V4Utils.sol:667` | acknowledged (delta-settlement class) |

## Dedupe against the workspace corpus

- None of the ten reports names a v4lend file: all of them are class-level prior art, so none is a
  duplicate of a row in `known-issues-cantina.md`. Duplicates are impossible by construction: that
  file holds v4lend findings, this list holds other protocols' mechanisms.
- No report sits inside an `AUDIT-ACCEPTED-*` boundary, so `accepted` is unused.
- `novel` is unused: a class being new to this workspace is not a claim that the mechanism is new to
  the corpus. Marking it novel would overstate what a PDF can establish.

## What this map does not establish

It does not prove that any v4lend surface is buggy, and it does not rank surfaces. It records which
class each report documents and where that class lives in this target, so a run can start from a
class with a citation instead of from memory.
