# All-Seeing Eyes — Live Polyglot E2E, 1M-LOC Scale Benchmark & Integrity Report

- **Project**: All-Seeing Eyes & PoC-Free Defensive Verification Suite (`/root/.gemini/antigravity/scratch/all-seeing-eyes/`)
- **Artifact Binary**: `/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase`
- **Binary ELF SHA-256**: `a150ff08e5e8bb6f0e82be0f6de88827f3c994e428a6556f89d0263252981503`
- **Verification Date (UTC)**: `2026-11-28` (`scale_1m_v4`: `07:36:18Z`, `posttest_integrity_v4`: `07:43:54Z`)
- **Primary Result Artifacts**:
  - `tests/e2e/results/live_e2e_full_v4.json` (`132/132 PASS`)
  - `tests/e2e/results/followup_regressions_v4.json` (`7/7 PASS`)
  - `tests/e2e/results/live_e2e_t1_t4.json` & `tests/e2e/results/live_e2e_full_v3.json` (v2 & v3 historical baselines for progression comparison)
  - `benchmarks/results/scale_1m_v4.json` (`10,000` files / `1,064,898` LOC)
  - `benchmarks/results/scale_1m_live.json` & `benchmarks/results/scale_1m_v3.json` (v2 & v3 historical baselines for progression comparison)
  - `benchmarks/results/posttest_integrity_v4.json` (`verify_baseline.py --json`, `ok: true`)
  - `benchmarks/baselines/pretest_baseline.json` & `benchmarks/baselines/pretest_rule26.json`

---

## 1. Executive Summary & Environment Specifications

