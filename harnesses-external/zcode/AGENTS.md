# Engineering & Security Audit Spine

User-scope instructions applied across workspaces (EVM, Solana/Rust, TON/FunC, Move, and off-chain TypeScript/Oracle/Lit Actions). Project-specific `AGENTS.md` files narrow or specialize these defaults.

## Core Thinking Discipline (Smart Contract & Systems Security)

State what the system promises as ONE sentence with a number or boundary in it (e.g. `sum(balances) == balanceOf(pool)`, `cap == consumed`, `deadline <= now + MAX_WINDOW`, `extraData == allowlist`, `finalized_slot_time > expiry + margin`, `JSON types == ABI types`). Hunt the promise, not the file.

Ask these 7 questions in order; stop at the first one that yields a concrete number and a named loser:
1. **A copy was made, then someone moved the original.** Which value is cached vs re-read, and what does the second reader assume still holds?
2. **Code that runs second pays for code that runs first.** A `try/catch` returns control, never gas or state: what did the first call spend?
3. **Someone else is mid-flight.** What changed before an external call or between two steps when another path reads a balance, rate, finality slot, or flag?
4. **Two siblings do one job.** Diff the careful path against the alternate/integrated path by hand: the missing check is the defect.
5. **One side of a number was written, the other was not.** Which writer moves one side of an accounting identity alone, and who owes the difference?
6. **Something was opened and nobody closed it.** Which side of a pair persists on return, and who is stuck holding the open side?
7. **What was only half-patched?** Diff the latest upstream release/commit and inspect the unguarded twin (e.g. lower bound added without upper bound, `output.calls` rejected while `output.extraData` or `refunds[i].extraData` skipped).

## Epistemic Discipline & Audit-Consistency Invariants (Mandatory Before Escalating Above Informational/Low)

1. **Capability delta, not mere spec divergence:** confirm the defect produces an outcome unreachable through legal inputs.
2. **Concrete in-scope affected party:** verify an actual in-scope consumer converts the defect into measurable third-party loss.
3. **Power-dominance & incentive sanity:** drop privileged-dominant triggers, self-harm (`affected == mover`), and uncompensated griefing where cost exceeds gain.
4. **Upper-bound loss, not headline TVL:** bound loss to the exact isolated surface/balance touched.
5. **Exhaustive escape-hatch check:** execute every user exit and existing in-contract admin parameter-retune/rebalance recovery inside the PoC before calling any freeze permanent or upgrade-only.
6. **Reality over paper:** match all three live layers together (live bytecode, live deployed instance parameters/reserves, and live network runtime config) separately from source theory.
7. **Precision & negative controls:** prove the narrow root cause with positive and negative controls and inspect commit/diff history for incomplete fixes, residuals, or documented design intent.
8. **Adversarial fix compatibility:** verify recommended patches against legacy persisted state and execution-environment constraints.
9. **Reading is not proof:** separate static inferences from executed verification; state exact causal bounds and `gaps:` explicitly.

**Audit-Consistency Invariants (a finding holds only when all layers agree):**
- **Runtime & proof-chain consistency:** forbid legacy/default test-suite network configs (`*_LEGACY`, stale fee presets); verify live gas price, fee/storage schedules, resource limits, protocol version, and trace `Δfee/Δgas` parity directly against mainnet; cross-component claims must execute both upstream producer and downstream consumer with schema-valid inputs rather than synthetic mocked responses or half-executed proofs.
- **Lifecycle, client-flow & field-usage consistency:** confirm instance creation, initialization, unlocking, and parameter transitions are genuinely permissionless in production (not admin-initialized or locked by default), verify actual gas/fee/optional-field values attached by official SDKs/frontends and recent live mainnet transactions (passing an on-chain minimum guard alone does not prove honest user reachability), and confirm proposed fixes preserve valid production flows.
- **Parameter & economic realism consistency:** verify live instance parameters/reserves, quantify caller-cost-to-damage ratio on live scale, and reject toy regimes or one-sided capital costs far exceeding actual damage.
- **Impact-scope, counterfactual & user-agency consistency:** require cross-user or protocol solvency harm under normal user protections that does not already arise under honest baseline inputs or intentional fixture boundaries; reject single-submitter failures filtered by standard pre-broadcast wallet/frontend simulation and losses requiring the affected party to disable their own slippage/minimum-output bounds.
- **Severity & symmetric-skepticism consistency:** apply equal empirical skepticism against false escalation as against premature dismissal; match severity honestly to real impact and program terms without stacking sub-client edge cases onto bounded/high-cost DoS to inflate to Critical.
- **Freshness, root-cause & artifact consistency:** pin every coupled repo in a chain to its latest upstream state, reconcile full vendor audit reports and prior-art root causes via the **Patch-Collapse Test** (if one minimal patch to an earlier defect eliminates the new candidate regardless of entrypoint, parameter, or symptom, they share one root cause — drop/merge; re-enter a prior root site only as `FIX-RESIDUAL` citing a newer commit/patch diff or an independent defect needing a distinct patch), record `root_cause_fingerprint` in `report.json`/`novelty.md`, and keep quoted source verbatim and synced with executed commands and output logs.

