# TEST_INFRA — All-Seeing Eyes Opaque-Box 4-Tier E2E Test Infrastructure

## 1. Testing Philosophy & Methodology

This E2E suite is **strictly opaque-box and requirement-driven**, verifying `bin/ase` and `defensive/` scripts solely through their documented CLI interfaces (`--json` stdout, exit codes, and SQLite DB artifacts) defined in `PROJECT.md § Interface Contracts`.

We combine four complementary test design disciplines:
1. **Category-Partition Testing (Tier 1 — Features)**: Partitions each CLI command and defensive helper into isolated functional behaviors across polyglot inputs (Go, Vyper, Solidity, TypeScript, Rust, Move, Cairo, FunC).
2. **Boundary Value Analysis & Adversarial Testing (Tier 2 — Boundaries)**: Exercises extreme and malformed boundaries: empty directories, missing DBs, missing symbols, >20-hop call chains (24 hops), >8-callee fan-out (14 callees, proving absence of `[:8]` truncation), >5,000-line single files (5,430 lines), tight `--budget-lines`, leading-space filenames (` .catalog-info.yaml`, ` .edge.sol`), corrupted syntax recovery, and incremental add/modify/delete cycles.
3. **Pairwise & Cross-VM Combinatorial Testing (Tier 3 — Cross-VM)**: Verifies cross-language/cross-VM seam linking across all 8 VM/language pairs (`Solidity<->TS`, `NEAR<->Aurora/Solidity`, `Solana<->TS/EVM`, `Move<->TS`, `Cairo<->Bridge`, `FunC<->TS`, `Go<->Solidity`, `Vyper<->TS`) plus multi-query composition (`seams -> callgraph -> slice`, `stateflow -> recovery`, `storage -> stateflow`).
4. **Real-World Workload & Defensive Integrity (Tier 4 & Defensive E2E)**: Runs end-to-end against all **22 real read-only target directories** (9 in `/root/.gemini/antigravity/scratch/aurora-audit/` + 13 in `/root/SMART_CONTRACT_AUDIT/targets/`), measures per-repo indexing metrics (`files`, `total_lines`, `languages`, `symbols`, `edges`, `seams`, `cold_ms`, `peak_rss_kb`), and executes `defensive/verify_claim.py` & `defensive/check_invariants.py` verifying `PASS`/`FALSIFIED` positive/negative controls with **zero weaponized exploit payloads**.

## 2. Authoritative Expected Output Sources

Every assertion derives expected values from an authoritative oracle—never reverse-engineered from M1/M2 implementation internals:
- **`tests/e2e/fixtures/fixtures_ground_truth.json`**: Exact ground-truth symbols, call edges, guards, state variables, storage structs/fields, recovery paths, cross-VM seams, and positive/negative control claim specs for `go_bridge/`, `vyper_vault/`, `cross_vm_pairs/`, and `edge_cases/`.
- **`PROJECT.md § Interface Contracts`**: Required CLI flags, `--json` top-level schema keys (`files_indexed`, `files_skipped_unchanged`, `total_lines`, `languages`, `symbols`, `edges`, `seams`, `elapsed_ms`, `peak_rss_kb`), and verdict bands (`PASS`, `FALSIFIED`, `INCONCLUSIVE`).
- **`survey_targets.md` & `tests/e2e/manifests/targets_meta.json`**: Ground-truth inventory, languages, and special edge cases (such as `aurora-forwarder-contracts/fees/ .catalog-info.yaml`) across all 22 real target repositories.

## 3. Feature Inventory & Minimum Threshold Coverage

| Feature ID | CLI / Script Contract | Tier 1 (Happy Path) | Tier 2 (Boundaries) | Tier 3 (Cross-VM / Pairwise) | Tier 4 / Defensive | Follow-up (`tier_followup.py`) |
|---|---|---|---|---|---|---|
| **F-CLI-1** | `ase index <roots...> --db <db> [--workers N] [--incremental] [--roots-file <file>] --json` | >= 5 tests | >= 5 tests | Combined 8-pair index | All 22 repos individual + combined | `0`-change fast exit & `.yarn` skip |
| **F-CLI-2** | `ase query callgraph --db <db> --symbol <sym> [--direction callers\|callees\|both] [--depth N] --json` | >= 5 tests | >= 5 tests | `seams -> callgraph` composition | Non-empty edges on real targets | Indexed SQLite BFS (`< 500 ms`) |
| **F-CLI-3** | `ase query slice --db <db> --symbol <sym> [--depth N] [--budget-lines N] --json` | >= 5 tests | >= 5 tests | `callgraph -> slice` composition | Budgeted slices on real contracts | `<= 40 KB` cap & SQL-filtered `state_flows` |
| **F-CLI-4** | `ase query stateflow --db <db> [--state <var>] [--repo <name>] --json` | >= 5 tests | >= 5 tests | `stateflow -> recovery` parity | State writers on real vaults/bridges | Function-scoped `state_flows` parity |
| **F-CLI-5** | `ase query storage --db <db> [--contract <name>] --json` | >= 5 tests | >= 5 tests | `storage -> stateflow` parity | EVM/Move/Rust/Cairo/FunC storage | Idempotent `storage_slots` on `--incremental` |
| **F-CLI-6** | `ase query seams --db <db> --json` | >= 5 tests | >= 5 tests | All 8 cross-VM pair links | Real cross-VM seams (`omni-bridge`, `relay-*`, `aurora-*`) | Repo/manifest-scoped seams (no Cartesian bare pairs) |
| **F-CLI-7** | `ase query recovery --db <db> [--symbol <sym>] --json` | >= 5 tests | >= 5 tests | Recovery independence composition | Escape hatches on real targets | Covered via Tier 1–4 & Defensive |
| **F-CLI-8** | `ase stats --db <db> --json` | >= 5 tests | >= 5 tests | Combined polyglot language counts | Per-repo stats & RSS/time JSON | Materialized L0 `stats_snapshot_json` (`< 100 ms`) |
| **F-DEF-1** | `defensive/verify_claim.py` & `defensive/check_invariants.py` | >= 5 tests | >= 5 tests | Cross-VM invariant checks | Real target claim & invariant suite + zero-exploit scan | — |

