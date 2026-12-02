#!/usr/bin/env python3
"""Tier 1: Isolated Happy-Path E2E Tests (>=5 tests per feature across 9 features = 45 tests)."""

from __future__ import annotations

import os
import shutil
import unittest
from pathlib import Path

from conftest_e2e import E2ETestCase
from e2e_lib import (
    assert_index_summary_schema,
    assert_stats_schema,
    assert_verdict_schema,
    assert_zero_weaponized_payloads,
    contains_any_token,
    contains_token,
    get_stat_int,
    has_language,
)


class Tier1IndexTests(E2ETestCase):
    """F-CLI-1: ase index (5 happy-path tests)."""

    def test_f_cli_1_index_go_bridge_cold(self) -> None:
        tmp = self.make_isolated_dir("t1_idx_go_")
        db = tmp / "go_bridge.sqlite"
        res = self.ase.index([self.fixture_path("go_bridge")], db_path=db)
        data = assert_index_summary_schema(res.data)
        self.assertTrue(db.exists(), "SQLite DB file must be created")
        self.assertGreaterEqual(data["files_indexed"], 2)
        self.assertGreater(data["total_lines"], 100)
        self.assertGreater(data["symbols"], 5)
        self.assertTrue(has_language(data, "go"))
        self.assertTrue(has_language(data, "solidity"))

    def test_f_cli_1_index_vyper_vault_cold(self) -> None:
        tmp = self.make_isolated_dir("t1_idx_vy_")
        db = tmp / "vyper_vault.sqlite"
        res = self.ase.index([self.fixture_path("vyper_vault")], db_path=db)
        data = assert_index_summary_schema(res.data)
        self.assertGreaterEqual(data["files_indexed"], 2)
        self.assertGreater(data["symbols"], 4)
        self.assertTrue(has_language(data, "vyper"))
        self.assertTrue(has_language(data, "typescript"))

    def test_f_cli_1_index_cross_vm_pairs_cold(self) -> None:
        tmp = self.make_isolated_dir("t1_idx_xvm_")
        db = tmp / "xvm.sqlite"
        res = self.ase.index([self.fixture_path("cross_vm_pairs")], db_path=db)
        data = assert_index_summary_schema(res.data)
        self.assertGreaterEqual(data["files_indexed"], 14)
        self.assertGreater(data["seams"], 0)
        for lang in ("solidity", "typescript", "rust", "move", "cairo", "func", "go", "vyper"):
            self.assertTrue(has_language(data, lang), f"Expected language {lang} in {data['languages']}")

    def test_f_cli_1_index_with_workers_and_incremental_noop(self) -> None:
        tmp = self.make_isolated_dir("t1_idx_inc_")
        src = tmp / "repo"
        shutil.copytree(self.fixture_path("go_bridge"), src)
        db = tmp / "inc.sqlite"

        cold = assert_index_summary_schema(
            self.ase.index([src], db_path=db, workers=4).data
        )
        self.assertGreaterEqual(cold["files_indexed"], 2)

        warm = assert_index_summary_schema(
            self.ase.index([src], db_path=db, workers=4, incremental=True).data
        )
        self.assertEqual(warm["files_indexed"], 0)
        self.assertGreaterEqual(warm["files_skipped_unchanged"], cold["files_indexed"])

    def test_f_cli_1_index_with_roots_file_manifest(self) -> None:
        tmp = self.make_isolated_dir("t1_idx_rf_")
        manifest = tmp / "roots.txt"
        manifest.write_text(
            f"{self.fixture_path('go_bridge')}\n{self.fixture_path('vyper_vault')}\n",
            encoding="utf-8",
        )
        db = tmp / "manifest.sqlite"
        data = assert_index_summary_schema(
            self.ase.index(roots=[], db_path=db, roots_file=manifest).data
        )
        self.assertGreaterEqual(data["files_indexed"], 4)
        for lang in ("go", "solidity", "vyper", "typescript"):
            self.assertTrue(has_language(data, lang), f"Missing language {lang}")


