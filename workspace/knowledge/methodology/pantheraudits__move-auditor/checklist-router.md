# Checklist Router

Use this file at audit start to decide which deep-check files must be loaded.

The goal is simple: if the code exposes a signal, load the right reference file
and run the right follow-up check.

## Coverage Plan

Produce a short plan:

```md
### Coverage Plan
- Chain: Sui
- Signals: lending, oracle, accumulator, fixed-point
- Files loaded: `common-move.md`, `sui-patterns.md`, `defi/defi-lending.md`, ...
- Follow-ups: semantic-gap scan, fixed-point helper inspection, cross-module interaction scan
```

## Always Load

- `common-move.md`
- `verification-policy.md`
- `checklist-router.md`
- `move-fp-catalog.md`

## Verification Phase Loading

Load these files when entering the verification phase:

- `evidence-chains.md` — structured evidence templates for data flow, math proofs, PoC
- `confidence-gates.md` — confidence gating, hard evidence requirements per finding type

## Chain Routing

| Signal | Load |
|--------|------|
| `sui::object`, `sui::transfer`, `sui::tx_context`, `UID` | `sui-patterns.md` |
| `aptos_framework`, `aptos_std`, `#[test_only]`, `SignerCapability`, `fungible_asset` | `aptos-patterns.md` |

## Protocol Routing

| Signal | Load | Follow-up |
|--------|------|-----------|
| `borrow`, `repay`, `withdraw`, `deposit`, `collateral`, `health_factor`, `margin`, `risk_ratio`, `leverage`, `limiter`, `rate_limit`, `outflow` | `defi-vectors.md`, `defi/defi-lending.md` | cross-module interaction scan + DEFI-90 limiter netting scan |
| `liquidat`, `seize`, `bad_debt`, `insurance`, `self_match`, `backstop`, `adl`, `round_price_to_tick`, `ticker_size`, `settle_price`, `mark_px` | `defi/defi-liquidation.md`, `defi/defi-math-precision.md` | idle-cash + price-source checks + **mandatory DEFI-91/92 check-vs-settlement trace: confirm the price/rounding/units used to DECIDE the liquidation equal those used to SETTLE it, and that no hard `assert!` tying the two bases can revert a retried queue item** |
| `oracle`, `price_feed`, `price_info`, `oracle_update`, `refresh_oracle`, `publish_observation`, `signed_update`, `twap` | `defi/defi-oracle.md` | stale/deviation audit; run DEFI-95 when a mutable observation writer and same-transaction pricing/value-moving path coexist |
| `reward_per_share`, `accumulator`, `claim`, `stake`, `unstake`, `reward_manager`, `pool_reward`, `liquidity_mining`, `total_rewards` | `defi/defi-staking.md`, `defi/defi-math-precision.md`, `semantic-gap-checks.md` | checkpoint/accumulator review + **mandatory DEFI-85/86 fixed-point overflow check** |
| `swap`, `pool`, `lp`, `min_amount_out`, `slippage` | `defi/defi-slippage.md` | PTB / multi-hop review |
| `ed25519`, `secp256k1`, `verify_signature`, `nonce`, `threshold`, `signers`, `quorum`, `multisig`, `approvers`, `guardians` | `defi/defi-signatures.md` | replay / domain separation review + **policy-snapshot review (DEFI-89): if signatures are checked against a mutable signer-set/threshold/quorum, confirm the signed message binds a policy version/nonce** |
| `bridge`, `wormhole`, `vaa`, `emitter`, `chain_id`, `cross-chain`, `recipient`, `payload`, `DepositRequest`, `WithdrawRequest` | `defi-vectors.md` | DEFI-10 bridge message / recipient-semantic review |

## Feature Flags

