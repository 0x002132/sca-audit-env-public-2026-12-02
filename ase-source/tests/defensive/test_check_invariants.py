"""Tests for defensive/check_invariants.py 5 structural & semantic sweeps."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from defensive.check_invariants import main as inv_main, run_invariant_checks

FIXTURES_DIR = ROOT / "tests" / "defensive" / "fixtures"


class CheckInvariantsTests(unittest.TestCase):
    def test_detects_coupled_writer_and_sibling_parity_violations(self) -> None:
        report = run_invariant_checks(fixture_path=FIXTURES_DIR / "move_coupled_skew_fixture.json")
        checks_violated = {f.check for f in report.findings if f.status == "VIOLATED"}
        self.assertIn("coupled-writers", checks_violated)
        self.assertIn("sibling-parity", checks_violated)
        self.assertGreater(report.summary["violated"], 0)
        self.assertFalse(report.safety_attestation["weaponized_payloads"])

    def test_detects_storage_collision_recovery_and_cross_vm_seams(self) -> None:
        report = run_invariant_checks(fixture_path=FIXTURES_DIR / "storage_collision_fixture.json")
        checks_violated = {f.check for f in report.findings if f.status == "VIOLATED"}
        self.assertEqual(
            checks_violated,
            {"sibling-parity", "recovery-independence", "storage-collision", "cross-vm-seams"},
        )

    def test_clean_directory_fixture_passes_with_zero_violations(self) -> None:
        report = run_invariant_checks(fixture_path=FIXTURES_DIR / "per_query_dir_fixture")
        self.assertEqual(report.summary["violated"], 0)
        rc = inv_main(
            [
                "--fixture",
                str(FIXTURES_DIR / "per_query_dir_fixture"),
                "--fail-on-violations",
            ]
        )
        self.assertEqual(rc, 0)

    def test_fail_on_violations_exit_code_2_and_both_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            rc = inv_main(
                [
                    "--fixture",
                    str(FIXTURES_DIR / "rust_cross_repo_seam_fixture.json"),
                    "--format",
                    "both",
                    "--out",
                    tmpdir + "/",
                    "--fail-on-violations",
                ]
            )
            self.assertEqual(rc, 2)
            json_out = Path(tmpdir) / "invariants_report.json"
            md_out = Path(tmpdir) / "invariants_report.md"
            self.assertTrue(json_out.exists())
            self.assertTrue(md_out.exists())
            data = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertGreater(data["summary"]["violated"], 0)
            self.assertIn("Defensive Structural & Semantic Invariant Sweep", md_out.read_text(encoding="utf-8"))

    def test_m1_coupled_writers_sweep_and_repo_partitioning(self) -> None:
        fixture = {
            "stats": {"files_indexed": 10, "total_lines": 500, "languages": {"move": 10}, "symbols": 20, "edges": 30, "seams": 0},
            "stateflow": {
                "states": ["supply", "shared_counter", "guarded_only"],
                "transitions": [
                    {"function_fqn": "repo_a::Token::mint_guarded", "state_name": "supply", "op_kind": "mint", "is_guarded": True, "rel_path": "a/Token.move", "line": 10},
                    {"function_fqn": "repo_a::Token::mint_unguarded", "state_name": "supply", "op_kind": "mint", "is_guarded": False, "rel_path": "a/Token.move", "line": 25},
                    {"function_fqn": "repo_a::Mod::inc_a", "state_name": "shared_counter", "op_kind": "write", "is_guarded": True, "rel_path": "a/Mod.move", "line": 30},
                    {"function_fqn": "repo_b::Mod::inc_b", "state_name": "shared_counter", "op_kind": "write", "is_guarded": False, "rel_path": "b/Mod.move", "line": 40},
                    {"function_fqn": "repo_a::Vault::safe_set", "state_name": "guarded_only", "op_kind": "write", "is_guarded": True, "rel_path": "a/Vault.move", "line": 50},
                ],
                "coupled_writers": [
                    {
                        "state_name": "supply",
                        "writers": ["repo_a::Token::mint_guarded", "repo_a::Token::mint_unguarded"],
                        "guarded_writers": ["repo_a::Token::mint_guarded"],
                        "unguarded_writers": ["repo_a::Token::mint_unguarded"],
                        "op_kinds": ["mint"],
                    },
                    {
                        "state_name": "shared_counter",
                        "writers": ["repo_a::Mod::inc_a", "repo_b::Mod::inc_b"],
                        "guarded_writers": ["repo_a::Mod::inc_a"],
                        "unguarded_writers": ["repo_b::Mod::inc_b"],
                        "op_kinds": ["write"],
                    },
                    {
                        "state_name": "guarded_only",
                        "writers": ["repo_a::Vault::safe_set"],
                        "guarded_writers": ["repo_a::Vault::safe_set"],
                        "unguarded_writers": [],
                        "op_kinds": ["write"],
                    },
                ],
                "unguarded_writers": [
                    {"function_fqn": "repo_a::Token::mint_unguarded", "state_name": "supply", "op_kind": "mint", "is_guarded": False, "rel_path": "a/Token.move", "line": 25},
                    {"function_fqn": "repo_b::Mod::inc_b", "state_name": "shared_counter", "op_kind": "write", "is_guarded": False, "rel_path": "b/Mod.move", "line": 40},
                ],
            },
            "storage": {"layouts": []},
            "seams": {"seams": []},
            "recovery": {"recovery_paths": []},
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            fix_path = Path(tmpdir) / "m1_coupled_fixture.json"
            fix_path.write_text(json.dumps(fixture), encoding="utf-8")

            cw_rep = run_invariant_checks(fixture_path=fix_path, checks=["coupled-writers"])
            self.assertEqual(cw_rep.summary["violated"], 0)
            self.assertGreater(cw_rep.summary["passed"], 0)

            sp_rep = run_invariant_checks(fixture_path=fix_path, checks=["sibling-parity"])
            self.assertEqual(sp_rep.summary["violated"], 1)
            self.assertEqual(sp_rep.findings[0].symbol, "repo_a::Token::mint_unguarded")
            self.assertGreater(sp_rep.summary["passed"], 0)

            # Guarded-only coupled_writers group must credit passed > 0 in sibling-parity
            guarded_only_fix = dict(fixture)
            guarded_only_fix["stateflow"] = {
                "states": ["guarded_only"],
                "transitions": [
                    {"function_fqn": "repo_a::Vault::safe_set", "state_name": "guarded_only", "op_kind": "write", "is_guarded": True, "rel_path": "a/Vault.move", "line": 50}
                ],
                "coupled_writers": [
                    {
                        "state_name": "guarded_only",
                        "writers": ["repo_a::Vault::safe_set"],
                        "guarded_writers": ["repo_a::Vault::safe_set"],
                        "unguarded_writers": [],
                        "op_kinds": ["write"],
                    }
                ],
                "unguarded_writers": [],
            }
            g_path = Path(tmpdir) / "guarded_only.json"
            g_path.write_text(json.dumps(guarded_only_fix), encoding="utf-8")
            g_rep = run_invariant_checks(fixture_path=g_path, checks=["sibling-parity"])
            self.assertEqual(g_rep.summary["violated"], 0)
            self.assertGreater(g_rep.summary["total_checked"], 0)
            self.assertGreater(g_rep.summary["passed"], 0)

    def test_storage_collision_propagates_group_rel_path(self) -> None:
        fixture = {
            "stats": {"files_indexed": 2, "total_lines": 50, "languages": {"solidity": 2}, "symbols": 4, "edges": 2, "seams": 0},
            "stateflow": {"states": ["x"], "transitions": [], "unguarded_writers": []},
            "storage": {
                "layouts": [
                    {
                        "contract": "UpgradeableBox",
                        "language": "solidity",
                        "vm_family": "evm",
                        "rel_path": "contracts/UpgradeableBox.sol",
                        "slots": [
                            {"var_name": "owner", "slot_index": 0, "byte_offset": 0, "byte_size": 20, "line": 8},
                            {"var_name": "counter", "slot_index": 0, "byte_offset": 0, "byte_size": 32, "line": 9},
                        ],
                        "collisions": [],
                    }
                ]
            },
            "seams": {"seams": []},
            "recovery": {"recovery_paths": []},
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            fix_path = Path(tmpdir) / "storage_relpath.json"
            fix_path.write_text(json.dumps(fixture), encoding="utf-8")
            rep = run_invariant_checks(fixture_path=fix_path, checks=["storage-collision"])
            self.assertEqual(rep.summary["violated"], 1)
            self.assertEqual(rep.findings[0].file, "contracts/UpgradeableBox.sol")
            self.assertEqual(rep.findings[0].line, 9)

    def test_sibling_parity_not_masked_by_test_or_read_unguarded_paths(self) -> None:
        fixture = {
            "stats": {"files_indexed": 4, "total_lines": 120, "languages": {"solidity": 4}, "symbols": 8, "edges": 4, "seams": 0},
            "stateflow": {
                "states": ["supply", "other"],
                "transitions": [
                    {"function_fqn": "repoA::Pool::mint", "state_name": "supply", "op_kind": "mint", "is_guarded": True, "rel_path": "src/Pool.sol", "line": 15},
                    {"function_fqn": "repoA::Pool::burn", "state_name": "supply", "op_kind": "burn", "is_guarded": False, "rel_path": "src/Pool.sol", "line": 30},
                ],
                "coupled_writers": [
                    {
                        "state_name": "supply",
                        "writers": ["repoA::Pool::mint", "repoA::Pool::burn"],
                        "guarded_writers": ["repoA::Pool::mint"],
                        "unguarded_writers": ["repoA::Pool::burn"],
                        "op_kinds": ["mint", "burn"],
                    }
                ],
                "unguarded_writers": [
                    {"function_fqn": "repoA::T::test_x", "state_name": "other", "op_kind": "read", "rel_path": "test/T.t.sol", "line": 9},
                ],
            },
            "storage": {"layouts": []},
            "seams": {"seams": []},
            "recovery": {"recovery_paths": []},
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            fix_path = Path(tmpdir) / "sibling_masking.json"
            fix_path.write_text(json.dumps(fixture), encoding="utf-8")
            rep = run_invariant_checks(fixture_path=fix_path, checks=["sibling-parity"])
            self.assertEqual(rep.summary["violated"], 1)
            self.assertEqual(rep.summary["passed"], 0)
            self.assertEqual(rep.findings[0].symbol, "repoA::Pool::burn")
            self.assertEqual(rep.findings[0].file, "src/Pool.sol")
            self.assertEqual(rep.findings[0].line, 30)

    def test_recovery_independence_partitions_by_repo_prefix(self) -> None:
        fixture = {
            "stats": {"files_indexed": 4, "total_lines": 100, "languages": {"solidity": 4}, "symbols": 6, "edges": 2, "seams": 0},
            "stateflow": {
                "states": ["frozen_lock"],
                "transitions": [
                    {"function_fqn": "repoA::Bridge::freeze", "repo": "repoA", "state_name": "frozen_lock", "op_kind": "pause", "is_guarded": True, "rel_path": "repoA/Bridge.sol", "line": 20}
                ],
                "unguarded_writers": [],
            },
            "storage": {"layouts": []},
            "seams": {"seams": []},
            "recovery": {
                "recovery_paths": [
                    {
                        "fqn": "repoB::Admin::emergency_exit",
                        "recovery_kind": "emergency",
                        "independent_of_corrupted_state": True,
                        "rel_path": "repoB/Admin.sol",
                        "line": 44,
                    }
                ]
            },
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            fix_path = Path(tmpdir) / "rec_cross_repo.json"
            fix_path.write_text(json.dumps(fixture), encoding="utf-8")
            rep = run_invariant_checks(fixture_path=fix_path, checks=["recovery-independence"])
            self.assertEqual(rep.summary["violated"], 1)
            self.assertEqual(rep.summary["passed"], 0)
            self.assertEqual(rep.findings[0].symbol, "repoA::frozen_lock")
            self.assertEqual(rep.findings[0].evidence["repo"], "repoA")

    def test_mutating_ops_include_increment_decrement_and_collection_mutations(self) -> None:
        for op in ("increment", "decrement", "insert", "remove", "delete", "transfer_in", "transfer_out", "lock", "unlock"):
            with self.subTest(op=op):
                fixture = {
                    "stats": {"files_indexed": 2, "total_lines": 80, "languages": {"solidity": 2}, "symbols": 4, "edges": 2, "seams": 0},
                    "stateflow": {
                        "states": ["total_deposits"],
                        "transitions": [
                            {"function_fqn": "repoA::Vault::deposit", "state_name": "total_deposits", "op_kind": op, "is_guarded": True, "rel_path": "src/Vault.sol", "line": 12},
                            {"function_fqn": "repoA::Vault::adjust", "state_name": "total_deposits", "op_kind": op, "is_guarded": False, "rel_path": "src/Vault.sol", "line": 28},
                        ],
                        "coupled_writers": [
                            {
                                "state_name": "total_deposits",
                                "writers": ["repoA::Vault::deposit", "repoA::Vault::adjust"],
                                "guarded_writers": ["repoA::Vault::deposit"],
                                "unguarded_writers": ["repoA::Vault::adjust"],
                                "op_kinds": [op],
                            }
                        ],
                        "unguarded_writers": [
                            {"function_fqn": "repoA::Vault::adjust", "state_name": "total_deposits", "op_kind": op, "rel_path": "src/Vault.sol", "line": 28},
                        ],
                    },
                    "storage": {"layouts": []},
                    "seams": {"seams": []},
                    "recovery": {"recovery_paths": []},
                }
                with tempfile.TemporaryDirectory() as tmpdir:
                    fix_path = Path(tmpdir) / f"op_{op}.json"
                    fix_path.write_text(json.dumps(fixture), encoding="utf-8")
                    sp_rep = run_invariant_checks(fixture_path=fix_path, checks=["sibling-parity"])
                    self.assertEqual(sp_rep.summary["violated"], 1)
                    self.assertEqual(sp_rep.findings[0].symbol, "repoA::Vault::adjust")
                    self.assertEqual(sp_rep.findings[0].file, "src/Vault.sol")
                    self.assertEqual(sp_rep.findings[0].line, 28)

    def test_defect5_container_scoping_clock_filtering_and_multi_var_dedup(self) -> None:
        fixture = {
            "stats": {"files_indexed": 6, "total_lines": 200, "languages": {"solidity": 4, "move": 2}, "symbols": 12, "edges": 6, "seams": 0},
            "stateflow": {
                "states": ["fee", "clock.timestamp_ms", "block.timestamp", "get_reserve", "assets", "shares"],
                "transitions": [
                    # Different containers in same repo must NOT trigger sibling-parity across contracts
                    {"function_fqn": "repoA::ContractOne::setFee", "repo": "repoA", "state_name": "fee", "op_kind": "write", "is_guarded": True, "rel_path": "src/One.sol", "line": 10},
                    {"function_fqn": "repoA::ContractTwo::setFee", "repo": "repoA", "state_name": "fee", "op_kind": "write", "is_guarded": False, "rel_path": "src/Two.sol", "line": 20},
                    # Clocks & getters must be filtered
                    {"function_fqn": "repoA::Calc::step", "repo": "repoA", "state_name": "clock.timestamp_ms", "op_kind": "lock", "is_guarded": False, "rel_path": "src/Calc.move", "line": 30},
                    {"function_fqn": "repoA::Calc::admin", "repo": "repoA", "state_name": "clock.timestamp_ms", "op_kind": "lock", "is_guarded": True, "rel_path": "src/Calc.move", "line": 40},
                    {"function_fqn": "repoA::Oracle::snap", "repo": "repoA", "state_name": "get_reserve", "op_kind": "read", "is_guarded": False, "rel_path": "src/Oracle.sol", "line": 50},
                    # Test/Handler/E2E/Fixture/Mock contracts must be filtered
                    {"function_fqn": "repoA::V4VaultHandler::poke", "repo": "repoA", "state_name": "fee", "op_kind": "write", "is_guarded": False, "rel_path": "src/V4VaultHandler.sol", "line": 60},
                    {"function_fqn": "repoA::UnichainForkHookathonE2E::run", "repo": "repoA", "state_name": "fee", "op_kind": "write", "is_guarded": False, "rel_path": "src/UnichainForkHookathonE2E.sol", "line": 70},
                    # Genuine multi-variable coupled skew inside repoA::Pool (assets & shares co-written in deposit & withdraw, omitted in skim)
                    {"function_fqn": "repoA::Pool::deposit", "repo": "repoA", "state_name": "assets", "op_kind": "increment", "is_guarded": True, "rel_path": "src/Pool.sol", "line": 100},
                    {"function_fqn": "repoA::Pool::deposit", "repo": "repoA", "state_name": "shares", "op_kind": "mint", "is_guarded": True, "rel_path": "src/Pool.sol", "line": 101},
                    {"function_fqn": "repoA::Pool::withdraw", "repo": "repoA", "state_name": "assets", "op_kind": "decrement", "is_guarded": True, "rel_path": "src/Pool.sol", "line": 110},
                    {"function_fqn": "repoA::Pool::withdraw", "repo": "repoA", "state_name": "shares", "op_kind": "burn", "is_guarded": True, "rel_path": "src/Pool.sol", "line": 111},
                    {"function_fqn": "repoA::Pool::skim", "repo": "repoA", "state_name": "assets", "op_kind": "decrement", "is_guarded": True, "rel_path": "src/Pool.sol", "line": 120},
                ],
                "coupled_writers": [
                    {
                        "state_name": "fee",
                        "writers": ["repoA::ContractOne::setFee", "repoA::ContractTwo::setFee", "repoA::V4VaultHandler::poke", "repoA::UnichainForkHookathonE2E::run"],
                        "guarded_writers": ["repoA::ContractOne::setFee"],
                        "unguarded_writers": ["repoA::ContractTwo::setFee", "repoA::V4VaultHandler::poke", "repoA::UnichainForkHookathonE2E::run"],
                        "op_kinds": ["write"],
                    },
                    {
                        "state_name": "clock.timestamp_ms",
                        "writers": ["repoA::Calc::admin", "repoA::Calc::step"],
                        "guarded_writers": ["repoA::Calc::admin"],
                        "unguarded_writers": ["repoA::Calc::step"],
                        "op_kinds": ["lock"],
                    },
                ],
                "unguarded_writers": [
                    {"function_fqn": "repoA::ContractTwo::setFee", "repo": "repoA", "state_name": "fee", "op_kind": "write", "rel_path": "src/Two.sol", "line": 20},
                    {"function_fqn": "repoA::Calc::step", "repo": "repoA", "state_name": "clock.timestamp_ms", "op_kind": "lock", "rel_path": "src/Calc.move", "line": 30},
                    {"function_fqn": "repoA::V4VaultHandler::poke", "repo": "repoA", "state_name": "fee", "op_kind": "write", "rel_path": "src/V4VaultHandler.sol", "line": 60},
                ],
            },
            "storage": {"layouts": []},
            "seams": {"seams": []},
            "recovery": {"recovery_paths": []},
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            fpath = Path(tmpdir) / "defect5.json"
            fpath.write_text(json.dumps(fixture), encoding="utf-8")
            rep = run_invariant_checks(
                fixture_path=fpath, checks=["coupled-writers", "sibling-parity"]
            )
            sp_findings = [f for f in rep.findings if f.check == "sibling-parity"]
            cw_findings = [f for f in rep.findings if f.check == "coupled-writers"]
            self.assertEqual(sp_findings, [])
            self.assertEqual(len(cw_findings), 1)
            self.assertEqual(cw_findings[0].symbol, "repoA::Pool::skim")
            self.assertEqual(cw_findings[0].evidence["missing_coupled_writes"], ["shares"])

    def test_storage_collision_preserves_contract_symbol_id_and_filters_test_contracts(self) -> None:
        fixture = {
            "stats": {"files_indexed": 4, "total_lines": 120, "languages": {"solidity": 4}, "symbols": 10, "edges": 2, "seams": 0},
            "stateflow": {"states": [], "transitions": [], "unguarded_writers": []},
            "storage": {
                "layouts": [
                    {
                        "contract": "RelayAllocator",
                        "contract_symbol_id": 1001,
                        "language": "solidity",
                        "vm_family": "evm",
                        "slots": [
                            {"var_name": "payloadBuilders", "slot_index": 0, "byte_offset": 0, "byte_size": 32, "line": 10},
                        ],
                        "collisions": [],
                    },
                    {
                        "contract": "RelayAllocator",
                        "contract_symbol_id": 2002,
                        "language": "solidity",
                        "vm_family": "evm",
                        "slots": [
                            {"var_name": "usedWithdrawFeePaymentAuthorizations", "slot_index": 0, "byte_offset": 0, "byte_size": 32, "line": 153},
                        ],
                        "collisions": [],
                    },
                    {
                        "contract": "BaseTest",
                        "contract_symbol_id": 3003,
                        "language": "solidity",
                        "vm_family": "evm",
                        "slots": [
                            {"var_name": "alice", "slot_index": 0, "byte_offset": 0, "byte_size": 32, "line": 5},
                            {"var_name": "owner", "slot_index": 0, "byte_offset": 0, "byte_size": 20, "line": 6},
                        ],
                        "collisions": [
                            {"contract": "BaseTest", "symbol": "BaseTest.owner", "line": 6, "message": "Test overlap"},
                        ],
                    },
                ]
            },
            "seams": {"seams": []},
            "recovery": {"recovery_paths": []},
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            fpath = Path(tmpdir) / "storage_sym_id.json"
            fpath.write_text(json.dumps(fixture), encoding="utf-8")
            rep = run_invariant_checks(fixture_path=fpath, checks=["storage-collision"])
            self.assertEqual(rep.findings, [])
            self.assertEqual(rep.summary["violated"], 0)
            self.assertEqual(rep.summary["passed"], 2)

    def test_sibling_parity_filters_test_relpath_from_transitions_and_self_peers(self) -> None:
        fixture = {
            "stats": {"files_indexed": 4, "total_lines": 200, "languages": {"solidity": 4}, "symbols": 10, "edges": 4, "seams": 0},
            "stateflow": {
                "states": ["RelayHub.burn", "_finalizeWithdraw", "WithdrawRequestAlreadyProcessed"],
                "transitions": [
                    {
                        "function_fqn": "relay-settlement::RelayAllocator::_submitWithdrawRequest",
                        "repo": "relay-settlement",
                        "state_name": "RelayHub.burn",
                        "op_kind": "burn",
                        "is_guarded": False,
                        "rel_path": "smart-contracts/contracts/RelayAllocator.sol",
                        "line": 301,
                    },
                    {
                        "function_fqn": "relay-settlement::RelayAllocator::_submitWithdrawRequest",
                        "repo": "relay-settlement",
                        "state_name": "RelayHub.burn",
                        "op_kind": "burn",
                        "is_guarded": True,
                        "rel_path": "smart-contracts/test/arm-mainnet/livev2/RelayAllocator.sol",
                        "line": 538,
                    },
                    {
                        "function_fqn": "relay-settlement::RelayAllocator::_collectWithdrawFee",
                        "repo": "relay-settlement",
                        "state_name": "RelayHub.burn",
                        "op_kind": "burn",
                        "is_guarded": False,
                        "rel_path": "smart-contracts/test/arm-mainnet/livev2/RelayAllocator.sol",
                        "line": 734,
                    },
                    {
                        "function_fqn": "relay-settlement::RelayExecutor::execute",
                        "repo": "relay-settlement",
                        "state_name": "_finalizeWithdraw",
                        "op_kind": "transfer_out",
                        "is_guarded": True,
                        "rel_path": "smart-contracts/contracts/RelayExecutor.sol",
                        "line": 90,
                    },
                    {
                        "function_fqn": "relay-settlement::RelayExecutor::_execute",
                        "repo": "relay-settlement",
                        "state_name": "_finalizeWithdraw",
                        "op_kind": "transfer_out",
                        "is_guarded": False,
                        "rel_path": "smart-contracts/test/arm-mainnet/livev2/RelayExecutorV2.sol",
                        "line": 273,
                    },
                ],
                "coupled_writers": [
                    {
                        "state_name": "RelayHub.burn",
                        "writers": [
                            "relay-settlement::RelayAllocator::_submitWithdrawRequest",
                            "relay-settlement::RelayAllocator::_collectWithdrawFee",
                        ],
                        "guarded_writers": ["relay-settlement::RelayAllocator::_submitWithdrawRequest"],
                        "unguarded_writers": [
                            "relay-settlement::RelayAllocator::_submitWithdrawRequest",
                            "relay-settlement::RelayAllocator::_collectWithdrawFee",
                        ],
                        "op_kinds": ["burn"],
                    },
                    {
                        "state_name": "_finalizeWithdraw",
                        "writers": [
                            "relay-settlement::RelayExecutor::execute",
                            "relay-settlement::RelayExecutor::_execute",
                        ],
                        "guarded_writers": ["relay-settlement::RelayExecutor::execute"],
                        "unguarded_writers": ["relay-settlement::RelayExecutor::_execute"],
                        "op_kinds": ["transfer_out"],
                    },
                ],
                "unguarded_writers": [
                    {
                        "function_fqn": "relay-settlement::RelayAllocator::_submitWithdrawRequest",
                        "repo": "relay-settlement",
                        "state_name": "RelayHub.burn",
                        "op_kind": "burn",
                        "rel_path": "smart-contracts/contracts/RelayAllocator.sol",
                        "line": 301,
                    },
                    {
                        "function_fqn": "relay-settlement::RelayAllocator::_collectWithdrawFee",
                        "repo": "relay-settlement",
                        "state_name": "RelayHub.burn",
                        "op_kind": "burn",
                        "rel_path": "smart-contracts/test/arm-mainnet/livev2/RelayAllocator.sol",
                        "line": 734,
                    },
                    {
                        "function_fqn": "relay-settlement::RelayExecutor::_execute",
                        "repo": "relay-settlement",
                        "state_name": "_finalizeWithdraw",
                        "op_kind": "transfer_out",
                        "rel_path": "smart-contracts/test/arm-mainnet/livev2/RelayExecutorV2.sol",
                        "line": 273,
                    },
                ],
            },
            "storage": {"layouts": []},
            "seams": {"seams": []},
            "recovery": {"recovery_paths": []},
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            fpath = Path(tmpdir) / "sp_self_and_test.json"
            fpath.write_text(json.dumps(fixture), encoding="utf-8")
            rep = run_invariant_checks(fixture_path=fpath, checks=["sibling-parity"])
            self.assertEqual(rep.findings, [])
            self.assertEqual(rep.summary["violated"], 0)
            self.assertEqual(rep.summary["passed"], 2)


if __name__ == "__main__":
    unittest.main()
