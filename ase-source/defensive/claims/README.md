# Declarative PoC-Free Defensive Claims (`defensive/claims/`)

This directory contains **12 declarative, non-weaponized defensive verification claims** derived from line-verified inspection across 8 real multi-language repositories (Solidity, Move [Aptos & Sui], Rust [NEAR], Cairo [Starknet], FunC [TON], and TypeScript):

| Claim ID | Repo(s) | Language(s) | Claim Type | Expected Verdict | Summary |
|---|---|---|---|---|---|
| `CLM-EMBER-001` | `ember` | Solidity | `missing_guard` | `FALSIFIED` | Two-hop `EmberProtocolConfig` -> `EmberVault.setPausedStatus` RBAC & timelock-independent guardian recovery |
| `CLM-EMBER-002` | `ember` | Solidity | `missing_guard` | `FALSIFIED` | Inbound `bridgeMint` blacklist omission falsified by `onlyBridgeAdapter` + exit-sink blacklist enforcement |
| `CLM-V4LEND-003` | `v4lend` | Solidity | `missing_guard` | `FALSIFIED` | Self-liquidation subsidy guard parity across `V4Vault.liquidate` and `FlashloanLiquidator.liquidate` |
| `CLM-V4LEND-004` | `v4lend` | Solidity | `coupled_writer_skew` | `FALSIFIED` | `dailyLendNetInflow` deposit/withdraw saturating accounting conservation |
| `CLM-RELAY-005` | `relay-depository` | Solidity | `missing_guard` | `FALSIFIED` | `execute()` CEI replay lock before `_executeCalls`; `constructor` zero-address divergence is deployer-only with `setAllocator` recovery |
| `CLM-OMNI-APTOS-006` | `omni-bridge` | Move (Aptos) | `permanent_freeze` | `FALSIFIED` | Last-admin anti-brick guard, independent `set_pause_flags`, and 128-bit replay bitmap |
| `CLM-NAVI-SUI-007` | `navi-fresh-20261021` | Move (Sui) | `coupled_writer_skew` | `PASS` | `execute_withdraw` dust (`<= 1000`) updates `storage.treasury_balance` without `pool::deposit_treasury` |
| `CLM-AURORA-CF-008` | `aurora-controller-factory` | Rust (NEAR) | `missing_guard` | `FALSIFIED` | Permissionless `add_release_blob` gated by SHA-256 pre-commitment in DAO-only `self.releases` |
| `CLM-AURORA-OMNI-009` | `aurora-eth-connector` <-> `omni-bridge` | Rust (NEAR) | `cross_vm_mismatch` | `PASS` | `EthConnectorContract::withdraw` burns `nETH` prior to async `finish_withdraw_v2` without `.then(...)` refund callback |
| `CLM-OMNI-CAIRO-010` | `omni-bridge` | Cairo (Starknet) | `invariant_violation` | `FALSIFIED` | 251-bit field-safe replay bitmap (`nonce % 251`) and independent `DEFAULT_ADMIN_ROLE` unpause |
| `CLM-RELAY-TON-011` | `relay-depository` | FunC + TS + Solidity | `cross_vm_mismatch` | `PASS` | `relay_escrow.fc` `CURRENCY_JETTON` omits `my_balance >= gas_amount` check enforced in `CURRENCY_TON` sibling |
| `CLM-RELAY-SETTLE-012` | `relay-settlement` | TypeScript | `invariant_violation` | `FALSIFIED` | `verifyWithdrawRequestAttestation` `Set<string>` deduplication prevents duplicate-signer threshold bypass |

All claims enforce zero weaponized payloads (`defensive/safety.py`) and can be verified offline via `--fixture` or live via `--db <ase_db>`.
