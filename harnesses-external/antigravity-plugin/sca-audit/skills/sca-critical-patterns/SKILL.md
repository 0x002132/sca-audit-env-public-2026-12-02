---
name: sca-critical-patterns
description: Use when hunting critical-extreme (window, finality, composition) vulnerabilities, deriving PAIRS.tsv from AXIOMS.md, querying the 11,645-row critical/high corpus, or routing on-demand to specific vulnerability skills under /root/SMART_CONTRACT_AUDIT/.dsh/skills/.
---

# Critical-Extreme Pair Producer, Polyglot Patterns & Skill Router

Use this skill for deep mechanism hunting (P2–P5) across EVM, non-EVM, and off-chain services without loading 126 skills into context at once.

## 1. Critical-Extreme Producer (`AXIOMS.md` -> `PAIRS.tsv`)

Any `window`, `finality`, or `composition` claim MUST cite `compose_with=<pair_id>` present in `audits/<run>/PAIRS.tsv` (see `/root/SMART_CONTRACT_AUDIT/docs/PAIRS.md`).

```bash
STAGE="node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs"
$STAGE ax axiom_report --run <run>
$STAGE think compose_pairs --run <run>
$STAGE think think_reuse --args '{"query":"<mechanism shape in words>"}'
$STAGE think think_hard --run <run>
```

### High-Yield Pattern Families (EVM + Non-EVM / Off-Chain)
- **On-chain cross-step windows (F13–F22):** callback/subscriber running mid-tx (`try/catch` gas bill, mid-flight reserve read); plan-vs-execution staleness across two txs; value read before external call settles; repetition without per-tx/per-order idempotency (`depositsId` vs `orderId`); protective state cleared before success; inputs sized from outsider-inflatable balance.
- **Off-chain, Lit Action, Oracle & cross-VM seams:**
  - **Incomplete-patch twins:** lower bound added without upper bound (`deadline <= now + MAX`, `gasPrice`, `gasLimit`, `usdcFee`), or `output.calls` rejected while `output.extraData` / `refunds[i].extraData` stays unvalidated.
  - **Schema & parser drift across languages (TS ↔ Solidity ↔ Rust ↔ FunC):** JSON string-vs-number coercion (`"8" + 18 === "818"` vs ABI `uint8`), `parseInt` prefix collision vs numeric hashing, sentinel address mismatch, unpinned floating-tip RPC getter reads vs finalized slot/block timestamps (`finalizationBlocks` / zero finality margin).
  - **Unbound event/emitter trust:** off-chain attestor filtering logs from caller/order-supplied `fillContract` or unverified emitter address instead of a chain-pinned allowlist.

## 2. On-Demand Vulnerability Skill Router (`.dsh/skills/`)

Run `python3 /root/SMART_CONTRACT_AUDIT/scripts/skill_compose.py --run audits/<run> --write` on full runs, or read ONLY matching `SKILL.md` files under `/root/SMART_CONTRACT_AUDIT/.dsh/skills/<skill>/`:

| Target / Axiom Signal | On-Demand Skills to Read |
|---|---|
| Vault / ERC4626 / share math / first deposit / rounding | `lending-erc4626-share-inflation`, `first-depositor-inflation`, `crit-share-inflation`, `crit-rounding` |
| Lending / liquidation / bad debt / interest / collateral | `fee-window-bad-debt-composition`, `zombie-weight-debt-socialization`, `crit-liquidation`, `crit-borrow-interest`, `crit-collateral-health` |
| Accounting identity / sibling path / fee / reward desync | `accounting-corruption-removal-flows`, `identity-break-sibling-path`, `crit-accounting-desync`, `crit-accounting-error`, `crit-fee-accounting`, `crit-reward-accounting` |
| Callbacks / reentrancy / mid-flight window / JIT | `transfer-hook-callback-reentrancy`, `jit-yield-observation-window`, `hunt-interaction-timing`, `transit-custody-boundary` |
| Order matching / RFQ / slippage / partial fill / settlement | `quote-execution-slippage`, `concurrent-fulfillment-overwrite`, `settlement-void-no-verification`, `crit-order-matching`, `crit-slippage` |
| Oracles / stale price / timestamp / bounds | `oracle-price-validation`, `crit-oracle-price`, `crit-timestamp`, `crit-bounds-validation` |
| Signatures / EIP-712 / cross-chain / bridges / merkle | `signature-replay`, `static-domain-separator-replay`, `crit-signature-replay`, `crit-bridge-message`, `crit-tag-cross-chain`, `crit-merkle-claim` |
| Proxies / upgrades / initialization / timelock / governance | `proxy-initialization`, `proxy-upgrade-safety`, `upgrade-solidity-contracts`, `timelock-queue-cancellation`, `crit-proxy-init`, `crit-governance-vote` |
| Access control / bypass / locks / exits / EOA assumptions | `integration-lock-bypass`, `housekeeping-exit-missing-bounds`, `eoa-boundary`, `duplicate-entry-state-reset`, `crit-access-control`, `crit-bypass`, `crit-lock-funds` |
| Composed / multi-defect / high-hidden / FP filtering | `chained-multi-defect`, `precondition-band-high`, `attestation-announced-vs-measured`, `micro-gap-cognition`, `fp-check`, `differential-review`, `variant-analysis`, `verification-before-claim` |
| Language & verification tooling | `foundry`, `solidity`, `audit-report` |

## 3. Precedence Guard

- `/root/SMART_CONTRACT_AUDIT/AGENTS.md` and `sca-audit` gates ALWAYS override consulted vendor skills.
- **NEVER load `solidity-auditor` as a round driver** (`docs/SKILL-ROUTING.md:65-68`).
- Ignore non-audit skills (`huggingface-*`, `trl-*`, `verl-*`, `moe-*`, `peft-*`, `gguf-*`, `crewai-*`, `ctx-*`, `floorplan`, `plugin-author`, `mcp-author`).
