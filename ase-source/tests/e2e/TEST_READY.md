# TEST_READY — All-Seeing Eyes Opaque-Box E2E Verification Gate

- **Milestone**: M4 (Live Polyglot E2E, Follow-up Regressions, 1M-LOC Benchmark & Rule 26 Integrity)
- **Target Binary**: `/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase` (`sha256: a150ff08e5e8bb6f0e82be0f6de88827f3c994e428a6556f89d0263252981503`)
- **Specification**: `/root/.gemini/antigravity/scratch/all-seeing-eyes/tests/e2e/TEST_INFRA.md`
- **Empirical Report**: `/root/.gemini/antigravity/scratch/all-seeing-eyes/docs/LIVE_TEST_AND_BENCHMARK.md`

---

## Test Runner

1. **Full Live E2E Suite (Tiers 1, 2, 3, 4 + Defensive)**:
   ```bash
   python3 /root/.gemini/antigravity/scratch/all-seeing-eyes/tests/e2e/run_e2e.py \
     --tiers 1,2,3,4,defensive --mode live \
     --output-json /root/.gemini/antigravity/scratch/all-seeing-eyes/tests/e2e/results/live_e2e_full_v4.json
   ```
   - **Exit Code**: `0` (`success: true`, `132 / 132 PASS`, `0` failed, `0` errors, `0` skipped, `36,231.111 ms` wall)

2. **Follow-up #1–4 Regression Suite**:
   ```bash
   python3 /root/.gemini/antigravity/scratch/all-seeing-eyes/tests/e2e/run_e2e.py \
     --tiers followup --mode live \
     --output-json /root/.gemini/antigravity/scratch/all-seeing-eyes/tests/e2e/results/followup_regressions_v4.json
   ```
   - **Exit Code**: `0` (`success: true`, `7 / 7 PASS`, `0` failed, `0` errors, `0` skipped, `7,294.868 ms` wall)

3. **Post-Test Integrity & Rule 26 Gate Verification**:
   ```bash
   python3 /root/.gemini/antigravity/scratch/all-seeing-eyes/benchmarks/baselines/verify_baseline.py --json \
     > /root/.gemini/antigravity/scratch/all-seeing-eyes/benchmarks/results/posttest_integrity_v4.json
   ```
   - **Exit Code**: `0` (`ok: true`, `total_file_diffs: 0`, `git_diff_count: 0`, `env_contract: 163/163`, `all_gates_passed: true` across `6/6` Rule 26 gates)

---

## Coverage Summary

| Suite / Tier | Module | Tests Run | Passed | Failed | Skipped | Elapsed (ms) | Scope Verified |
|---|---|---:|---:|---:|---:|---:|---|
| **Tier 1 (Features)** | `tier1_features.py` | 45 | 45 | 0 | 0 | 2,701.45 | Category-partition happy paths (5 tests × 9 features `F-CLI-1..8`, `F-DEF-1`, incl. Go & Vyper fixtures) |
| **Tier 2 (Boundaries)** | `tier2_boundaries.py` | 45 | 45 | 0 | 0 | 2,831.80 | Empty DBs, missing symbols, >20-hop chains, >8-callee fanout, >5K-line files, leading-space filenames, malformed syntax, incremental add/modify/delete |
| **Tier 3 (Cross-VM)** | `tier3_cross_vm.py` | 12 | 12 | 0 | 0 | 817.73 | All 8 cross-VM pairs (`Solidity<->TS`, `NEAR<->Aurora`, `Solana<->TS/EVM`, `Move<->TS`, `Cairo<->Bridge`, `FunC<->TS`, `Go<->Solidity`, `Vyper<->TS`) + 4 query compositions |
| **Tier 4 (Real Targets)** | `tier4_real_targets.py` | 23 | 23 | 0 | 0 | 19,260.99 | All 9 `aurora-audit/` repos + all 13 `SMART_CONTRACT_AUDIT/targets/` dirs + combined 22-repo DB (`3,471` files / `849,903` LOC, `40,815` symbols, `212,510` edges, `3,264` seams) |
| **Defensive E2E** | `test_defensive_e2e.py` | 7 | 7 | 0 | 0 | 10,594.50 | Go/Vyper positive & negative controls, cross-VM/`ember`/`omni-bridge` invariant sweeps (`_assert_invariant_report_schema`), 12 `defensive/claims/*.json` specs, `solc-0.8.30` Z3 BMC, zero weaponized payloads |
| **Follow-up Regressions** | `tier_followup.py` | 7 | 7 | 0 | 0 | 7,294.87 | Indexed BFS callgraph, materialized L0 `stats`, `<= 40 KB` slice cap & SQL-filtered `state_flows`, repo-scoped `seams`, 0-change `--incremental`, idempotent `storage_slots`, `.yarn` skip |
| **Total E2E** | **`run_e2e.py`** | **139** | **139** | **0** | **0** | **43,525.98** | **100% live pass across all tiers** |