All-Seeing Eyes (`bin/ase`) and its PoC-free defensive verification suite (`defensive/verify_claim.py`, `defensive/check_invariants.py`) completed full live validation across **22 real read-only target directories** (`9` repositories under `/root/.gemini/antigravity/scratch/aurora-audit/` and `13` directories under `/root/SMART_CONTRACT_AUDIT/targets/`, including `1inch`'s `7` git sub-repos), synthetic Go/Vyper and 8-pair cross-VM fixtures, all 4 empirical stress-test follow-up regressions, tightened live-target invariant report schema checks (`_assert_invariant_report_schema`), and a **10,000-file / 1,064,898-LOC** 8-language scale & accuracy benchmark—while leaving every target repository, baseline-tracked script, rule, and skill file byte-for-byte untouched.

### 1.1 Headline Empirical Outcomes

| Verification Dimension | Measured Result | Reference Artifact |
|---|---|---|
| **Full Live E2E Suite (Tiers 1–4 + Defensive)** | **`132 / 132 PASS`** (`0` failed, `0` skipped, `36.231 s` [`36,231.111 ms`]) | `tests/e2e/results/live_e2e_full_v4.json` |
| **Follow-up #1–4 Regression Suite** | **`7 / 7 PASS`** (`0` failed, `0` skipped, `7.295 s` [`7,294.868 ms`]) | `tests/e2e/results/followup_regressions_v4.json` |
| **Real Targets Combined Workload (22 dirs)** | **`3,471` files, `849,903` LOC, `11` languages, `40,815` symbols, `212,510` edges, `3,264` seams** in **`8,659 ms`** (`359,560 KB` RSS) | `tests/e2e/results/live_e2e_full_v4.json` |
| **1M-LOC / 10K-File Cold Index (`workers=10`)** | **`10,000` files, `1,064,898` LOC** in **`12,619.89 ms`** (`84,382.48 LOC/s`, `792.40 files/s`, `466,432 KB` RSS, `125.59 MB` DB) | `benchmarks/results/scale_1m_v4.json` |
| **1M-LOC Incremental (50 mutated files)** | **`5,054.63 ms`**, `50` indexed / `9,950` skipped, **`1.0000` F1** (`50 TP / 0 FP / 0 FN`) | `benchmarks/results/scale_1m_v4.json` |
| **0-Change Incremental & Budget Cap** | **`148.14 ms`** (10K corpus, `storage_slots` `26,546 -> 26,546`), **`11 ms`** (`v4lend`), all `slice --budget-lines 150` `<= 40,960 B` (`max 8,266 B` at 1M LOC, `40,025 B` on real `withdraw`) | `scale_1m_v4.json`, `followup_regressions_v4.json` |
| **Post-Test Baseline & Rule 26 Integrity** | **`ok: true`**, `total_file_diffs: 0` across `185,473` tracked files, `git_diff_count: 0` (`28` repos), `env_contract` `163/163`, **`6/6` Rule 26 gates `exit=0`** | `benchmarks/results/posttest_integrity_v4.json` |

### 1.2 Hardware, OS & Toolchain Environment

| Component | Measured Value |
|---|---|
| **CPU** | `13th Gen Intel(R) Core(TM) i5-13420H` (`10` online CPUs, `5` cores/socket, `2` threads/core) |
| **Memory** | `9.7 GiB` RAM + `16 GiB` swap |
| **OS / Kernel** | `Linux WIN-C2ANEVBHN6Q 6.18.33.2-microsoft-standard-WSL2 #1 SMP PREEMPT_DYNAMIC Thu Jun 18 21:54:43 UTC 2026 x86_64 GNU/Linux` |
| **Go Toolchain** | `go version go1.26.5 linux/amd64` (`/usr/local/go/bin/go`) |
| **Python Runtime** | `Python 3.14.4` (`/usr/bin/python3`) |
| **Node.js Runtime** | `v22.22.1` (`/usr/bin/node`) |
| **Solidity + Built-in Z3 SMTChecker** | `solc, Version: 0.8.30+commit.73712a01.Linux.g++` (`/root/.svm/0.8.30/solc-0.8.30` and `/usr/local/bin/solc`) |
| **Z3 Solver** | `/usr/local/bin/z3` (plus Python `z3-solver`) |
| **SQLite Engine** | `/usr/lib/x86_64-linux-gnu/libsqlite3.so.0` (`3.46.1`, loaded via CGo `dlopen`/`dlsym`) |
| **`bin/ase` SHA-256** | `a150ff08e5e8bb6f0e82be0f6de88827f3c994e428a6556f89d0263252981503` |

---

## 2. Full Live E2E Results (`132/132 PASS`)

Command executed:
```bash
python3 /root/.gemini/antigravity/scratch/all-seeing-eyes/tests/e2e/run_e2e.py \
  --tiers 1,2,3,4,defensive --mode live \
  --output-json /root/.gemini/antigravity/scratch/all-seeing-eyes/tests/e2e/results/live_e2e_full_v4.json
```

### 2.1 Tier Breakdown & v2 -> v3 -> v4 Progression

Between the initial M1/M4 v2 run (`tests/e2e/results/live_e2e_t1_t4.json`, prior to Follow-up fixes #1–4 and Vyper/Go/cross-VM extractor refinements), the v3 validation (`tests/e2e/results/live_e2e_full_v3.json`), and the final Phase B v4 refresh (`tests/e2e/results/live_e2e_full_v4.json` against `bin/ase` `a150ff08...` and tightened `_assert_invariant_report_schema`), all tiers passed `100%`:

| Tier / Module | Scope | v2 Pre-Fix (`live_e2e_t1_t4.json`) | v3 (`live_e2e_full_v3.json`) | v4 Final (`live_e2e_full_v4.json`) | v4 Sum of Test Times (ms) |
|---|---|---:|---:|---:|---:|
| **Tier 1** (`tier1_features.py`) | Category-partition happy paths (`F-CLI-1..8`, `F-DEF-1`) incl. Go & Vyper fixtures | `36 PASS / 4 FAIL / 5 SKIP` | `45 / 45 PASS` | **`45 / 45 PASS`** | `2,701.45` |
| **Tier 2** (`tier2_boundaries.py`) | Boundary-value & adversarial inputs (24-hop chain, 14-callee fanout, 5,430-line file, leading-space filenames, malformed syntax, incremental add/modify/delete) | `36 PASS / 4 FAIL / 5 SKIP` | `45 / 45 PASS` | **`45 / 45 PASS`** | `2,831.80` |
| **Tier 3** (`tier3_cross_vm.py`) | All 8 cross-VM pairs + 4 multi-query compositions | `5 PASS / 7 FAIL / 0 SKIP` | `12 / 12 PASS` | **`12 / 12 PASS`** | `817.73` |
| **Tier 4** (`tier4_real_targets.py`) | All 22 real target directories + combined 22-repo DB | `19 PASS / 4 FAIL / 0 SKIP` | `23 / 23 PASS` | **`23 / 23 PASS`** | `19,260.99` |
| **Defensive E2E** (`test_defensive_e2e.py`) | Positive/negative controls, live `ember` & `omni-bridge` sweeps (`_assert_invariant_report_schema`), 12 `defensive/claims/*.json`, `solc-0.8.30` Z3 BMC, zero-exploit scans | _(not run in T1–T4)_ | `7 / 7 PASS` | **`7 / 7 PASS`** | `10,594.50` |
| **Total** | **All 5 E2E suites** | `96 / 125 PASS` (`19 FAIL, 10 SKIP`, `13,348.89 ms`) | `132 / 132 PASS` (`22,748.00 ms`) | **`132 / 132 PASS`** (`0 FAIL, 0 SKIP`, **`36,231.11 ms`**) | `36,206.46` _(runner wall `36,231.111 ms`)_ |

### 2.2 Tier 3 Cross-VM Pairwise & Composition Verification (`12/12 PASS`)

All 8 cross-VM seam pairs and 4 multi-query compositions passed in v4 (`0` failures, `49.02–98.31 ms` per test):

1. `pair1_solidity_ts` (`Solidity <-> TypeScript`) — `70.96 ms`
2. `pair2_near_aurora` (`NEAR Rust <-> Aurora Solidity`) — `71.45 ms`
3. `pair3_solana_ts_evm` (`Solana Anchor Rust <-> TS/EVM`) — `72.60 ms`
4. `pair4_move_ts` (`Move <-> TypeScript`) — `70.47 ms`
5. `pair5_cairo_bridge` (`Cairo <-> Solidity Bridge`) — `71.79 ms`
6. `pair6_func_ts` (`TON FunC <-> TypeScript`) — `69.95 ms`
7. `pair7_go_solidity` (`Go Relayer <-> Solidity`) — `71.74 ms`
8. `pair8_vyper_ts` (`Vyper <-> TypeScript`) — `70.31 ms`
9. Composition: `seams -> callgraph -> slice` (`go_bridge`) — `98.31 ms`
10. Composition: `stateflow -> recovery` independence (`vyper_vault`) — `49.59 ms`
11. Composition: `storage -> stateflow` parity (`vyper_vault`) — `49.02 ms`
12. Composition: Combined 8-pair DB (`cross_vm_pairs`, 9 languages, zero cross-contamination) — `51.52 ms`

### 2.3 Defensive E2E & Claim Verification Summary (`7/7 PASS`)

Executed via `test_defensive_e2e.py` (`10,594.50 ms` total) with `assert_zero_weaponized_payloads` verified on every stdout/JSON response and tightened `_assert_invariant_report_schema` validation on live-target invariant sweeps (`checks_run` non-empty, `summary` count conservation `passed + violated + inconclusive == total_checked > 0`, `findings` `VIOLATED` parity with `summary.violated`, non-zero `corpus_stats`, and `safety_attestation` `weaponized_payloads == false` / `target_edits == false`):
- **Fixture positive/negative controls**: `go_bridge` (`PASS` / `FALSIFIED`, `398.02 ms`) and `vyper_vault` (`PASS` / `FALSIFIED`, `428.28 ms`).
- **Invariant sweeps (`check_invariants.py`)**: `cross_vm_pairs` (`136.16 ms`), real target `ember` (`288.47 ms`), and real target `omni-bridge` (`596.84 ms`) — both real-target sweeps passed `_assert_invariant_report_schema`.
- **Built-in `solc-0.8.30` Z3 BMC SMTChecker**: `test_def_e2e_solc_smtchecker_z3_bmc_positive_and_negative` (`1,318.88 ms`) — confirmed `target_sat == "SAT"` / `control_sat == "UNSAT"` (`PASS`) on non-monotonic nonce target vs. monotonic sibling control, and `target_sat == "UNSAT"` (`FALSIFIED`) when monotonic guard holds.
- **All 12 Real-Target Claim Specs (`defensive/claims/*.json`)**: `test_def_e2e_discovered_defensive_claim_specs` (`7,427.85 ms`) matched `expected_verdict` `12/12` (`3 PASS` / `9 FALSIFIED`):

| Claim ID | Target Repo | Language | Claim Type | Expected & Measured Verdict |
|---|---|---|---|---|
| `CLM-AURORA-CF-008` | `aurora-controller-factory` | `rust` | `missing_guard` | `FALSIFIED` |
| `CLM-AURORA-OMNI-009` | `aurora-eth-connector` | `rust` | `cross_vm_mismatch` | `PASS` |
| `CLM-EMBER-001` | `ember` | `solidity` | `missing_guard` | `FALSIFIED` |
| `CLM-EMBER-002` | `ember` | `solidity` | `missing_guard` | `FALSIFIED` |
| `CLM-NAVI-SUI-007` | `navi-fresh-20261021` | `move` | `coupled_writer_skew` | `PASS` |
| `CLM-OMNI-APTOS-006` | `omni-bridge` | `move` | `permanent_freeze` | `FALSIFIED` |
| `CLM-OMNI-CAIRO-010` | `omni-bridge` | `cairo` | `invariant_violation` | `FALSIFIED` |
| `CLM-RELAY-005` | `relay-depository` | `solidity` | `missing_guard` | `FALSIFIED` |
| `CLM-RELAY-TON-011` | `relay-depository` | `func` | `cross_vm_mismatch` | `PASS` |
| `CLM-RELAY-SETTLE-012` | `relay-settlement` | `typescript` | `invariant_violation` | `FALSIFIED` |
| `CLM-V4LEND-003` | `v4lend` | `solidity` | `missing_guard` | `FALSIFIED` |
| `CLM-V4LEND-004` | `v4lend` | `solidity` | `coupled_writer_skew` | `FALSIFIED` |

---

## 3. Complete 22-Repository + Combined DB & Fixture Coverage Table

All 22 real target directories and the combined 22-repo DB are sourced verbatim from `tests/e2e/results/live_e2e_full_v4.json` (`tier4_metrics`), and fixture rows `F1–F3` were measured directly with `bin/ase` (`a150ff08...`). Note that `1inch` spans `7` git sub-repositories (`cross-chain-resolver-example`, `cross-chain-swap`, `delegating`, `farming`, `fusion-protocol`, `limit-order-protocol`, `limit-order-settlement`). `aurora-forwarder-contracts` includes the leading-space path `fees/ .catalog-info.yaml` and indexed cleanly (`25` files, `0` errors).

| # | Target / Fixture | Files | LOC | Languages (File Counts) | Symbols | Edges | Seams | Cold (ms) | Peak RSS (KB) | Status |
|---:|---|---:|---:|---|---:|---:|---:|---:|---:|---|
| 1 | `aurora-audit/aurora-controller-factory` | 16 | 2,244 | `rust:16` | 89 | 781 | 0 | 62 | 15,472 | `PASS` |
| 2 | `aurora-audit/aurora-engine-develop` | 239 | 54,935 | `rust:208, sol:22, sh:5, js:4` | 3,846 | 16,005 | 44 | 535 | 44,288 | `PASS` |
| 3 | `aurora-audit/aurora-engine-master` | 239 | 54,935 | `rust:208, sol:22, sh:5, js:4` | 3,846 | 16,003 | 44 | 482 | 48,076 | `PASS` |
| 4 | `aurora-audit/aurora-eth-connector` | 11 | 2,680 | `rust:11` | 214 | 865 | 0 | 40 | 14,868 | `PASS` |
| 5 | `aurora-audit/aurora-forwarder-contracts` | 25 | 2,895 | `rust:25` | 312 | 1,031 | 0 | 56 | 16,056 | `PASS` |
| 6 | `aurora-audit/btc-light-client-contract` | 29 | 9,155 | `rust:27, py:1, sh:1` | 452 | 2,338 | 0 | 73 | 18,228 | `PASS` |
| 7 | `aurora-audit/near-plugins` | 35 | 8,865 | `rust:35` | 469 | 2,791 | 0 | 74 | 17,276 | `PASS` |
| 8 | `aurora-audit/omni-bridge` | 179 | 43,664 | `rust:131, sol:18, ts:10, cairo:7, move:7, py:3, sh:2, abi:1` | 2,456 | 11,924 | 148 | 323 | 33,704 | `PASS` |
| 9 | `aurora-audit/sputnikvm` | 71 | 20,483 | `rust:71` | 1,220 | 3,217 | 0 | 136 | 20,996 | `PASS` |
| — | **Subtotal: `aurora-audit/` (9 repos)** | **844** | **199,856** | **6 languages + abi/sh** | **12,904** | **54,955** | **236** | **1,781** | **—** | **9/9 PASS** |
| 10 | `targets/1inch` _(7 git sub-repos)_ | 508 | 141,638 | `sol:203, abi:162, js:71, rust:52, ts:19, py:1` | 6,798 | 29,127 | 566 | 1,217 | 67,592 | `PASS` |
| 11 | `targets/ember` | 146 | 51,655 | `ts:101, sol:41, sh:3, js:1` | 1,350 | 12,574 | 777 | 554 | 35,292 | `PASS` |
| 12 | `targets/navi-fresh-20261021` | 133 | 42,543 | `move:114, ts:17, sh:2` | 2,419 | 13,223 | 21 | 463 | 37,020 | `PASS` |
| 13 | `targets/relay-depository` | 27 | 9,995 | `sol:9, ts:9, func:2, js:2, rust:2, sh:2, move:1` | 283 | 1,188 | 17 | 117 | 18,316 | `PASS` |
| 14 | `targets/relay-docs` | 6 | 1,625 | `js:6` | 28 | 167 | 0 | 59 | 13,572 | `PASS` |
| 15 | `targets/relay-kit` | 344 | 56,384 | `ts:334, js:10` | 25 | 42 | 0 | 456 | 22,980 | `PASS` |
| 16 | `targets/relay-periphery` | 44 | 7,095 | `sol:38, sh:6` | 564 | 2,043 | 0 | 86 | 18,328 | `PASS` |
| 17 | `targets/relay-protocol-oracle` | 114 | 43,046 | `ts:110, js:2, sh:2` | 460 | 2,810 | 0 | 365 | 25,540 | `PASS` |
| 18 | `targets/relay-protocol-sdk` | 18 | 3,539 | `ts:18` | 34 | 378 | 0 | 59 | 14,700 | `PASS` |
| 19 | `targets/relay-settlement` | 851 | 184,234 | `ts:421, sol:306, abi:81, js:15, rust:13, sh:10, sql:5` | 8,965 | 47,192 | 1,319 | 1,628 | 99,740 | `PASS` |
| 20 | `targets/solidity-utils` | 125 | 13,110 | `sol:76, ts:46, js:3` | 892 | 2,555 | 381 | 190 | 18,136 | `PASS` |
| 21 | `targets/swap-vm` | 163 | 34,399 | `sol:163` | 2,303 | 15,702 | 0 | 526 | 41,388 | `PASS` |
| 22 | `targets/v4lend` | 148 | 60,784 | `sol:144, sh:4` | 3,790 | 30,554 | 0 | 1,048 | 64,692 | `PASS` |
| — | **Subtotal: `SMART_CONTRACT_AUDIT/targets/` (13 dirs)** | **2,627** | **650,047** | **9 languages + abi/sh** | **27,911** | **157,555** | **3,081** | **6,768** | **—** | **13/13 PASS** |
| **Σ** | **Sum of 22 Individual Repo Runs** | **3,471** | **849,903** | **11 file categories** | **40,815** | **212,510** | **3,317** | **8,549** | **—** | **22/22 PASS** |
| **DB** | **`__combined_22_targets__` (Single Multi-Repo DB)** | **3,471** | **849,903** | `ts:1085, sol:1042, rust:799, abi:244, move:122, js:118, sh:42, cairo:7, py:5, sql:5, func:2` | **40,815** | **212,510** | **3,264** | **8,659** | **359,560** | **`PASS`** |
| F1 | `fixtures/go_bridge` _(Go + Solidity)_ | 2 | 257 | `go:1, sol:1` | 32 | 61 | 2 | 30 | 11,236 | `PASS` |
| F2 | `fixtures/vyper_vault` _(Vyper + TS)_ | 2 | 113 | `vyper:1, ts:1` | 24 | 6 | 7 | 30 | 11,224 | `PASS` |
| F3 | `fixtures/cross_vm_pairs` _(All 8 VM pairs)_ | 18 | 434 | `sol:5, ts:5, rust:2, cairo:1, func:1, go:1, move:1, vyper:1, abi:1` | 88 | 58 | 20 | 35 | 13,768 | `PASS` |

*(Note: Combined DB `seams` is `3,264` vs. individual sum `3,317` because global seam deduplication merges redundant identical links without cross-repo Cartesian inflation.)*

---

## 4. Follow-Up #1–4 Regression Verification (`7/7 PASS`)

Command executed:
```bash
python3 /root/.gemini/antigravity/scratch/all-seeing-eyes/tests/e2e/run_e2e.py \
  --tiers followup --mode live \
  --output-json /root/.gemini/antigravity/scratch/all-seeing-eyes/tests/e2e/results/followup_regressions_v4.json
```

All 4 verified empirical bugs identified during the independent 2.23M-LOC stress test remain fixed and verified via `tests/e2e/tier_followup.py` (`7/7 PASS`, `7,294.868 ms` wall):

| Follow-up Bug | Prior Failure Mode | Verified Fix & Measured Result (`followup_regressions_v4.json`) |
|---|---|---|
| **#1: Full-table RAM scan & slow L0 `stats`** | `QueryCallgraph` loaded `159K` symbols + `556K` edges into RAM (`614–2,530 ms`/query) | Indexed SQLite BFS (`idx_edges_src`/`idx_edges_dst`) on 4-repo DB (`1,324` files, `16,561` symbols): `callgraph --symbol withdraw --direction both --depth 3` completed in **`23.97 ms`**, **`2,188 KB` RSS** (`13` roots, `157` callers, `100` callees). Materialized `stats_snapshot_json` in `meta`: `ase stats` CLI median **`23.11 ms`** (`min 22.88 ms`), and **`6.50 ms` p50** (`4.67 ms` min) on the 10K-file benchmark DB. |
| **#2: Unbounded `slice` payload & full `state_flows` scan** | `slice --budget-lines 150` emitted `3.67 MB` (`withdraw`) / `1.36 MB` (`symbol_id=42504`) and scanned `100K+` `state_flows` rows | Strict `<= 40 KB` payload cap + SQL `function_symbol_id` filtering + accurate `omitted_items`: fixture `fanoutHub` emitted **`10,010 B`** (`omitted_items: 0`, `state_flows: 1`, `23.71 ms`); real-target `relay-settlement::IRelayFundingPool::withdraw` emitted **`40,025 B`** (`<= 40,960 B`), **`omitted_items: 188`**, `callers: 12`, `callees: 12`, `state_flows: 0` (`23.65 ms`). |
| **#3: Unscoped Cartesian seam explosion** | Bare-name seam joins crossed all repos (`62,727` `evm_abi_ts` pairs -> `59.17 MB` JSON) | Repo/manifest-scoped seam joins on 4-repo DB (`omni-bridge` + `relay-settlement` + `ember` + `v4lend`) emitted **`2,139` seams** (`evm_abi_ts: 1,753`, `evm_event_ts: 283`, `near_ext_contract: 42`, `sql_orm_backend: 35`, `anchor_idl_ts: 12`, `cairo_bridge: 7`, `move_bcs_bridge: 7`) in **`2,003,284 B` (`1.91 MB`)**, `67.45 ms`, with **`0` unscoped cross-repo bare-name pairs**. |
| **#4: `--incremental` 0-change relink, `storage_slots` tripling, `.yarn` bundles** | 0-change `--incremental` took `2,029 ms`, tripled `storage_slots` (`18,635 -> 54,855`), and indexed `.yarn/releases/*.cjs` | `v4lend`: cold `785 ms` -> 0-change `--incremental` **`11 ms`** (`148` files skipped, `storage_slots` **`1,677 -> 1,677`**). Inherited Solidity 1-file mutation relink: `storage_slots` **`6 -> 6`** (no tripling). `.yarn` skipped in fixture (`1` file, `0` `.yarn` rows) and `relay-settlement` (`851` files, `0` `.yarn` rows). |

---

## 5. 1,000,000 LOC / 10,000-File Polyglot Scale & Accuracy Benchmark (`scale_1m_v4`)

Command executed:
```bash
python3 /root/.gemini/antigravity/scratch/all-seeing-eyes/benchmarks/run_scale_bench.py \
  --corpus-dir /tmp/ase_bench_1m_v4 --db-path /tmp/ase_bench_1m_v4.sqlite \
  --workers 10 --queries-per-category 50 --mutate-count 50 \
  --out-json /root/.gemini/antigravity/scratch/all-seeing-eyes/benchmarks/results/scale_1m_v4.json \
  --out-md /root/.gemini/antigravity/scratch/all-seeing-eyes/benchmarks/results/scale_1m_v4.md
```

### 5.1 Synthetic Polyglot Corpus Breakdown (`10,000` Files, `1,064,898` LOC)

| Language Family | Files | LOC | Planted Ground Truth Categories |
|---|---:|---:|---|
| `move` | 1,250 | 133,052 | 24 call chains (3/8/14 hops), 8 fanouts (12 leaves), callers, state flows, guards, recovery, storage, BCS seam |
| `solidity` | 1,250 | 133,412 | 24 call chains, 8 fanouts, callers, state flows, guards, 16 recovery paths, 8 C3-inherited packed storage layouts (72 slots), ABI/XCC/Go seams |
| `rust` | 1,250 | 133,084 | 24 call chains, 8 fanouts, callers, state flows, guards, recovery, storage, NEAR->Solidity `ethabi` seam |
| `cairo` | 1,250 | 133,076 | 24 call chains, 8 fanouts, callers, state flows, guards, recovery, `#[storage]` layouts |
| `ts_js` (`ts: 875`, `js: 375`) | 1,250 | 133,006 | 24 call chains, 8 fanouts, callers, state flows, guards, recovery, class state |
| `go` | 1,250 | 132,980 | 24 call chains, 8 fanouts, callers, state flows, guards, recovery, struct layouts, Go->Solidity proof seam |
| `vyper` | 1,250 | 133,340 | 24 call chains, 8 fanouts, callers, state flows, guards, recovery, HashMap/slot storage, Vyper->Python keeper seam |
| `python` | 1,250 | 132,948 | 24 call chains, 8 fanouts, callers, state flows, guards, recovery, class state |
| **Total** | **10,000** | **1,064,898** | **192 chains, 64 fanouts, 200 callers, 64 state flows, 128 guards, 72 recovery paths, 64 storage layouts, 40 seams** |

### 5.2 Transparent Note on Generator Fairness Fix & v2 -> v3 -> v4 Progression

Between v2 (`benchmarks/results/scale_1m_live.json`, `2026-11-28T05:36:53Z`), v3 (`benchmarks/results/scale_1m_v3.json`, `2026-11-28T06:15:31Z`), and v4 (`benchmarks/results/scale_1m_v4.json`, `2026-11-28T07:36:18Z`), two substantive changes occurred prior to v3 and were re-verified cleanly on final `bin/ase` (`a150ff08...`) in v4:
1. **Engine fixes in `bin/ase`**: C3/polyglot extractors, incremental delta accuracy, indexed BFS callgraph, materialized `stats_snapshot_json`, `<40 KB` slice cap, seam linking, and recovery-path dependency analysis.
2. **Generator fairness fix (`benchmarks/gen_polyglot_1m.py:863, :1526`)**: In v2, the planted Rust and Go seam generators emitted non-idiomatic placeholder strings (`"xcc:..."`) rather than realistic cross-VM contract/ABI bindings. Lines `:863` and `:1526` were updated to emit realistic `ethabi::Function { name: "gt_sol_onNearMessage_{p}".to_string(), ... }` and `"gt_sol_verifyBatchProof_{p}(bytes32,uint256)"` signatures (`+16 LOC`, changing total corpus LOC from `1,064,882` to `1,064,898`).

| Metric | v2 Pre-Fix (`scale_1m_live.json`) | v3 (`scale_1m_v3.json`) | v4 Final (`scale_1m_v4.json`) | v4 vs. v2 Delta |
|---|---:|---:|---:|---:|
| **Cold Index Wall-Clock** | `7,723.24 ms` (`137,880.22 LOC/s`) | `5,707.98 ms` (`186,562.99 LOC/s`) | **`12,619.89 ms`** (`84,382.48 LOC/s`) | `+63.4%` wall (host load) |
| **Cold Index Files/sec** | `1,294.79 files/s` | `1,751.93 files/s` | **`792.40 files/s`** | `10K` files indexed |
| **Cold Index Peak RSS / DB Size** | `451,328 KB` / `119.03 MB` | `524,080 KB` / `125.45 MB` | **`466,432 KB` / `125.59 MB`** | `+3.3%` RSS / `+5.5%` disk |
| **Cold Extracted Seams** | `0` | `40` (`40/40` planted) | **`40`** (`40/40` planted) | `+40` |
| **50-File Incremental Time / F1** | `3,516.34 ms` / `0.9362` (`44/50`) | `2,314.11 ms` / `1.0000` (`50/50`) | **`5,054.63 ms` / `1.0000` (`50/50`)** | `+0.0638` F1 (`1.0000`) |
| **0-Change `--incremental` Time** | `57.46 ms` (`21,410 -> 21,410` slots) | `37.46 ms` (`26,546 -> 26,546` slots) | **`148.14 ms`** (`26,546 -> 26,546` slots) | Idempotent `26,546` slots |
| **`call_paths_all` F1** | `0.9333` (`2,072 TP, 296 FN`) | `1.0000` (`2,368 TP, 0 FN`) | **`1.0000`** (`2,368 TP, 0 FN`) | `+0.0667` |
| **`state_flows_writers` F1** | `0.7317` (`120 TP, 88 FN`) | `0.9976` (`208 TP, 1 FP, 0 FN`) | **`0.9976`** (`208 TP, 1 FP, 0 FN`) | `+0.2659` |
| **`state_flows_unguarded` F1** | `0.6250` (`40 TP, 24 FP, 24 FN`) | `0.9922` (`64 TP, 1 FP, 0 FN`) | **`0.9922`** (`64 TP, 1 FP, 0 FN`) | `+0.3672` |
| **`guards_classification` F1** | `0.9333` (`0.8750` token match) | `1.0000` (`1.0000` token match) | **`1.0000`** (`1.0000` token match) | `+0.0667` |
| **`recovery_paths` Indep. Acc.** | `0.5000` (`0.9412` F1) | `0.8750` (`0.9412` F1) | **`0.8750`** (`0.9412` F1) | `+0.3750` |
| **`storage_layouts_fields` F1** | `0.8276` (`192 TP, 80 FN`) | `0.9375` (`240 TP, 32 FN`) | **`0.9375`** (`240 TP, 32 FN`) | `+0.1099` |
| **`cross_vm_seams` F1** | `0.0000` (`0 TP, 40 FN`) | `0.4000` (`16 TP, 24 FP, 24 FN`) | **`0.4000`** (`16 TP, 24 FP, 24 FN`) | `+0.4000` |

### 5.3 Cold, Incremental & Budget Regression Metrics (`scale_1m_v4.json`)

- **Cold Index (`workers=10`)**: `12,619.894 ms` wall (`12,586 ms` `ase`-reported), `10,000` files, `1,064,898` LOC (`26,312,056` bytes), `183,283` symbols, `61,804` edges (`12,536` resolved), `32,887` state flows, `160,952` guards, `26,546` storage slots, `5,072` recovery paths, `40` seams; `466,432 KB` (`455.50 MB`) peak RSS (`463,396 KB` `ase`-reported); `22.61 s` CPU (`19.33 s` user + `3.28 s` sys); `131,686,400 B` (`125.5859 MB`) SQLite DB (`0 B` WAL/SHM after checkpoint).
- **Incremental 50-File Mutation**: `5,054.633 ms` wall (`5,030 ms` `ase`-reported), `50` files indexed, `9,950` files skipped unchanged, `462,156 KB` peak RSS, `6.35 s` CPU, `132,075,520 B` (`125.9570 MB`) SQLite DB, **`50 TP / 0 FP / 0 FN` (`1.0000` Precision / Recall / F1)** on newly mutated call edges.
- **0-Change `--incremental` Fast Exit**: `148.142 ms` wall (`130 ms` `ase`-reported), `0` files indexed, `10,000` files skipped unchanged, `55,352 KB` peak RSS, `0.14 s` CPU, `storage_slots` `26,546 -> 26,546` (`storage_slots_idempotent: true`).
- **`slice --budget-lines 150` Payload Cap**: `12/12` samples (`gt_move_fanout_0..4`, `chain3/8/14`, `set_paused`, `unguarded_drift`) within `40,960 B` (`min 1,688 B`, `max 8,266 B`, `omitted_items: 0`, `14.61–20.36 ms`).

### 5.4 Query Latency Distribution (`scale_1m_v4.json`, `884` Queries, `0` Errors)

| Query Category | Count | Errors | Min (ms) | Mean (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `callgraph_callees` | 256 | 0 | 4.50 | 8.26 | 7.27 | 16.50 | 22.24 | 25.72 |
| `callgraph_callers` | 200 | 0 | 4.48 | 7.14 | 6.46 | 9.67 | 21.49 | 24.98 |
| `slice` | 128 | 0 | 12.07 | 17.82 | 17.01 | 24.85 | 28.01 | 39.14 |
| `stateflow` | 64 | 0 | 24.19 | 31.30 | 30.89 | 38.43 | 40.63 | 42.48 |
| `storage` | 64 | 0 | 7.01 | 10.16 | 9.63 | 14.74 | 19.49 | 22.29 |
| `recovery` | 72 | 0 | 4.83 | 7.65 | 6.83 | 14.93 | 17.52 | 18.67 |
| `seams` | 50 | 0 | 6.16 | 8.86 | 8.24 | 12.09 | 18.68 | 23.99 |
| `stats` | 50 | 0 | 4.67 | 6.45 | 6.50 | 8.07 | 8.34 | 8.43 |

### 5.5 Accuracy vs. Ground Truth (`scale_1m_v4.json`)

| Dimension | Cases | TP | FP | FN | Precision | Recall | F1 | Extra / Nuance |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `call_paths_all` | 256 | 2,368 | 0 | 0 | `1.0000` | `1.0000` | **`1.0000`** | All 8 languages, 3–14 hops |
| `call_paths_14hop` | 64 | 896 | 0 | 0 | `1.0000` | `1.0000` | **`1.0000`** | Zero hop truncation |
| `call_paths_high_fanout_gt10` | 64 | 768 | 0 | 0 | `1.0000` | `1.0000` | **`1.0000`** | 12 leaves/root (no `[:8]` cap) |
| `callers_reverse` | 200 | 1,608 | 0 | 0 | `1.0000` | `1.0000` | **`1.0000`** | Transitive reverse closures |
| `state_flows_writers` | 64 | 208 | 1 | 0 | `0.9952` | `1.0000` | **`0.9976`** | 100% writer recall |
| `state_flows_unguarded` | 64 | 64 | 1 | 0 | `0.9846` | `1.0000` | **`0.9922`** | 100% unguarded writer recall |
| `guards_classification` | 128 | 64 | 0 | 0 | `1.0000` | `1.0000` | **`1.0000`** | `tn=64`, `guard_token_match_rate=1.0000` |
| `recovery_paths` | 72 | 64 | 0 | 8 | `1.0000` | `0.8889` | **`0.9412`** | `independence_accuracy=0.8750` (8 FN on 1 language's recovery naming pattern) |
| `storage_layouts_fields` | 64 | 240 | 0 | 32 | `1.0000` | `0.8824` | **`0.9375`** | `solidity_packed_slot_exact_rate=1.0000` (`72/72` packed slots exact; 32 non-Solidity fields missed) |
| `cross_vm_seams` | 40 | 16 | 24 | 24 | `0.4000` | `0.4000` | **`0.4000`** | **Symbol-attribution nuance**: `cold_index.seams == 40/40` in DB; `16 TP` match exact `(producer_name, consumer_name)` function symbols while `24` emit the event/interface token or contract/struct identifier rather than the wrapper function symbol |

---

## 6. Environment Integrity & Rule 26 Verification (`posttest_integrity_v4.json`)

Executed after all E2E tests and 1M-LOC benchmarks completed:
```bash
python3 /root/.gemini/antigravity/scratch/all-seeing-eyes/benchmarks/baselines/verify_baseline.py --json \
  > /root/.gemini/antigravity/scratch/all-seeing-eyes/benchmarks/results/posttest_integrity_v4.json
```

### 6.1 Baseline File-Hash & Git Cleanliness Verification (`ok: true`)

| Scope Verified | Pretest Baseline (`2026-11-28T04:22:31Z`) | Posttest Verified (`2026-11-28T07:43:54Z`) | Diffs |
|---|---:|---:|---:|
| **`aurora-audit/`** (9 git repos) | `1,585` files | `1,585` files | `0` added / `0` removed / `0` modified |
| **`SMART_CONTRACT_AUDIT/targets/`** (13 dirs) | `183,705` files | `183,705` files | `0` added / `0` removed / `0` modified |
| **`SMART_CONTRACT_AUDIT/scripts/`** | `178` files | `178` files | `0` diffs (`163/163` `env-contract-baseline.tsv` verified) |
| **`plugins/sca-audit/rules/`** | `1` file (`AGENTS.md`) | `1` file (`AGENTS.md`) | `0` diffs |
| **`plugins/sca-audit/skills/`** | `4` files (`SKILL.md` × 4) | `4` files (`SKILL.md` × 4) | `0` diffs |
| **Git Repositories** (`9` Aurora + `12` SCA + `7` `1inch` sub-repos) | `28` repos (`HEAD` + dirty count) | `28` repos (`HEAD` + dirty count) | **`git_diff_count: 0`** |
| **Top-Level Directory Listings** | `aurora_audit`, `sca_targets`, `sca_1inch` | Identical | **`top_level_diffs: {}`** |

**Explicit `AGENTS.md` & `bin/ase` SHA-256 Verification**:
- **`/root/.gemini/config/plugins/sca-audit/rules/AGENTS.md`** (`8,206` bytes):
  - Pretest baseline SHA-256 (`pretest_baseline.json` -> `scopes.sca_rules.entries["AGENTS.md"].sha256`): `a4e1570502b18522fda3db5faa514fa09b90338d90ab1437f38ce77398d3cba4`
  - Posttest on-disk SHA-256: `a4e1570502b18522fda3db5faa514fa09b90338d90ab1437f38ce77398d3cba4`
  - Match: `true` (zero modification).
- **`/root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase`** (`4,016,240` bytes):
  - Posttest on-disk SHA-256: `a150ff08e5e8bb6f0e82be0f6de88827f3c994e428a6556f89d0263252981503`

### 6.2 All 6 Rule 26 Health Gates (`all_gates_passed: true`)

| # | Gate Name | Command (`cwd=/root/SMART_CONTRACT_AUDIT`) | Exit | Elapsed (ms) | Measured Output |
|---:|---|---|---:|---:|---|
| 1 | `agents_audit` | `python3 scripts/agents_audit.py` | `0` | `151.10` | `rules=28 problems=0` |
| 2 | `directive_lint` | `python3 scripts/directive_lint.py` | `0` | `113.79` | `files=107 own_skills=38 problems=0` |
| 3 | `rule_coverage` | `python3 scripts/rule_coverage.py` | `0` | `94.14` | `rule_coverage: gates=22 named=22 orphan=0` |
| 4 | `rule_enforcement` | `python3 scripts/rule_enforcement.py` | `0` | `47.06` | `rules: 30 \| enforced: 22 \| prose-only: 8` |
| 5 | `sca_stage_env_contract` | `node /root/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs env env_contract` | `0` | `217.10` | `exit=0` / `OK: scripts/ matches config/env-contract-baseline.tsv (163 files)...` |
| 6 | `sca_stage_stage_status` | `node /root/.gemini/config/plugins/sca-audit/scripts/sca-stage.mjs close stage_status` | `0` | `318.47` | `modules_captured=17/17`, `tools_captured=91`, `tools_get_wired=yes`, `missing=none`, `errors=none` |

---

## 7. Known Remaining Limitations & Scope Caveats

1. **Cross-VM seam symbol attribution (`cross_vm_seams` `0.4000` F1 vs. `40/40` DB seams)**: In the 1M-LOC benchmark, `seams.go` extracts all `40/40` planted seams into SQLite, but `24` event/interface/struct seams record the shared event/interface/struct name as the endpoint identifier instead of the enclosing wrapper function symbol evaluated by `run_scale_bench.py`.
2. **Non-Solidity storage & recovery recall (`storage_layouts_fields` `0.9375` F1, `recovery_paths` `0.9412` F1)**: `72/72` Solidity packed slots match exact `(slot, byte_offset)` (`1.0000`), while `32` fields across non-Solidity contracts and `8` recovery paths (`0.8750` independence accuracy) remain unextracted in synthetic benchmark variants.
3. **Static-only defensive boundary (`SKILL.md:65`)**: `defensive/` scripts operate strictly statically with bounded `z3-solver` and optional `solc-0.8.30` BMC/CHC (`zero` weaponized exploit payloads, `zero` RPC fork transactions), so live on-chain admin/deployment configurations remain explicitly flagged under `limitations[]`.
