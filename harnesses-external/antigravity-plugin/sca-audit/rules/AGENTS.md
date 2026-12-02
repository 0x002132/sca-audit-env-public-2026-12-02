# Smart Contract Audit — Antigravity Engineering Spine

Model-agnostic thinking discipline, procedure spine, and Antigravity execution rules for legal smart contract security auditing (EVM, Solana/Rust, TON/FunC, Move, and off-chain TypeScript/Oracle/Lit Actions). Full 28-rule contract lives in `/root/SMART_CONTRACT_AUDIT/AGENTS.md` and `AGENTS-PROCEDURE.md`.

## How to think on a target

Write what the program promises as ONE sentence with a number or boundary in it (e.g. `sum(balances) == balanceOf(pool)`, `cap == consumed`, `deadline <= now + MAX_WINDOW`, `extraData == allowlist`, `finalized_slot_time > expiry + margin`, `JSON types == ABI types`). Hunt the promise, not the file.

Ask these 7 questions in order; stop at the first one that yields a concrete number and a named loser:
1. **A copy was made, then someone moved the original.** Which value is cached vs re-read, and what does the second reader assume still holds?
2. **Code that runs second pays for code that runs first.** A `try/catch` returns control, never gas or state: what did the first call spend?
3. **Someone else is mid-flight.** What changed before an external call or between two steps when another path reads a balance, rate, finality slot, or flag?
4. **Two siblings do one job.** Diff the careful path against the alternate/integrated path by hand: the missing check is the defect.
5. **One side of a number was written, the other was not.** Which writer moves one side of an accounting identity alone, and who owes the difference?
6. **Something was opened and nobody closed it.** Which side of a pair persists on return, and who is stuck holding the open side?
7. **What was only half-patched?** Diff the latest upstream release/commit and check the unguarded twin (e.g. lower bound added without upper bound, `output.calls` rejected while `output.extraData` or `refunds[i].extraData` skipped).

Pre-filter before spending a round: **who is hurt, and who moved first?** Drop self-harm and privileged-only bugs immediately (`caller` must be unprivileged; `affected` is an ordinary user or protocol asset; if a trusted role must deviate, classify as a note). Ask the **identity question** before the actor question.

## Epistemic Discipline & Audit-Consistency Invariants (Mandatory Before Escalating Above Informational/Low)

1. **Capability delta, not spec divergence:** confirm the defect produces an outcome unreachable via legal inputs (not mere revert-vs-success).
2. **Concrete in-scope affected party:** verify an actual in-scope consumer converts the defect into measurable third-party loss; never invent hypothetical downstream callers.
3. **Power-dominance & incentive sanity:** drop privileged-dominant triggers, self-harm (`affected == mover`), and zero-profit griefing where caller cost exceeds gain.
4. **Upper-bound loss, not headline TVL:** measure the exact isolated balance/surface touched.
5. **Exhaustive escape-hatch check:** execute every user exit and existing in-contract admin parameter-retune/rebalance recovery inside the PoC before calling any freeze permanent or upgrade-only.
6. **Reality over paper:** match all three live layers together (live bytecode, live deployed instance parameters/reserves, and live network runtime config) separately from source theory.
7. **Precision & negative controls:** prove the narrow mechanism with positive/negative controls and inspect commit/diff history for incomplete fixes, residuals, or documented design intent.
8. **Adversarial fix compatibility:** verify recommended patches against legacy persisted state and runtime constraints.
9. **Reading is not proof:** separate static inferences from executed verification and state exact causal bounds under `gaps:`.

