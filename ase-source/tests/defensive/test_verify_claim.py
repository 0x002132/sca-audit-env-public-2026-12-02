"""Tests for defensive/verify_claim.py across PASS, FALSIFIED, INCONCLUSIVE & CLI modes."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from defensive.ase_client import DEFAULT_ASE_BIN
from defensive.models import ClaimSpec
from defensive.verify_claim import load_claim_spec, main as verify_main, verify_claim

CLAIMS_DIR = ROOT / "defensive" / "claims"
FIXTURES_DIR = ROOT / "tests" / "defensive" / "fixtures"


class VerifyClaimTests(unittest.TestCase):
    def test_pass_claim_navi_coupled_writer_skew(self) -> None:
        claim = load_claim_spec(CLAIMS_DIR / "navi_sui_dust_treasury_skew.json")
        report = verify_claim(claim, fixture_path=FIXTURES_DIR / "move_coupled_skew_fixture.json")
        self.assertEqual(report.verdict, "PASS")
        self.assertEqual(report.smt_result.target_sat, "SAT")
        self.assertEqual(report.smt_result.control_sat, "UNSAT")
        self.assertTrue(report.four_link_summary.link1_upstream_entry)
        self.assertTrue(report.four_link_summary.link2_unprivileged)
        self.assertTrue(report.four_link_summary.link3_consumer)
        self.assertTrue(report.four_link_summary.link4_delta_vs_control)
        self.assertFalse(report.safety_attestation["weaponized_payloads"])
        self.assertGreater(len(report.limitations), 0)

    def test_pass_claim_rust_cross_repo_seam_and_func_cross_vm(self) -> None:
        claim_rust = load_claim_spec(CLAIMS_DIR / "aurora_eth_connector_missing_refund_seam.json")
        rep_rust = verify_claim(claim_rust, fixture_path=FIXTURES_DIR / "rust_cross_repo_seam_fixture.json")
        self.assertEqual(rep_rust.verdict, "PASS")
        self.assertEqual(rep_rust.pillars["negative_control"].status, "PASS")

        claim_func = load_claim_spec(CLAIMS_DIR / "relay_depository_ton_jetton_gas_gap.json")
        rep_func = verify_claim(claim_func, fixture_path=FIXTURES_DIR / "func_cross_vm_fixture.json")
        self.assertEqual(rep_func.verdict, "PASS")
        self.assertEqual(rep_func.pillars["defensive_invariants"].status, "PASS")

    def test_falsified_claim_ember_bridgemint_and_v4lend_conservation(self) -> None:
        c_ember = load_claim_spec(CLAIMS_DIR / "ember_bridgemint_blacklist_falsified.json")
        r_ember = verify_claim(c_ember, fixture_path=FIXTURES_DIR / "solidity_guarded_control_fixture.json")
        self.assertEqual(r_ember.verdict, "FALSIFIED")
        self.assertEqual(r_ember.pillars["negative_control"].status, "FALSIFIED")
        self.assertEqual(r_ember.pillars["caller_consumer"].status, "FALSIFIED")
        self.assertGreater(len(r_ember.falsification_reasons), 0)

        c_v4 = load_claim_spec(CLAIMS_DIR / "v4lend_daily_net_inflow_conservation.json")
        r_v4 = verify_claim(c_v4, fixture_path=FIXTURES_DIR / "solidity_guarded_control_fixture.json")
        self.assertEqual(r_v4.verdict, "FALSIFIED")
        self.assertEqual(r_v4.smt_result.target_sat, "UNSAT")

    def test_directory_fixture_mode_and_freeze_recovery_falsification(self) -> None:
        claim = load_claim_spec(CLAIMS_DIR / "omni_bridge_aptos_last_admin_bitmap.json")
        report = verify_claim(claim, fixture_path=FIXTURES_DIR / "per_query_dir_fixture")
        self.assertEqual(report.verdict, "FALSIFIED")
        self.assertEqual(report.pillars["recovery_paths"].status, "FALSIFIED")
        self.assertIn("set_pause_flags", report.pillars["recovery_paths"].summary)

    def test_epistemic_trust_role_and_self_harm_falsification(self) -> None:
        base = json.loads((CLAIMS_DIR / "navi_sui_dust_treasury_skew.json").read_text(encoding="utf-8"))
        base["participants"]["trust_role"] = "DAO_ADMIN"
        rep_trust = verify_claim(
            ClaimSpec.from_dict(base),
            fixture_path=FIXTURES_DIR / "move_coupled_skew_fixture.json",
        )
        self.assertEqual(rep_trust.verdict, "FALSIFIED")
        self.assertEqual(rep_trust.pillars["caller_consumer"].status, "FALSIFIED")

        base["participants"]["trust_role"] = "none"
        base["links"]["victim_ne_mover"] = False
        rep_self = verify_claim(
            ClaimSpec.from_dict(base),
            fixture_path=FIXTURES_DIR / "move_coupled_skew_fixture.json",
        )
        self.assertEqual(rep_self.verdict, "FALSIFIED")
        self.assertIn("victim == mover", rep_self.pillars["caller_consumer"].summary)

    def test_inconclusive_strict_and_expect_exit_codes(self) -> None:
        rc_strict = verify_main(
            [
                "--fixture",
                str(FIXTURES_DIR / "inconclusive_unresolved_fixture.json"),
                "--symbol",
                "DynamicProxy.execute",
                "--claim-type",
                "missing_guard",
                "--strict",
            ]
        )
        self.assertEqual(rc_strict, 3)

        rc_mismatch = verify_main(
            [
                "--fixture",
                str(FIXTURES_DIR / "solidity_guarded_control_fixture.json"),
                "--claim-spec",
                str(CLAIMS_DIR / "ember_bridgemint_blacklist_falsified.json"),
                "--expect",
                "PASS",
            ]
        )
        self.assertEqual(rc_mismatch, 2)

    def test_cli_format_both_writes_json_and_markdown_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            rc = verify_main(
                [
                    "--fixture",
                    str(FIXTURES_DIR / "move_coupled_skew_fixture.json"),
                    "--claim-spec",
                    str(CLAIMS_DIR / "navi_sui_dust_treasury_skew.json"),
                    "--format",
                    "both",
                    "--out",
                    tmpdir + "/",
                    "--expect",
                    "PASS",
                ]
            )
            self.assertEqual(rc, 0)
            json_out = Path(tmpdir) / "clm-navi-sui-007.json"
            md_out = Path(tmpdir) / "clm-navi-sui-007.md"
            self.assertTrue(json_out.exists())
            self.assertTrue(md_out.exists())
            parsed = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(parsed["verdict"], "PASS")
            self.assertIn("4-Link Proof Summary", md_out.read_text(encoding="utf-8"))

    def test_cli_rejects_weaponized_spec_with_exit_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_spec = Path(tmpdir) / "bad_claim.json"
            bad_spec.write_text(
                json.dumps(
                    {
                        "claim_id": "BAD-01",
                        "title": "Bad",
                        "target_repo": "ember",
                        "language": "solidity",
                        "claim_type": "missing_guard",
                        "target": {"symbol": "Foo.bar"},
                        "calldata": "0x1234",
                    }
                ),
                encoding="utf-8",
            )
            rc = verify_main(
                [
                    "--fixture",
                    str(FIXTURES_DIR / "solidity_guarded_control_fixture.json"),
                    "--claim-spec",
                    str(bad_spec),
                ]
            )
            self.assertEqual(rc, 1)

    def test_unrelated_seams_and_readers_do_not_bypass_link3(self) -> None:
        fixture = {
            "stats": {"files_indexed": 5, "total_lines": 200, "languages": {"solidity": 5}, "symbols": 10, "edges": 10, "seams": 2},
            "slice": {
                "definition": {
                    "fqn": "iso_repo::Lonely::poke",
                    "name": "poke",
                    "rel_path": "Lonely.sol",
                    "start_line": 5,
                    "end_line": 9,
                    "language": "solidity",
                    "visibility": "external",
                    "repo": "iso_repo",
                    "parent_name": "Lonely",
                    "is_entrypoint": True,
                },
                "source_excerpt": "function poke(uint256 x) external { counter = x; }",
                "callers": [],
                "callees": [],
                "state_flows": [{"state_name": "counter", "op_kind": "write", "rel_path": "Lonely.sol", "line": 6}],
                "guards": [],
                "seams": [],
                "unresolved_edges": 0,
                "omitted_items": 0,
            },
            "callgraph": {
                "root_symbols": [{"fqn": "iso_repo::Lonely::poke", "rel_path": "Lonely.sol", "visibility": "external", "is_entrypoint": True}],
                "entrypoints": [{"fqn": "iso_repo::Lonely::poke", "rel_path": "Lonely.sol", "visibility": "external", "guards": []}],
                "callers": [],
                "callees": [],
                "unresolved_edges": 0,
            },
            "stateflow": {
                "states": ["counter", "other_var"],
                "transitions": [
                    {"function_fqn": "iso_repo::Lonely::poke", "repo": "iso_repo", "state_name": "counter", "op_kind": "write", "rel_path": "Lonely.sol", "line": 6},
                    {"function_fqn": "iso_repo::Other::readOther", "repo": "iso_repo", "state_name": "other_var", "op_kind": "read", "rel_path": "Other.sol", "line": 12},
                ],
                "unguarded_writers": [],
            },
            "storage": {"layouts": []},
            "seams": {
                "seams": [
                    {
                        "producer_repo": "omni-bridge",
                        "consumer_repo": "aurora-eth-connector",
                        "producer_name": "omni-bridge::Contract::finish_withdraw_v2",
                        "consumer_name": "aurora-eth-connector::OmniBridge::finish_withdraw_v2",
                        "shared_key": "finish_withdraw_v2",
                    }
                ]
            },
            "recovery": {"recovery_paths": []},
        }
        claim = ClaimSpec.from_dict(
            {
                "claim_id": "REG-LINK3-001",
                "title": "Isolated contract with zero consumers",
                "target_repo": "iso_repo",
                "language": "solidity",
                "claim_type": "missing_guard",
                "target": {"symbol": "iso_repo::Lonely::poke", "contract": "Lonely", "state_vars": ["counter"]},
                "control": {"expected_guards": ["onlyOwner"]},
                "links": {"upstream_guard_preserved": True, "downstream_consumers": [], "victim_ne_mover": True},
            }
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            fpath = Path(tmpdir) / "iso.json"
            fpath.write_text(json.dumps(fixture), encoding="utf-8")
            rep = verify_claim(claim, fixture_path=fpath)
            self.assertEqual(rep.verdict, "FALSIFIED")
            self.assertEqual(rep.pillars["caller_consumer"].status, "FALSIFIED")
            self.assertFalse(rep.four_link_summary.link3_consumer)

    def test_unresolved_symbol_and_test_unguarded_paths_not_promoted_to_pass(self) -> None:
        fixture = {
            "stats": {"files_indexed": 10, "total_lines": 500, "languages": {"solidity": 10}, "symbols": 20, "edges": 10, "seams": 0},
            "slice": {
                "definition": None,
                "callers": [],
                "callees": [],
                "state_flows": [],
                "guards": [],
                "unresolved_edges": 0,
                "omitted_items": 0,
            },
            "callgraph": {
                "root_symbols": [],
                "entrypoints": [],
                "callers": [],
                "callees": [],
                "unresolved_edges": 0,
            },
            "stateflow": {
                "states": ["x"],
                "transitions": [
                    {"function_fqn": "ember::Other::mut", "state_name": "x", "op_kind": "write", "rel_path": "contracts/Other.sol", "line": 10}
                ],
                "unguarded_writers": [
                    {"function_fqn": "ember::EmberVaultFour.t::test_foo", "state_name": "x", "op_kind": "write", "rel_path": "test/EmberVaultFour.t.sol", "line": 198},
                    {"function_fqn": "ember::EmberVaultValidator::validate", "state_name": "x", "op_kind": "write", "rel_path": "contracts/EmberVaultValidator.sol", "line": 131},
                ],
            },
            "storage": {"layouts": []},
            "seams": {"seams": []},
            "recovery": {"recovery_paths": []},
        }
        claim = ClaimSpec.from_dict(
            {
                "claim_id": "REG-UNRESOLVED-001",
                "title": "Nonexistent symbol missing guard",
                "target_repo": "ember",
                "language": "solidity",
                "claim_type": "missing_guard",
                "target": {"symbol": "nonexistent::Fake::foo"},
                "links": {"downstream_consumers": ["ember::Consumer::bar"]},
            }
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            fpath = Path(tmpdir) / "unresolved.json"
            fpath.write_text(json.dumps(fixture), encoding="utf-8")
            rep = verify_claim(claim, fixture_path=fpath)
            self.assertEqual(rep.verdict, "INCONCLUSIVE")
            self.assertEqual(rep.pillars["semantic_slice"].status, "INCONCLUSIVE")
            self.assertEqual(rep.pillars["caller_consumer"].status, "INCONCLUSIVE")
            self.assertEqual(rep.pillars["defensive_invariants"].status, "INCONCLUSIVE")
            self.assertFalse(rep.four_link_summary.link2_unprivileged)
            self.assertFalse(rep.four_link_summary.link3_consumer)

    def test_slice_omitted_items_cap_handled_gracefully(self) -> None:
        fixture = json.loads((FIXTURES_DIR / "move_coupled_skew_fixture.json").read_text(encoding="utf-8"))
        fixture["slices"]["logic::execute_withdraw"]["omitted_items"] = 17
        with tempfile.TemporaryDirectory() as tmpdir:
            fpath = Path(tmpdir) / "capped.json"
            fpath.write_text(json.dumps(fixture), encoding="utf-8")
            claim = load_claim_spec(CLAIMS_DIR / "navi_sui_dust_treasury_skew.json")
            rep = verify_claim(claim, fixture_path=fpath)
            self.assertEqual(rep.verdict, "PASS")
            self.assertEqual(rep.pillars["semantic_slice"].status, "PASS")
            self.assertEqual(rep.pillars["semantic_slice"].details["omitted_items"], 17)
            self.assertTrue(any("17 omitted item" in lim for lim in rep.limitations))

    def test_verify_claim_with_solc_0830_compiler_smt(self) -> None:
        claim = ClaimSpec.from_dict(
            {
                "claim_id": "REG-SOLC-SMT-001",
                "title": "Compiler-backed solc-0.8.30 BMC skew check",
                "target_repo": "navi-fresh-20261021",
                "language": "move",
                "claim_type": "coupled_writer_skew",
                "target": {
                    "symbol": "navi-fresh-20261021::logic::execute_withdraw",
                    "state_vars": ["storage.treasury_balance", "Pool.treasury_balance"],
                },
                "control": {"sibling_symbol": "navi-fresh-20261021::lending::base_liquidation_call"},
                "links": {"downstream_consumers": ["pool::withdraw_treasury"]},
                "compiler_smt": {
                    "engine": "bmc",
                    "timeout_ms": 2000,
                    "target_source": (
                        "contract DustSkew { function step(uint256 s, uint256 p, uint256 d) public pure { "
                        "require(s == p && d > 0 && d <= 1000 && s <= 1e18); "
                        "uint256 sNext = s + d; uint256 pNext = p; assert(sNext == pNext); } }"
                    ),
                    "control_source": (
                        "contract DustParity { function step(uint256 s, uint256 p, uint256 d) public pure { "
                        "require(s == p && d > 0 && d <= 1000 && s <= 1e18); "
                        "uint256 sNext = s + d; uint256 pNext = p + d; assert(sNext == pNext); } }"
                    ),
                },
            }
        )
        rep = verify_claim(claim, fixture_path=FIXTURES_DIR / "move_coupled_skew_fixture.json")
        self.assertEqual(rep.verdict, "PASS")
        self.assertEqual(rep.smt_result.backend, "solc_smtchecker_bmc")
        self.assertEqual(rep.smt_result.target_sat, "SAT")
        self.assertEqual(rep.smt_result.control_sat, "UNSAT")

    def test_verify_claim_control_disagreement_returns_inconclusive(self) -> None:
        raw = json.loads((CLAIMS_DIR / "navi_sui_dust_treasury_skew.json").read_text(encoding="utf-8"))
        raw["claim_id"] = "REG-CTRL-DISAGREE-001"
        raw["abstract_model"]["compiler_smt"] = {
            "engine": "bmc",
            "timeout_ms": 3000,
            "target_source": (
                "contract T { function f(uint256 s, uint256 p, uint256 d) public pure { "
                "require(s == p && d > 0 && d <= 1000 && s <= 1e18); "
                "uint256 sNext = s + d; uint256 pNext = p; assert(sNext == pNext); } }"
            ),
            "control_source": (
                "contract C { function f(uint256 s, uint256 p, uint256 d) public pure { "
                "require(s == p && d > 0 && d <= 1000 && s <= 1e18); "
                "uint256 sNext = s + d; uint256 pNext = p; assert(sNext == pNext); } }"
            ),
        }
        rep = verify_claim(
            ClaimSpec.from_dict(raw),
            fixture_path=FIXTURES_DIR / "move_coupled_skew_fixture.json",
        )
        self.assertEqual(rep.verdict, "INCONCLUSIVE")
        self.assertEqual(rep.smt_result.target_sat, "SAT")
        self.assertEqual(rep.smt_result.control_sat, "UNKNOWN")
        self.assertEqual(rep.pillars["negative_control"].status, "INCONCLUSIVE")
        self.assertEqual(rep.pillars["defensive_invariants"].status, "INCONCLUSIVE")

    def test_defect2_propagated_auth_guard_is_unprivileged_callable_false_falsified(self) -> None:
        # 1. Offline fixture verifying is_unprivileged_callable=False & unprivileged_reachable=False
        fixture = {
            "stats": {"files_indexed": 2, "total_lines": 40, "languages": {"solidity": 2}, "symbols": 4, "edges": 2, "seams": 0},
            "slice": {
                "definition": {
                    "fqn": "gv::GuardedVault::adminSweep",
                    "name": "adminSweep",
                    "rel_path": "GuardedVault.sol",
                    "start_line": 9,
                    "end_line": 12,
                    "language": "solidity",
                    "visibility": "external",
                    "repo": "gv",
                    "parent_name": "GuardedVault",
                    "is_entrypoint": True,
                    "is_unprivileged_callable": False,
                },
                "source_excerpt": "function adminSweep(uint256 amount) external { _checkOwner(); balance -= amount; }",
                "callers": [],
                "callees": [
                    {"fqn": "gv::GuardedVault::_checkOwner", "is_unprivileged_callable": False, "is_in_try_catch": False}
                ],
                "state_flows": [{"state_name": "balance", "op_kind": "decrement", "rel_path": "GuardedVault.sol", "line": 11}],
                "guards": [],
                "seams": [],
                "unresolved_edges": 0,
                "omitted_items": 0,
            },
            "callgraph": {
                "root_symbols": [
                    {
                        "fqn": "gv::GuardedVault::adminSweep",
                        "visibility": "external",
                        "is_entrypoint": True,
                        "is_unprivileged_callable": False,
                    }
                ],
                "entrypoints": [
                    {
                        "fqn": "gv::GuardedVault::adminSweep",
                        "visibility": "external",
                        "is_entrypoint": True,
                        "is_unprivileged_callable": False,
                        "guards": [],
                    }
                ],
                "callers": [],
                "callees": [
                    {"fqn": "gv::GuardedVault::_checkOwner", "is_unprivileged_callable": False, "is_in_try_catch": False}
                ],
                "unprivileged_reachable": False,
                "unresolved_edges": 0,
            },
            "stateflow": {
                "states": ["balance"],
                "transitions": [
                    {"function_fqn": "gv::Consumer::readBal", "repo": "gv", "state_name": "balance", "op_kind": "read", "rel_path": "GuardedVault.sol", "line": 16}
                ],
                "unguarded_writers": [],
            },
            "storage": {"layouts": []},
            "seams": {"seams": []},
            "recovery": {"recovery_paths": []},
        }
        claim = ClaimSpec.from_dict(
            {
                "claim_id": "REG-DEFECT2-OFFLINE",
                "title": "GuardedVault adminSweep propagated _checkOwner",
                "target_repo": "gv",
                "language": "solidity",
                "claim_type": "missing_guard",
                "target": {"symbol": "gv::GuardedVault::adminSweep", "contract": "GuardedVault", "state_vars": ["balance"]},
                "control": {"expected_guards": ["onlyOwner"]},
                "links": {"downstream_consumers": ["gv::Consumer::readBal"]},
            }
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            fpath = Path(tmpdir) / "gv.json"
            fpath.write_text(json.dumps(fixture), encoding="utf-8")
            rep = verify_claim(claim, fixture_path=fpath)
            self.assertEqual(rep.verdict, "FALSIFIED")
            self.assertEqual(rep.pillars["caller_consumer"].status, "FALSIFIED")
            self.assertEqual(rep.pillars["negative_control"].status, "FALSIFIED")
            self.assertFalse(rep.four_link_summary.link2_unprivileged)

        # 2. Live bin/ase integration check on GuardedVault::adminSweep
        ase_bin = Path(os.environ.get("ASE_BIN", DEFAULT_ASE_BIN))
        if ase_bin.exists():
            with tempfile.TemporaryDirectory() as td:
                repo = Path(td) / "gv"
                repo.mkdir()
                (repo / "GuardedVault.sol").write_text(
                    "// SPDX-License-Identifier: MIT\n"
                    "pragma solidity ^0.8.20;\n"
                    "contract GuardedVault {\n"
                    "    address public owner;\n"
                    "    uint256 public balance;\n"
                    "    function _checkOwner() internal view { require(msg.sender == owner, 'not owner'); }\n"
                    "    function adminSweep(uint256 amount) external { _checkOwner(); balance -= amount; }\n"
                    "}\n"
                    "contract Consumer { function readBal(GuardedVault v) external view returns (uint256) { return v.balance(); } }\n",
                    encoding="utf-8",
                )
                gdb = Path(td) / "gv.db"
                subprocess.run([str(ase_bin), "index", str(repo), "--db", str(gdb), "--json"], check=True, capture_output=True)
                live_rep = verify_claim(claim, db_path=gdb, ase_bin=ase_bin)
                self.assertEqual(live_rep.verdict, "FALSIFIED")
                self.assertEqual(live_rep.pillars["caller_consumer"].status, "FALSIFIED")
                self.assertEqual(live_rep.pillars["negative_control"].status, "FALSIFIED")

    def test_defect3_move_capability_reference_guard_falsified_and_ordinary_objects_allowed(self) -> None:
        # 1. Offline Move fixture with &AdminCap parameter (and zero M1 guards) must still FALSIFY
        cap_fixture = {
            "stats": {"files_indexed": 1, "total_lines": 20, "languages": {"move": 1}, "symbols": 3, "edges": 0, "seams": 0},
            "slice": {
                "definition": {
                    "fqn": "mv::cap_vault::set_fee",
                    "name": "set_fee",
                    "rel_path": "cap_vault.move",
                    "start_line": 4,
                    "end_line": 6,
                    "language": "move",
                    "visibility": "public",
                    "repo": "mv",
                    "parent_name": "cap_vault",
                    "signature": "set_fee(_cap : & AdminCap, pool : & mut Pool, new_fee : u64)",
                    "is_entrypoint": True,
                },
                "source_excerpt": "public entry fun set_fee(_cap: &AdminCap, pool: &mut Pool, new_fee: u64) { pool.fee = new_fee; }",
                "callers": [],
                "callees": [],
                "state_flows": [{"state_name": "fee", "op_kind": "write", "rel_path": "cap_vault.move", "line": 5}],
                "guards": [],
                "seams": [],
                "unresolved_edges": 0,
                "omitted_items": 0,
            },
            "callgraph": {
                "root_symbols": [{"fqn": "mv::cap_vault::set_fee", "visibility": "public", "is_entrypoint": True}],
                "entrypoints": [{"fqn": "mv::cap_vault::set_fee", "visibility": "public", "signature": "set_fee(_cap : & AdminCap, pool : & mut Pool, new_fee : u64)", "guards": []}],
                "callers": [],
                "callees": [],
                "unresolved_edges": 0,
            },
            "stateflow": {"states": ["fee"], "transitions": [], "unguarded_writers": []},
            "storage": {"layouts": []},
            "seams": {"seams": []},
            "recovery": {"recovery_paths": []},
        }
        cap_claim = ClaimSpec.from_dict(
            {
                "claim_id": "REG-DEFECT3-CAP",
                "title": "Move &AdminCap guard check",
                "target_repo": "mv",
                "language": "move",
                "claim_type": "missing_guard",
                "target": {"symbol": "mv::cap_vault::set_fee", "contract": "cap_vault", "state_vars": ["fee"]},
                "control": {"expected_guards": ["onlyAdmin"]},
                "links": {"downstream_consumers": ["mv::cap_vault::deposit_to_pool"]},
            }
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            fpath = Path(tmpdir) / "cap.json"
            fpath.write_text(json.dumps(cap_fixture), encoding="utf-8")
            rep = verify_claim(cap_claim, fixture_path=fpath)
            self.assertEqual(rep.verdict, "FALSIFIED")
            self.assertEqual(rep.pillars["caller_consumer"].status, "FALSIFIED")
            self.assertEqual(rep.pillars["negative_control"].status, "FALSIFIED")

            # Ordinary data objects (&mut Pool, &Storage, &Clock, &mut TxContext) must NOT be blocked
            open_fixture = json.loads(json.dumps(cap_fixture))
            open_fixture["slice"]["definition"]["fqn"] = "mv::cap_vault::deposit_to_pool"
            open_fixture["slice"]["definition"]["name"] = "deposit_to_pool"
            open_fixture["slice"]["definition"]["signature"] = "deposit_to_pool(pool : & mut Pool, storage : & Storage, clock : & Clock, ctx : & mut TxContext)"
            open_fixture["slice"]["source_excerpt"] = "public entry fun deposit_to_pool(pool: &mut Pool, storage: &Storage, clock: &Clock, ctx: &mut TxContext) { pool.bal = pool.bal + 1; }"
            open_fixture["callgraph"]["root_symbols"][0]["fqn"] = "mv::cap_vault::deposit_to_pool"
            open_fixture["callgraph"]["entrypoints"][0]["fqn"] = "mv::cap_vault::deposit_to_pool"
            open_fixture["callgraph"]["entrypoints"][0]["signature"] = open_fixture["slice"]["definition"]["signature"]
            open_path = Path(tmpdir) / "open.json"
            open_path.write_text(json.dumps(open_fixture), encoding="utf-8")
            open_claim = ClaimSpec.from_dict(
                {
                    "claim_id": "REG-DEFECT3-OPEN",
                    "title": "Move ordinary objects unblocked",
                    "target_repo": "mv",
                    "language": "move",
                    "claim_type": "missing_guard",
                    "target": {"symbol": "mv::cap_vault::deposit_to_pool", "contract": "cap_vault", "state_vars": ["bal"]},
                    "control": {"expected_guards": ["onlyAdmin"]},
                    "links": {"downstream_consumers": ["mv::cap_vault::set_fee"]},
                }
            )
            open_rep = verify_claim(open_claim, fixture_path=open_path)
            self.assertEqual(open_rep.pillars["caller_consumer"].status, "PASS")

    def test_near_trait_impl_with_internal_auth_helper_falsifies_caller_consumer(self) -> None:
        fixture = {
            "stats": {"files_indexed": 2, "total_lines": 60, "languages": {"rust": 2}, "symbols": 6, "edges": 4, "seams": 1},
            "slice": {
                "definition": {
                    "fqn": "near_repo::NearVault::ft_transfer",
                    "name": "ft_transfer",
                    "rel_path": "src/lib.rs",
                    "start_line": 20,
                    "end_line": 28,
                    "language": "rust",
                    "visibility": "private",
                    "repo": "near_repo",
                    "parent_name": "NearVault",
                    "decorators": ["#[payable]"],
                    "is_entrypoint": False,
                    "is_unprivileged_callable": False,
                },
                "source_excerpt": "fn ft_transfer(&mut self, receiver_id: AccountId, amount: U128) { self.assert_owner(); self.bal -= amount.0; }",
                "callers": [],
                "callees": [
                    {
                        "fqn": "near_repo::NearVault::assert_owner",
                        "name": "assert_owner",
                        "repo": "near_repo",
                        "is_unprivileged_callable": False,
                        "is_in_try_catch": False,
                    }
                ],
                "state_flows": [{"state_name": "bal", "op_kind": "decrement", "rel_path": "src/lib.rs", "line": 24}],
                "guards": [],
                "seams": [],
                "unresolved_edges": 0,
                "omitted_items": 0,
            },
            "callgraph": {
                "root_symbols": [
                    {
                        "fqn": "near_repo::NearVault::ft_transfer",
                        "visibility": "private",
                        "is_entrypoint": False,
                        "is_unprivileged_callable": False,
                    }
                ],
                "entrypoints": [],
                "callers": [],
                "callees": [
                    {
                        "fqn": "near_repo::NearVault::assert_owner",
                        "name": "assert_owner",
                        "repo": "near_repo",
                        "is_unprivileged_callable": False,
                        "is_in_try_catch": False,
                    }
                ],
                "unprivileged_reachable": False,
                "unresolved_edges": 0,
            },
            "stateflow": {
                "states": ["bal"],
                "transitions": [
                    {"function_fqn": "near_repo::Consumer::read_bal", "repo": "near_repo", "state_name": "bal", "op_kind": "read", "rel_path": "src/lib.rs", "line": 40}
                ],
                "unguarded_writers": [],
            },
            "storage": {"layouts": []},
            "seams": {"seams": []},
            "recovery": {"recovery_paths": []},
        }
        claim = ClaimSpec.from_dict(
            {
                "claim_id": "REG-NEAR-INTERNAL-AUTH",
                "title": "NEAR trait impl calling internal assert_owner falsifies caller_consumer",
                "target_repo": "near_repo",
                "language": "rust",
                "claim_type": "coupled_writer_skew",
                "target": {"symbol": "near_repo::NearVault::ft_transfer", "contract": "NearVault", "state_vars": ["bal"]},
                "links": {"downstream_consumers": ["near_repo::Consumer::read_bal"]},
            }
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            fpath = Path(tmpdir) / "near_auth.json"
            fpath.write_text(json.dumps(fixture), encoding="utf-8")
            rep = verify_claim(claim, fixture_path=fpath)
            self.assertEqual(rep.verdict, "FALSIFIED")
            self.assertEqual(rep.pillars["caller_consumer"].status, "FALSIFIED")


if __name__ == "__main__":
    unittest.main()