class Tier1CallgraphTests(E2ETestCase):
    """F-CLI-2: ase query callgraph (5 happy-path tests)."""

    def test_f_cli_2_callgraph_callees_go_deposit(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_callgraph(db, "DepositAndRelay", direction="callees", depth=2)
        for expected_callee in ("requireNotPaused", "validateRecipient", "submitToSolidityBridge"):
            self.assertTrue(contains_token(res.data, expected_callee), f"Missing callee {expected_callee}")

    def test_f_cli_2_callgraph_callers_go_submit_bridge(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_callgraph(db, "submitToSolidityBridge", direction="callers", depth=2)
        self.assertTrue(contains_token(res.data, "DepositAndRelay"))

    def test_f_cli_2_callgraph_both_vyper_deposit(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_callgraph(db, "deposit", direction="both", depth=2)
        self.assertTrue(contains_token(res.data, "_preview_shares"))

    def test_f_cli_2_callgraph_depth_multihop_vyper(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_callgraph(db, "withdraw", direction="callees", depth=3)
        self.assertTrue(contains_token(res.data, "_burn_shares"))

    def test_f_cli_2_callgraph_solidity_release_with_proof(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_callgraph(db, "GoBridgeVault.releaseWithProof", direction="both", depth=2)
        if not contains_token(res.data, "releaseWithProof"):
            res = self.ase.query_callgraph(db, "releaseWithProof", direction="both", depth=2)
        self.assertTrue(contains_token(res.data, "releaseWithProof"))


class Tier1SliceTests(E2ETestCase):
    """F-CLI-3: ase query slice (5 happy-path tests)."""

    def test_f_cli_3_slice_go_process_withdraw(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_slice(db, "ProcessWithdraw", depth=2, budget_lines=150)
        self.assertTrue(contains_token(res.data, "ProcessWithdraw"))
        self.assertTrue(contains_any_token(res.data, ["requireNotPaused", "VerifyProof", "dispatchRelease"]))

    def test_f_cli_3_slice_vyper_deposit_guards_and_state(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_slice(db, "deposit", depth=2, budget_lines=150)
        self.assertTrue(contains_token(res.data, "deposit"))
        self.assertTrue(contains_any_token(res.data, ["paused", "total_assets", "_preview_shares"]))

    def test_f_cli_3_slice_vyper_emergency_withdraw_recovery(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_slice(db, "emergency_withdraw", depth=2, budget_lines=120)
        self.assertTrue(contains_token(res.data, "emergency_withdraw"))
        self.assertTrue(contains_any_token(res.data, ["owner", "total_assets"]))

    def test_f_cli_3_slice_solidity_bridge_deposit(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_slice(db, "bridgeDeposit", depth=2, budget_lines=120)
        self.assertTrue(contains_token(res.data, "bridgeDeposit"))
        self.assertTrue(contains_any_token(res.data, ["onlyAdmin", "whenNotPaused", "totalLocked"]))

    def test_f_cli_3_slice_budget_lines_and_depth(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_slice(db, "DepositAndRelay", depth=3, budget_lines=80)
        self.assertIsInstance(res.data, dict)
        self.assertTrue(contains_token(res.data, "DepositAndRelay"))


class Tier1StateflowTests(E2ETestCase):
    """F-CLI-4: ase query stateflow (5 happy-path tests)."""

    def test_f_cli_4_stateflow_go_total_locked(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_stateflow(db, state="TotalLocked")
        self.assertTrue(contains_token(res.data, "TotalLocked"))
        self.assertTrue(contains_any_token(res.data, ["DepositAndRelay", "ProcessWithdraw", "EmergencyWithdraw"]))

    def test_f_cli_4_stateflow_go_paused_lifecycle(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_stateflow(db, state="Paused")
        self.assertTrue(contains_token(res.data, "Paused"))
        self.assertTrue(contains_any_token(res.data, ["PauseBridge", "UnpauseBridge", "requireNotPaused"]))

    def test_f_cli_4_stateflow_vyper_total_assets(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_stateflow(db, state="total_assets")
        self.assertTrue(contains_token(res.data, "total_assets"))
        self.assertTrue(contains_any_token(res.data, ["deposit", "withdraw", "emergency_withdraw"]))

    def test_f_cli_4_stateflow_vyper_balances_writers(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_stateflow(db, state="balances")
        self.assertTrue(contains_token(res.data, "balances"))
        self.assertTrue(contains_any_token(res.data, ["deposit", "_burn_shares"]))

    def test_f_cli_4_stateflow_by_repo_filter(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "go_and_vyper",
            [self.fixture_path("go_bridge"), self.fixture_path("vyper_vault")],
        )
        res = self.ase.query_stateflow(db, repo="vyper_vault")
        self.assertIsInstance(res.data, dict)
        self.assertTrue(contains_any_token(res.data, ["total_assets", "paused", "balances"]))


class Tier1StorageTests(E2ETestCase):
    """F-CLI-5: ase query storage (5 happy-path tests)."""

    def test_f_cli_5_storage_solidity_bridge_vault_slots(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_storage(db, contract="GoBridgeVault")
        for var in self.gt["fixtures"]["go_bridge"]["state_vars"]["solidity"]:
            self.assertTrue(contains_token(res.data, var), f"Missing Solidity storage var {var}")

    def test_f_cli_5_storage_vyper_vault_hashmap_and_fields(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_storage(db, contract="vault")
        if not contains_token(res.data, "total_assets"):
            res = self.ase.query_storage(db)
        for var in self.gt["fixtures"]["vyper_vault"]["state_vars"]:
            self.assertTrue(contains_token(res.data, var), f"Missing Vyper storage var {var}")

    def test_f_cli_5_storage_go_vault_state_struct(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_storage(db, contract="VaultState")
        for field in ("TotalLocked", "PendingNonce", "Paused", "Admin", "Balances"):
            self.assertTrue(contains_token(res.data, field), f"Missing Go VaultState field {field}")

    def test_f_cli_5_storage_cairo_storage_struct(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "cairo_pair", [self.fixture_path("cross_vm_pairs/pair5_cairo_bridge")]
        )
        res = self.ase.query_storage(db, contract="StarknetBridge")
        if not contains_token(res.data, "total_bridged"):
            res = self.ase.query_storage(db)
        for var in ("l1_bridge", "governor", "total_bridged", "paused"):
            self.assertTrue(contains_token(res.data, var), f"Missing Cairo storage field {var}")

    def test_f_cli_5_storage_all_contracts_summary(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_storage(db)
        self.assertIsInstance(res.data, dict)
        self.assertTrue(contains_token(res.data, "GoBridgeVault"))
        self.assertTrue(contains_token(res.data, "VaultState"))


class Tier1SeamsTests(E2ETestCase):
    """F-CLI-6: ase query seams (5 happy-path tests)."""

    def test_f_cli_6_seams_go_to_solidity(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_seams(db)
        self.assertTrue(contains_any_token(res.data, ["bridgeDeposit", "submitToSolidityBridge", "MessageRelayed"]))

    def test_f_cli_6_seams_vyper_to_ts(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_seams(db)
        self.assertTrue(contains_any_token(res.data, ["deposit", "emergency_withdraw", "VyperVaultClient"]))

    def test_f_cli_6_seams_solidity_to_ts(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "pair1", [self.fixture_path("cross_vm_pairs/pair1_solidity_ts")]
        )
        res = self.ase.query_seams(db)
        self.assertTrue(contains_any_token(res.data, ["createEscrow", "settleEscrow", "EscrowCreated"]))

    def test_f_cli_6_seams_near_to_aurora(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "pair2", [self.fixture_path("cross_vm_pairs/pair2_near_aurora")]
        )
        res = self.ase.query_seams(db)
        self.assertTrue(contains_any_token(res.data, ["receive_from_near", "receiveFromNear", "ft_on_transfer"]))

    def test_f_cli_6_seams_nonempty_fields_structure(self) -> None:
        db, _ = self.cfg.get_indexed_db("cross_vm_pairs", [self.fixture_path("cross_vm_pairs")])
        res = self.ase.query_seams(db)
        self.assertIsInstance(res.data, dict)
        seams = res.data.get("seams") or res.data.get("links") or res.data.get("items")
        self.assertIsInstance(seams, list)
        self.assertGreaterEqual(len(seams), 4)


class Tier1RecoveryTests(E2ETestCase):
    """F-CLI-7: ase query recovery (5 happy-path tests)."""

    def test_f_cli_7_recovery_go_emergency_withdraw(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_recovery(db, symbol="EmergencyWithdraw")
        self.assertTrue(contains_token(res.data, "EmergencyWithdraw"))

    def test_f_cli_7_recovery_vyper_emergency_withdraw(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_recovery(db, symbol="emergency_withdraw")
        self.assertTrue(contains_token(res.data, "emergency_withdraw"))

    def test_f_cli_7_recovery_solidity_emergency_withdraw(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_recovery(db, symbol="emergencyWithdraw")
        self.assertTrue(contains_token(res.data, "emergencyWithdraw"))

    def test_f_cli_7_recovery_global_enumeration(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_recovery(db)
        self.assertTrue(contains_token(res.data, "EmergencyWithdraw"))
        self.assertTrue(contains_token(res.data, "PauseBridge"))

    def test_f_cli_7_recovery_symbol_scoped_pause_vs_drain(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_recovery(db, symbol="set_paused")
        self.assertTrue(contains_any_token(res.data, ["set_paused", "paused"]))


class Tier1StatsTests(E2ETestCase):
    """F-CLI-8: ase stats (5 happy-path tests)."""

    def test_f_cli_8_stats_go_bridge_counts(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.stats(db)
        data = assert_stats_schema(res.data)
        self.assertGreaterEqual(get_stat_int(data, "files", "files_indexed", "total_files", "files_count"), 2)
        self.assertGreater(get_stat_int(data, "symbols", "total_symbols", "symbols_count"), 5)

    def test_f_cli_8_stats_vyper_vault_counts(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.stats(db)
        data = assert_stats_schema(res.data)
        self.assertTrue(has_language(data, "vyper"))
        self.assertTrue(has_language(data, "typescript"))

    def test_f_cli_8_stats_polyglot_language_breakdown(self) -> None:
        db, _ = self.cfg.get_indexed_db("cross_vm_pairs", [self.fixture_path("cross_vm_pairs")])
        res = self.ase.stats(db)
        data = assert_stats_schema(res.data)
        for lang in ("solidity", "typescript", "rust", "move", "cairo", "func", "go", "vyper"):
            self.assertTrue(has_language(data, lang), f"Stats missing language {lang}")

    def test_f_cli_8_stats_matches_index_summary(self) -> None:
        tmp = self.make_isolated_dir("t1_stats_match_")
        db = tmp / "match.sqlite"
        idx = assert_index_summary_schema(
            self.ase.index([self.fixture_path("go_bridge")], db_path=db).data
        )
        st = assert_stats_schema(self.ase.stats(db).data)
        self.assertEqual(
            get_stat_int(st, "files", "files_indexed", "total_files", "files_count"),
            idx["files_indexed"],
        )
        self.assertEqual(get_stat_int(st, "symbols", "total_symbols", "symbols_count"), idx["symbols"])

    def test_f_cli_8_stats_db_metrics_and_completeness(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.stats(db)
        data = assert_stats_schema(res.data)
        self.assertGreater(get_stat_int(data, "total_lines", "lines", "loc", "total_loc"), 100)


@unittest.skipUnless(
    os.environ.get("ASE_RUN_DEFENSIVE", "1") == "1",
    "M2 defensive tier not requested in --tiers",
)
class Tier1DefensiveTests(E2ETestCase):
    """F-DEF-1: defensive/verify_claim.py & check_invariants.py (5 happy-path tests)."""

    def test_f_def_1_verify_claim_positive_control_pass(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        claim = self.gt["fixtures"]["go_bridge"]["claims"]["positive"]
        spec_path = self.write_claim_spec(claim, "go_pos.json")
        res = self.defensive.verify_claim(db, spec_path)
        verdict = assert_verdict_schema(res.data)
        self.assertEqual(verdict, "PASS")

    def test_f_def_1_verify_claim_negative_control_falsified(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        claim = self.gt["fixtures"]["go_bridge"]["claims"]["negative"]
        spec_path = self.write_claim_spec(claim, "go_neg.json")
        res = self.defensive.verify_claim(db, spec_path)
        verdict = assert_verdict_schema(res.data)
        self.assertEqual(verdict, "FALSIFIED")

    def test_f_def_1_check_invariants_go_vyper_fixture(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "go_and_vyper",
            [self.fixture_path("go_bridge"), self.fixture_path("vyper_vault")],
        )
        res = self.defensive.check_invariants(db)
        self.assertIsInstance(res.data, dict)
        self.assertTrue(
            any(k in res.data for k in ("checks", "invariants", "findings", "summary", "status"))
        )

    def test_f_def_1_zero_weaponized_payloads_verify_claim(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        claim = self.gt["fixtures"]["vyper_vault"]["claims"]["positive"]
        spec_path = self.write_claim_spec(claim, "vy_pos.json")
        res = self.defensive.verify_claim(db, spec_path)
        assert_verdict_schema(res.data)
        assert_zero_weaponized_payloads(res.stdout)
        assert_zero_weaponized_payloads(res.data)

    def test_f_def_1_zero_weaponized_payloads_check_invariants(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.defensive.check_invariants(db)
        assert_zero_weaponized_payloads(res.stdout)
        assert_zero_weaponized_payloads(res.data)


if __name__ == "__main__":
    import unittest

    unittest.main()