---

## Feature Checklist

| Feature ID | Contract (`PROJECT.md § Interface Contracts`) | Tier 1 | Tier 2 | Tier 3 | Tier 4 | Follow-up / Defensive | Status |
|---|---|---|---|---|---|---|---|
| **F-CLI-1** | `ase index <roots...> --db <db> [--workers N] [--incremental] [--roots-file <file>] --json` | 5/5 PASS | 5/5 PASS | 8 pairs + combined | 22/22 + combined (`8,659 ms`) | `0`-change `11 ms` (`v4lend`), `.yarn` skipped, `1.0000` incremental F1 (1M corpus) | **READY** |
| **F-CLI-2** | `ase query callgraph --db <db> --symbol <sym> [--direction callers\|callees\|both] [--depth N] --json` | 5/5 PASS | 5/5 PASS | `seams -> callgraph` | Non-empty edges on all code targets | Indexed SQLite BFS (`23.97 ms` on `withdraw` in 4-repo DB) | **READY** |
| **F-CLI-3** | `ase query slice --db <db> --symbol <sym> [--depth N] [--budget-lines N] --json` | 5/5 PASS | 5/5 PASS | `callgraph -> slice` | Budgeted slices on real contracts | `10,010 B` (`fanoutHub`), `40,025 B <= 40 KB` (`withdraw`), SQL-filtered `state_flows` | **READY** |
| **F-CLI-4** | `ase query stateflow --db <db> [--state <var>] [--repo <name>] --json` | 5/5 PASS | 5/5 PASS | `stateflow -> recovery` | State writers on real vaults/bridges | `0.9976` writer F1 / `0.9922` unguarded F1 at 1M LOC | **READY** |
| **F-CLI-5** | `ase query storage --db <db> [--contract <name>] --json` | 5/5 PASS | 5/5 PASS | `storage -> stateflow` | EVM/Move/Rust/Cairo/FunC storage | `storage_slots` idempotent (`1,677->1,677`, `6->6`), `72/72` Solidity packed slots exact | **READY** |
| **F-CLI-6** | `ase query seams --db <db> --json` | 5/5 PASS | 5/5 PASS | 8/8 cross-VM pairs | `3,264` seams in combined 22-repo DB | Repo-scoped `seams` (`2,139` seams / `1.91 MB`, `0` Cartesian bare cross-repo pairs) | **READY** |
| **F-CLI-7** | `ase query recovery --db <db> [--symbol <sym>] --json` | 5/5 PASS | 5/5 PASS | Recovery independence | Escape hatches on real targets | `0.9412` F1 / `0.8750` independence accuracy at 1M LOC | **READY** |
| **F-CLI-8** | `ase stats --db <db> --json` | 5/5 PASS | 5/5 PASS | 9-lang combined breakdown | Per-repo stats & RSS telemetry | Materialized `stats_snapshot_json` (`23.11 ms` median CLI, `6.50 ms` p50 at 1M LOC) | **READY** |
| **F-DEF-1** | `defensive/verify_claim.py` & `defensive/check_invariants.py` | 5/5 PASS | 5/5 PASS | Cross-VM invariants | 7/7 Defensive E2E (`12/12` claims, `solc-0.8.30` Z3 BMC) | Zero weaponized payloads verified across all outputs | **READY** |
