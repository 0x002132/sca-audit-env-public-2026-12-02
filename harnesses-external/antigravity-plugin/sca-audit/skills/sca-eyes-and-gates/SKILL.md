---
name: sca-eyes-and-gates
description: Use when reading target smart contract code via the generated index, writing COVERAGE.tsv rows, settling off-chain unknowns, checking the 7-gate reportability bar, banding program payout terms, or packaging a verified finding into .dsh/findings/.
---

# Index-First Eyes, Test Parity & Delivery Gates

Reference `/root/SMART_CONTRACT_AUDIT/docs/LOOP-ROWS.md`, `REPORTABILITY.md`, `PROGRAM-TERMS.md`, `REPORT-FORMAT.md`, `FINDING-PACKAGE.md`, and `POC-EVIDENCE.md` when deep detail is needed.

## 1. Index-First Reading & Hook Boundaries

- Navigate target source via `ase` and the generated index first:
  - `ase index <repo> --db <db>` -> `ase query callgraph|stateflow|storage|seams|slice --db <db> ...` (confirm inline Solidity `if (...) revert` and FunC `set_data`/global mutations via `read_file`)
  - `sca-stage.mjs eye atlas|slice_packet|codebook_find|codebook_explain --run <run> ...`
- Use `read_file` on exact ranges once a site is selected.
- **Exact `PreToolUse` boundaries:** `map-first` blocks `grep`/`glob`/`find` over `targets/`; `read-mediation` blocks `python`/`node`/`ruby` scripts calling `open()`/`readFile()` on files (including `.tsv` ledgers in `audits/`). Use `read_file`, `grep` (outside `targets/`), `ase`, or `prior-art-check.mjs` instead.

## 2. Database & Scope Rules

- **Never run raw SQL or `sqlite3`** against `.dsh/audit-data/{solodit.db,cards.db,analysis.db}`; use `scripts/audit_brain.py` and `scripts/analysis_db.py`.
- **Verify scope before reporting:** keep `IN-SCOPE.txt` and `IN-SCOPE-PROGRAM.txt` separate and run `scripts/scope_check.py`; narrower scope wins.

## 3. Seven-Gate Reportability, Audit Consistency & Program-Aligned Bands

Clear all 7 gates and audit-consistency invariants before converting a row or writing `report.json` (4-Link End-to-End Proof lives in `rules/AGENTS.md` and `AGENTS.md` §5):
1. **Exposure, lifecycle & client-flow consistency:** unprivileged caller, genuinely permissionless production lifecycle (not admin-initialized or locked by default), verified actual gas/fee/optional-field values attached by official SDKs/frontends and live mainnet transactions (passing an on-chain minimum guard alone is insufficient), proposed fixes preserving valid production flows, concrete measurable third-party delta, no self-harm.
2. **Consent, counterfactual delta & impact scope:** affected party does not voluntarily opt into loss, disable their own slippage/minimum-output bounds, or suffer only a single-submitter failure filtered by standard pre-broadcast simulation with no cross-user/solvency impact; claimed harm does not already arise under honest baseline inputs or intentional fixture boundaries.
3. **Novelty, cross-session root-cause non-duplication & quote fidelity:** on continuation sessions (`Session N > 1`), build the Excluded Root-Cause Register (`prior-art-check.mjs --target <prefix> --register`) before hunting; pin every coupled repo in a chain to latest upstream release/commit, run `prior-art-check.mjs --target <prefix> --query "<symbol|field>"`, search extracted text of in-repo `docs/audits/*.pdf`, apply the **Patch-Collapse Test** (if one minimal patch to an earlier defect eliminates the candidate regardless of entrypoint, parameter, or symptom, drop/merge it; re-enter a prior root site only as `FIX-RESIDUAL` citing a newer commit/patch diff or an independent defect needing a distinct patch), and keep every quoted snippet verbatim against its cited source range.
4. **Dampers, runtime & proof-chain consistency:** check caps/timelocks/fee bounds, match all three live layers together (live bytecode, live instance reserves/parameters, and live chain runtime config), forbid legacy/default test network presets (`*_LEGACY`, stale fee tables) without verifying live gas price, fee/storage schedules, resource limits, and trace `Δfee/Δgas` parity, execute both upstream producer and downstream consumer with schema-valid inputs (never synthetic mocked responses or half-executed proofs), quantify caller-cost-to-damage ratio on live scale (reject toy regimes or capital costs far exceeding damage), and prove all 4 causal links verbatim.
5. **Design semantics & symmetric skepticism:** clear `design_gate` and `by_design_check` while applying equal empirical scrutiny against false escalation as against premature dismissal (never stack sub-client edge cases onto bounded/high-cost DoS to inflate to Critical).
6. **Trust split:** downgrade to note/analysed if harm requires a trusted role (`owner`, `admin`, `oracle`) to deviate.
7. **Flow ontology & recovery:** enumerate all `removers=` and execute both user exit paths and existing in-contract admin parameter-retune/rebalance recovery inside the PoC before claiming a freeze is permanent or requires a code upgrade/timelock.