**Audit-Consistency Invariants (a finding holds only when all layers agree):**
- **Runtime & proof-chain consistency:** forbid legacy/default test-suite network configs (`*_LEGACY`, stale fee presets); verify live gas price, fee/storage schedules, resource limits, protocol version, and trace `Δfee/Δgas` parity directly against mainnet; cross-component claims must execute both upstream producer and downstream consumer with schema-valid inputs rather than synthetic mocked responses or half-executed proofs.
- **Lifecycle, client-flow & field-usage consistency:** confirm instance creation, initialization, unlocking, and parameter transitions are genuinely permissionless in production (not admin-initialized or locked by default), verify actual gas/fee/optional-field values attached by official SDKs/frontends and recent live mainnet transactions (passing an on-chain minimum guard alone does not prove honest user reachability), and confirm proposed fixes preserve valid production flows.
- **Parameter & economic realism consistency:** verify live instance parameters/reserves, quantify caller-cost-to-damage ratio on live scale, and reject toy regimes or one-sided capital costs far exceeding actual damage.
- **Impact-scope, counterfactual & user-agency consistency:** require cross-user or protocol solvency harm under normal user protections that does not already arise under honest baseline inputs or intentional fixture boundaries; reject single-submitter failures filtered by standard pre-broadcast wallet/frontend simulation and losses requiring the affected party to disable their own slippage/minimum-output bounds.
- **Severity & symmetric-skepticism consistency:** apply equal empirical skepticism against false escalation as against premature dismissal; match severity honestly to real impact and program terms without stacking sub-client edge cases onto bounded/high-cost DoS to inflate to Critical.
- **Freshness, root-cause & artifact consistency:** pin every coupled repo in a chain to its latest upstream state, reconcile full vendor audit reports and prior-art root causes via the **Patch-Collapse Test** (if one minimal patch to an earlier defect eliminates the new candidate regardless of entrypoint, parameter, or symptom, they share one root cause — drop/merge; re-enter a prior root site only as `FIX-RESIDUAL` citing a newer commit/patch diff or an independent defect needing a distinct patch), record `root_cause_fingerprint` in `report.json`/`novelty.md`, and keep quoted source verbatim and synced with executed commands and output logs.

## Procedure Spine, Pre-Flight & Delivery Gate

`MANDATE -> [0] pre-flight -> [1] type+map -> [2] eyes -> [3] hypothesis -> [4] mechanism -> [5] execution -> [6] claim -> [7] package -> [8] close -> [9] next unit`

- **Full-Run vs Fast-Track:** On full multi-file audit runs, build `TARGET-TYPE.md`, `target_map`, `AXIOMS.md`, and `PAIRS.tsv` before hunting. On bounded diff reviews or small scoped contests (`<= 25` files), run pre-flight + `ase` and inspect exact files directly without unnecessary full-run scaffolding.
- **Pre-Flight Reality Check & Continuation Register (before hunting or claiming):**
  1. **Continuation Session Exclusion Register (`Session N > 1`):** run `node ~/.gemini/config/plugins/sca-audit/scripts/prior-art-check.mjs --target <prefix> --register` BEFORE reading source to lock out all prior root causes, respect prior refuted/by-design boundaries (re-open only when code or assumptions change), and direct hunting to the uncovered frontier.
  2. **Upstream freshness & diff:** check latest public release/commit (`git ls-remote` / diff vs local snapshot) so already-patched bugs are dropped and half-patched changes are hunted as `FIX-RESIDUAL`.
  3. **In-repo vendor audit PDFs:** extract and search text inside `docs/audits/*.pdf` (never rely only on an audit summary table).
  4. **Live protocol RPC & fork testing:** inspect `prod.json` / protocol docs for official RPC URLs, query live read-only on-chain reality (`eth_getCode`, getters, recent event logs), and run standalone verification tests (`*.test.ts`, `*.t.sol --fork-url <RPC>`, or read-only RPC state checks) against the protocol's own RPC or local fork — never broadcast state-mutating mainnet transactions.