**Minimum & Current Live Counts**:
- Tier 1 (`tier1_features.py`): **45 tests** (5 per feature across all 9 features)
- Tier 2 (`tier2_boundaries.py`): **45 tests** (5 per feature across all 9 features)
- Tier 3 (`tier3_cross_vm.py`): **12 tests** (8 cross-VM pair tests + 4 pairwise query composition tests)
- Tier 4 (`tier4_real_targets.py`): **23 tests** (22 per-repo workload tests + 1 combined multi-repo workload test)
- Defensive E2E (`test_defensive_e2e.py`): **7 tests** (6+ minimum: Go/Vyper controls, cross-VM/`ember`/`omni-bridge` invariant sweeps, `defensive/claims/*.json`, `solc-0.8.30` Z3 BMC, zero-exploit scan)
- Follow-up Regressions (`tier_followup.py`): **7 tests** (Follow-up #1–4 fixes: indexed BFS callgraph, materialized L0 `stats`, `<= 40 KB` slice cap & SQL-filtered `state_flows`, repo-scoped `seams`, 0-change `--incremental`, idempotent `storage_slots`, `.yarn` skip)
- **Total**: **139 tests** (`132` core Tiers 1–4 + Defensive + `7` Follow-up regressions)

## 4. Module Layout (`tests/e2e/`)

```
tests/e2e/
├── TEST_INFRA.md                 # This specification
├── TEST_READY.md                 # Verification gate summary & latest run telemetry
├── e2e_lib.py                    # Subprocess runners (AseRunner, DefensiveRunner), schema validators, JSON normalizers, temp lifecycle
├── conftest_e2e.py               # E2EConfig, E2ETestCase, session fixture DB cache, structured telemetry
├── tier1_features.py             # 45 happy-path tests across F-CLI-1..8 & F-DEF-1
├── tier2_boundaries.py           # 45 boundary/adversarial tests across F-CLI-1..8 & F-DEF-1
├── tier3_cross_vm.py             # 12 cross-VM pair & query-composition tests
├── tier4_real_targets.py         # All 22 target directories workload + combined DB + metrics JSON
├── tier_followup.py              # 7 Follow-up #1–4 regression tests
├── test_defensive_e2e.py         # 7 defensive claim & invariant verification tests with zero-exploit assertion
├── run_e2e.py                    # Unified CLI runner (--tiers 1,2,3,4,defensive,followup, --ase-bin, --mode mock|live, --output-json)
├── manifests/                    # Owned by M4-A1 (targets_meta.json, etc.)
├── results/                      # Structured JSON output reports (live_e2e_full_*.json, followup_regressions_*.json)
└── fixtures/
    ├── fixtures_ground_truth.json
    ├── go_bridge/
    ├── vyper_vault/
    ├── cross_vm_pairs/
    └── edge_cases/
```

## 5. Safety, Isolation & Hook Compliance

1. **Read-Only Targets**: Tests NEVER write into `/root/.gemini/antigravity/scratch/aurora-audit/` or `/root/SMART_CONTRACT_AUDIT/targets/`. All DBs and mutable incremental copies are created in isolated temporary directories and deleted on teardown.
2. **`read-mediation` Hook Compliance**: Target path strings are constructed strictly inside `.py` files under `tests/e2e/` and passed to `bin/ase` via CLI arguments or `--roots-file` manifests—never via inline shell scripts mixing `targets/` with `cat`/`open`/`Path`.
3. **Zero Weaponized Exploit Payloads**: `e2e_lib.py` and `test_defensive_e2e.py` assert that defensive outputs contain zero exploit-payload signatures or private-key/anvil-cheatcode artifacts.

## 6. Running the Suite

```bash
# Dry-run Tiers 1-3 against mock or live binary
python3 tests/e2e/run_e2e.py --tiers 1,2,3 --ase-bin /path/to/ase --mode mock

# Follow-up #1–4 regression suite
python3 tests/e2e/run_e2e.py --tiers followup --mode live --output-json tests/e2e/results/followup_regressions_v4.json -v

# Full live E2E run across Tiers 1-4 + defensive checks (132 tests)
python3 tests/e2e/run_e2e.py --tiers 1,2,3,4,defensive --mode live --output-json tests/e2e/results/live_e2e_full_v4.json -v

# All 139 tests in a single invocation
python3 tests/e2e/run_e2e.py --tiers 1,2,3,4,defensive,followup --mode live --output-json tests/e2e/results/live_e2e_all_v4.json -v
```