| Signal | Action |
|--------|--------|
| Any `#[...]` attribute, especially names containing `only`, `test`, `spec`, `verify`, `proof`, `analysis`, `debug`, `dev`, or `mock` | force **production-surface parity review (common-move.md 1.7)** — establish compiler-native semantics, review unknown/ignored warnings, enumerate the emitted module API, and audit surviving helpers by actual visibility and authorization |
| `dynamic_field`, `dynamic_object_field`, `object::new`, `object::delete` | force object lifecycle cleanup review |
| Sui `transfer::share_object`, `public_share_object`, or `share_object` on any `has key` struct | force **stale-package surface review (SUI-23)** — every public/entry/`public(package)` function taking `&T` or `&mut T` must assert `version == CURRENT_VERSION`; missing version field on the shared struct = Critical; historical package versions remain callable until explicitly invalidated |
| Sui `public fun` mutates state | force PTB composability review |
| Sui `has key` struct with an inline collection field (`vector<…>`, `VecMap`, `VecSet`) grown by a public/entry path | force **object-size DoS review (SUI-45)** — inline collections inflate the object toward `max_move_object_size` (~256KB); if growth is permissionless and uncapped the object eventually bricks all writes. Flag redundancy with any existing `Table`/`Bag` |
| Sui loop over a `Table`/`Bag`/`ObjectTable`/`TableVec`/`dynamic_field` inside a function reachable from an **atomic multi-entity** operation (`settle`, `flush`, `sweep`, `finalize`, `roll`, `close_all`, `migrate`, `value_all`, keeper/cron entry, or any PTB the protocol's own client composes) | force **child-object cache-ceiling review (SUI-46)** — count *distinct* dynamic-field children touched and **sum across every PTB command** (the object-runtime cache is cumulative, not per-command); prove `< 1,000` (`object_runtime_max_num_cached_objects`). Gas headroom is NOT evidence and `sui move test` does NOT enforce this limit — require a node dry-run at projected scale |
| `MASK`, `_MASK`, `SHIFT`, `_SHIFT`, `BITS`, `bitmap`, `bitset`, `flags`, `packed`, `bucket`, `slot`, or repeated bitwise `&` / `|` / `<<` / `>>` around counters | force **packed-field mask-width review (common-move.md 2.8)** — derive each field's bit width, distinguish max index from max count, and test power-of-two boundary values like 16 decoding through getters |
| `fixed_point`, `decimal`, `wad`, `ray`, `float`, custom `Decimal` / `WAD` / `Float` wrapper, any `from().mul()` or `.mul().div()` chain | force fixed-point helper inspection + load `defi/defi-math-precision.md` |
| `round`, `round_to_tick`, `ticker_size`, `lot_size`, `floor`, `ceil`, two price reads in one action (`mark`/`oracle` for a check + `tick`/`index`/`last` for settle) | force **DEFI-92 end-to-end action trace** — for each value-moving action, diff the price/rounding/units/fees used in the gating check vs the settlement; flag any divergence behind a bridging `assert!` |
| `last_update`, `checkpoint`, `index`, `cumulative` | load `semantic-gap-checks.md` |
| `limiter`, `rate_limit`, `outflow`, `inflow`, `segment_duration`, `cycle_duration`, `bucket` | load `defi/defi-lending.md` and force **rolling net-outflow limiter rollover review (DEFI-90)** |
| `rate_model`, `interest_model`, `reward_rate`, `fee_rate` admin setters | force pre-accrual review |
| `clock::timestamp_ms` combined with oracle timestamps | force unit-conversion review |
| Mutable oracle update signals (`oracle_update`, `refresh_oracle`, `publish_observation`, signed update/quote handlers, `observation_version`) | force **same-transaction oracle snapshot-consistency review (DEFI-95)** |

## Escalation Rules

- If an annotation claims that a function is absent from production, build in production mode and inspect the emitted module to prove it. If it survives, route it through normal entrypoint, authorization, value-flow, and composition checks.
- If lending is detected, run both semantic-gap and cross-module interaction review.
- If segmented limiter signals are detected, run DEFI-90: add usage before a segment boundary, reduce after rollover, and confirm live usage returns to zero.
- If oracle is detected, always check stale price, deviation reference, and liquidation price-source consistency. If a mutable observation writer and same-transaction value-moving path are present, also run DEFI-95: trace `O0 → operation A → valid observation update → operation B`, then prove a transaction-provenance gate or immutable snapshot prevents mixed observations.
- If Sui stateful `public fun` is detected, think in PTB sequences, not single-call flows.
- **If the chain is Sui AND any operation must touch many entities atomically**, run the SUI-46 ritual: (1) list every command of the composed transaction, (2) count distinct dynamic-field children per command, (3) **sum them** — the object-runtime cache is cumulative across commands and capped at 1,000, (4) identify who can grow the dominant term and whether it is permissionless, (5) ask whether the operation is resumable if it aborts. Never accept "we are far under the gas cap" or a passing `sui move test` as evidence that it fits.
- **If any reward/accumulator/checkpoint pattern is detected**, force DEFI-85/86 + 12.1 checkpoint deadlock analysis. This is the **#1 missed bug class** in Move audits. Open every fixed-point helper, derive overflow bounds, compute threshold table, and apply the Recoverability Matrix.
- If any fixed-point/decimal/float helper library exists in the codebase, you MUST open and read its `mul`, `div`, `from` functions before completing Phase 3. Do not rely on calling code — inspect the helper internals.
- **If the chain is Sui AND any shared object exists**, run the SUI-23 stale-package detection ritual (list shared types → confirm `version` field → grep every public-surface function taking `&T`/`&mut T` → confirm version assertion). Treat every historical package version as live attack surface until `CURRENT_VERSION` is bumped and all live shared objects are migrated or otherwise invalidated.
- **If staking / reward-accumulator patterns are detected**, run the DEFI-88 ritual: for every per-user position struct with a `last_index` / `reward_debt` / `last_reward_per_share` / `last_cumulative` field, open every constructor and confirm the field is synced to the pool's *current* index — never left at 0. Verify across **all** package versions on Sui.