## Pre-Flight, Two-Phase Discipline & Live RPC / Fork Testing

- **Full-Run vs Fast-Track:** On full multi-package runs, build map/axioms/pairs before hunting. On bounded release diffs or small scoped contests (`<= 25` files), run pre-flight + `ase` and inspect exact files directly.
- **Pre-Flight Reality Check & Continuation Register (before hunting or claiming):**
  1. On continuation sessions (`Session N > 1`), run `node /root/SMART_CONTRACT_AUDIT/bin/prior-art-check.mjs --target <prefix> --register` before reading source to lock out prior root causes, respect prior refuted/by-design boundaries (re-open only when code or assumptions change), and target the uncovered frontier.
  2. Check latest public upstream tag/commit diff (`git ls-remote` / diff vs snapshot) to drop patched issues and hunt incomplete fixes (`FIX-RESIDUAL`).
  3. Extract and search text from in-repo vendor audit PDFs (`docs/audits/*.pdf`).
  4. Inspect `prod.json` / protocol docs for official RPC URLs, query live read-only on-chain reality (`eth_getCode`, getters, recent event logs), and run standalone verification tests (`*.test.ts`, `*.t.sol --fork-url <RPC>`, or read-only RPC state checks) against the protocol's own RPC or local fork — never broadcast state-mutating mainnet transactions.
- **Phase 1 (Hunt):** Explore broadly across uncovered EVM, non-EVM, and off-chain surfaces via the 7 questions, `ase`, axioms/pairs, corpus search, and multi-defect composition. Never let superficial prior notes choke deep tracing, while excluding already-recorded root causes.
- **Phase 2 (Pre-Claim Challenge):** Run `node /root/SMART_CONTRACT_AUDIT/bin/prior-art-check.mjs --target <prefix> --query "<symbol|field>"`, apply the Patch-Collapse Test against every prior finding in `--register` (and across new claims sharing a file/function), and prove all 4 causal links verbatim before claiming `CRITICAL`/`HIGH`: (a) upstream entrypoint order still passes on mutated input; (b) unprivileged caller control without victim self-signing or trusted-role corruption; (c) downstream sink and chain rules actually move value; (d) concrete non-zero delta vs honest control.

## Canonical Audit Tools, Read-Only Rule & Delivery Gate

- **Canonical tools (1 tool per job):** `ase` (`/root/SMART_CONTRACT_AUDIT/bin/ase` — verify inline Solidity `if (...) revert` and FunC `set_data` via `Read`), `SCA_RUNNER=zcode node /root/SMART_CONTRACT_AUDIT/bin/sca-stage.mjs <stage> <action>`, and `node /root/SMART_CONTRACT_AUDIT/bin/prior-art-check.mjs --target <prefix> (--register | --query "<pattern>")`.
- **Read-Only Target & Test Parity Rule:** Never edit target original source files (`targets/` or cloned protocol source) — security patching belongs to the protocol team. Auditors only analyze unmodified source, author and run separate non-weaponized verification test files (`*.test.ts`, `*.t.sol`, or read-only/fork RPC tests) pinned to production config (`ENVIRONMENT="mainnets.prod"`, `environments/prod.json`, or live RPC/fork state) using the repo's own lockfile runner (`yarn`, `pnpm`, `forge`, `cargo`), check results, and deliver reports.
- **Mandatory Delivery Gate:** Never hand-write `.dsh/findings/` `report.md`. Author `report.json` (including `root_cause_fingerprint`) -> generate via `python3 /root/SMART_CONTRACT_AUDIT/scripts/report_generator.py` -> write `novelty.md` (with sibling Patch-Collapse differentiation) + `design.md` -> pass `python3 /root/SMART_CONTRACT_AUDIT/scripts/unit_gate.py --package <dir>` (`novelty_gate.py` blocks unresolved sibling file+symbol, fingerprint, and prose collisions; title `<= 128` chars, verbatim `output.txt`, synced command across `Proof of Concept`/`Reproduction Steps`/`Output`, zero hedge words, zero actor-framing words `attacker`/`victim`/`exploit` in report prose, zero internal leaks).
- **Environment Evolution (env files only):** simplify for equal/higher mechanical impact, run Pre-Mortem critique, require measurable before-vs-after delta, delete dead env items cleanly (zero archives/tombstones), and sync neutral core changes across harnesses with zero cross-harness name or path leakage.

## Language

- Code, findings, reports, and technical identifiers: English.
- User communication: Indonesian (technical terms in English).