Band payout via `sca-stage.mjs web program_terms` and settle off-chain `unknown:` facts via `web external_fact` (`<run>/SOURCES/<id>.md`).
- **Program-aligned bands (no severity inflation):** prioritize `CRITICAL` and `HIGH` first, match claimed severity honestly to real-world impact and program terms, park Medium/Low on Critical-only contests, and list unconditional zero-precondition Medium/Low separately only when the program pays tiered bands or the user requests secondary coverage.

## 4. Test Parity, Live RPC / Fork Verification & Canonical Delivery Pipeline

- **Read-only target & test parity:** never edit original target source files; place verification code in separate test files (`*.test.ts`, `*.t.sol`, `*_test.rs`) using:
  - Production config (`ENVIRONMENT="mainnets.prod"`, `environments/prod.json`, or mainnet deployment addresses),
  - Live protocol RPC checks (`eth_getCode`, contract getters, recent logs) and local fork/RPC-backed tests (`forge test --fork-url <RPC>`, local `*.test.ts` pinned to fetched live state / `prod.json`) whenever protocol docs or configs provide an RPC — never broadcast live state-mutating transactions,
  - The repo's own lockfile runner (`yarn vitest`, `pnpm test`, `forge test`, `cargo test`), never global `npx` version drift,
  - Realistic initialized chain prerequisites (e.g., active token views/holders) plus positive and negative controls,
  - Clean code rules: no `///`, no internal tags (`R-NEW-`, `V008-F`, `C01`), `<= 5` `//` lines.
- **Canonical packaging pipeline (NEVER hand-write `.dsh/findings/` `report.md`):**
  1. Write `report.json` (valid `config/hackenproof-categories.txt` category, `config/defi-mechanisms.tsv` `M<n>`, `CWE`, `CVSS`, title `<= 128` chars, `source_language`, `root_cause_fingerprint` formatted as `<file>::<symbol> | missing=<guard> | single_patch=<fix>`, verbatim `root_cause_source` with zero inserted comments, zero actor-framing words `attacker`/`victim`/`exploit`/`adversary` in report prose, and identical runner command across `poc_commands`, `reproduction_steps`, and `poc_output`).
  2. Generate official package into `.dsh/findings/<program>/<slug>/`:
     `python3 /root/SMART_CONTRACT_AUDIT/scripts/report_generator.py --report <report.json> --poc <test-file> --poc-output <output.txt> --force`
  3. Add `report.json`, `novelty.md` (with `Root-cause fingerprint:` and explicit `Root difference:` + separate-patch justification against any colliding sibling or prior-art entry), and `design.md` into the generated folder.
  4. Pass the consolidated unit battery (runs `output_verbatim_check`, `hedge_lint`, `novelty_gate` — which blocks unresolved sibling file+symbol, fingerprint, and prose collisions as well as uncited `FIX-RESIDUAL` claims — `design_gate`, and root-cause verbatim check in one command):
     `python3 /root/SMART_CONTRACT_AUDIT/scripts/unit_gate.py --package .dsh/findings/<program>/<slug>`
  5. Confirm `0` workspace/harness leaks across `report.md`, `poc.*`, and `output.txt`, and `0` modified tracked target files (`git diff --name-only`).
- **Full-run close battery (when closing a multi-arm ledger run):** run `sca-stage.mjs close eval_rows`, `blind_guard`, `skip_guard`, and `close_guard`.