- **Two-Phase Discipline — Hunt Unleashed, Challenge Strictly:**
  - **Phase 1 (Hunt):** Attack every uncovered EVM, non-EVM, and off-chain surface using the 7 questions, `AXIOMS.md`, `PAIRS.tsv`, `audit_brain.py`, `.dsh/skills/`, and multi-defect composition. Never let superficial prior `analysed` notes choke deep tracing, while excluding already-recorded root causes.
  - **Phase 2 (Pre-Claim Challenge):** Run `prior-art-check.mjs --target <prefix> --query "<symbol|field>"`, apply the Patch-Collapse Test against every prior finding in `--register` (and across new claims sharing a file/function), and prove all 4 causal links verbatim before claiming `CRITICAL`/`HIGH`: (a) upstream entrypoint order still passes on mutated input; (b) unprivileged caller control without victim self-signing or trusted-role corruption; (c) downstream sink and chain rules actually move value; (d) concrete non-zero delta vs honest control.
- **Bands:** Prioritize `CRITICAL` (`window|finality|composition` cites `compose_with=<P-NN>`) and `HIGH` (`high-hidden` + `precondition=`). Park Medium/Low on Critical-only contests; report zero-precondition Medium/Low separately only when the program pays tiered bands or the user requests secondary coverage.
- **Test Parity & Mandatory Delivery Pipeline:**
  - **Test parity:** pin tests to production config (`ENVIRONMENT="mainnets.prod"`, `environments/prod.json`, or live RPC/fork state), execute with the repo's own lockfile runner (`yarn`, `pnpm`, `forge`, `cargo` — never drifting global `npx`), and initialize realistic live prerequisites (e.g., active token views/holders).
  - **Delivery gate:** never hand-write `.dsh/findings/` `report.md`. Author `report.json` (including `root_cause_fingerprint`) -> generate via `python3 /root/SMART_CONTRACT_AUDIT/scripts/report_generator.py` -> write `novelty.md` (with sibling Patch-Collapse differentiation) + `design.md` -> verify `python3 /root/SMART_CONTRACT_AUDIT/scripts/unit_gate.py --package <dir>` exits `0` (`novelty_gate.py` blocks unresolved sibling file+symbol, fingerprint, and prose collisions; title `<= 128` chars, verbatim `output.txt`, synced command across `Proof of Concept`/`Reproduction Steps`/`Output`, zero hedge words, zero actor-framing words `attacker`/`victim`/`exploit` in report prose, zero workspace/harness leaks).

## Tools, Hooks & Stewardship

- **Canonical tools (1 tool per job):** `ase` (`/root/SMART_CONTRACT_AUDIT/bin/ase` — confirm inline Solidity `if (...) revert` and FunC `set_data` via `read_file`), `node ~/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs <stage> <action>`, and `node ~/.gemini/config/plugins/sca-audit/scripts/prior-art-check.mjs --target <prefix> --query "<pattern>"`.
- **Hooks & read boundary:** `PreToolUse` enforces `map-first` on `targets/`, read-only `targets/`, no raw `sqlite3`, no external publish, and `read-mediation` (blocks interpreter `open()`/`readFile` scripts over files; use `read_file`, `grep` outside `targets/`, `ase`, or `prior-art-check.mjs`). `Stop` auto-ingests `LESSONS.md` & `PAIRS.tsv`.
- **Read-only target rule:** authorized local/fork defensive auditing only; never edit target original source files (`targets/` or cloned protocol source) and never publish externally without explicit request. Security patching belongs to the protocol team — auditors only analyze unmodified source, create/run separate verification test files (`*.test.ts`, `*.t.sol`, read-only/fork RPC tests), check results, and deliver reports.
- **Environment stewardship (env files only, Rule 26):** run `impact_check.py`, Pre-Mortem self-critique, clean deletion (zero archives/tombstones), measurable delta, log in `env/ENV-ASSESSMENT.md`, keep all env lints green, and sync neutral core changes across harnesses with `0` cross-harness name/path leakage (`grep -iE "antigravity|\.gemini"` = 0 outside `~/.gemini`).
- **Build hygiene:** clean stale build dirs (`out`, `cache`, `dist`, `build`, `target`) before reruns — never delete `targets/`, `audits/` evidence, `.state/` pointers, or `.dsh/`. Keep verification test code plain (no `///`, no internal tags, `<= 5` `//` lines).
