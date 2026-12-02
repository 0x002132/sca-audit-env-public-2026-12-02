#!/usr/bin/env python3
"""Tier 2: Boundary Value Analysis & Adversarial E2E Tests (5 per feature = 45 tests)."""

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
    count_lines_in_text_blocks,
    get_stat_int,
)


class Tier2IndexBoundaries(E2ETestCase):
    """F-CLI-1 boundary tests (5 tests)."""

    def test_bva_index_empty_directory(self) -> None:
        tmp = self.make_isolated_dir("t2_empty_")
        empty = tmp / "empty_target"
        empty.mkdir()
        db = tmp / "empty.sqlite"
        res = self.ase.index([empty], db_path=db)
        data = assert_index_summary_schema(res.data)
        self.assertEqual(data["files_indexed"], 0)
        self.assertEqual(data["symbols"], 0)

    def test_bva_index_malformed_syntax_does_not_crash(self) -> None:
        tmp = self.make_isolated_dir("t2_malformed_")
        src = tmp / "mixed"
        src.mkdir()
        shutil.copy2(self.fixture_path("edge_cases/malformed_syntax.sol"), src / "malformed_syntax.sol")
        shutil.copy2(self.fixture_path("edge_cases/wide_fanout.sol"), src / "wide_fanout.sol")
        db = tmp / "malformed.sqlite"
        res = self.ase.index([src], db_path=db)
        data = assert_index_summary_schema(res.data)
        self.assertGreaterEqual(data["files_indexed"], 2)
        self.assertGreater(data["symbols"], 10)

    def test_bva_index_leading_space_filenames(self) -> None:
        tmp = self.make_isolated_dir("t2_leadspace_")
        db = tmp / "leadspace.sqlite"
        res = self.ase.index([self.fixture_path("edge_cases/leading_space")], db_path=db)
        data = assert_index_summary_schema(res.data)
        self.assertGreaterEqual(data["files_indexed"], 1)
        cg = self.ase.query_callgraph(db, "recordLeadingEdge", direction="both", depth=2)
        self.assertTrue(contains_token(cg.data, "recordLeadingEdge"))

    def test_bva_index_large_single_file_over_5000_lines(self) -> None:
        tmp = self.make_isolated_dir("t2_large_")
        src = tmp / "large_only"
        src.mkdir()
        shutil.copy2(self.fixture_path("edge_cases/large_file.ts"), src / "large_file.ts")
        db = tmp / "large.sqlite"
        res = self.ase.index([src], db_path=db)
        data = assert_index_summary_schema(res.data)
        self.assertEqual(data["files_indexed"], 1)
        self.assertGreater(data["total_lines"], 5000)
        self.assertGreater(data["symbols"], 100)

    def test_bva_index_incremental_add_modify_delete(self) -> None:
        tmp = self.make_isolated_dir("t2_inc_amd_")
        repo = tmp / "repo"
        shutil.copytree(self.fixture_path("edge_cases/incremental_base"), repo)
        db = tmp / "inc.sqlite"

        cold = assert_index_summary_schema(self.ase.index([repo], db_path=db).data)
        self.assertEqual(cold["files_indexed"], 2)

        # Add AddedModule.sol, modify Counter.sol, delete helper.ts
        shutil.copy2(
            self.fixture_path("edge_cases/incremental_updates/AddedModule.sol"),
            repo / "AddedModule.sol",
        )
        counter_p = repo / "Counter.sol"
        counter_p.write_text(
            counter_p.read_text(encoding="utf-8")
            + "\n// modified\n",
            encoding="utf-8",
        )
        (repo / "helper.ts").unlink()

        inc = assert_index_summary_schema(
            self.ase.index([repo], db_path=db, incremental=True).data
        )
        self.assertGreaterEqual(inc["files_indexed"], 2)
        cg = self.ase.query_callgraph(db, "addValue", direction="both", depth=1)
        self.assertTrue(contains_token(cg.data, "addValue"))


class Tier2CallgraphBoundaries(E2ETestCase):
    """F-CLI-2 boundary tests (5 tests)."""

    def test_bva_callgraph_deep_chain_over_20_hops(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "deep_chain", [self.fixture_path("edge_cases/deep_chain.sol")]
        )
        res = self.ase.query_callgraph(db, "entryHop00", direction="callees", depth=25)
        self.assertTrue(contains_token(res.data, "hop20"), "Must traverse >= 20 hops without truncation")
        self.assertTrue(contains_token(res.data, "terminalSink"), "Must reach 24-hop terminalSink")

    def test_bva_callgraph_wide_fanout_over_8_callees(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "wide_fanout", [self.fixture_path("edge_cases/wide_fanout.sol")]
        )
        res = self.ase.query_callgraph(db, "fanoutHub", direction="callees", depth=2)
        expected_callees = self.gt["fixtures"]["edge_cases"]["wide_fanout"]["callees"]
        missing = [c for c in expected_callees if not contains_token(res.data, c)]
        self.assertEqual(missing, [], f"Wide fan-out truncated (no [:8] allowed); missing={missing}")

    def test_bva_callgraph_depth_one_boundary(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "deep_chain", [self.fixture_path("edge_cases/deep_chain.sol")]
        )
        res = self.ase.query_callgraph(db, "entryHop00", direction="callees", depth=1)
        self.assertTrue(contains_token(res.data, "hop01"))
        self.assertFalse(contains_token(res.data, "terminalSink"), "depth=1 must not traverse 24 hops")

    def test_bva_callgraph_missing_symbol_graceful(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_callgraph(db, "NonExistentSymbol_XYZ_999", direction="both", depth=2, expect_ok=False)
        if res.returncode == 0:
            self.assertIsInstance(res.data, dict)
        else:
            self.assertTrue(bool(res.stderr or res.stdout))

    def test_bva_callgraph_empty_db_query(self) -> None:
        tmp = self.make_isolated_dir("t2_cg_empty_")
        empty = tmp / "empty"
        empty.mkdir()
        db = tmp / "empty.sqlite"
        self.ase.index([empty], db_path=db)
        res = self.ase.query_callgraph(db, "anything", direction="both", depth=2, expect_ok=False)
        if res.returncode == 0:
            self.assertIsInstance(res.data, dict)


class Tier2SliceBoundaries(E2ETestCase):
    """F-CLI-3 boundary tests (5 tests)."""

    def test_bva_slice_tight_budget_lines_10(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "large_file", [self.fixture_path("edge_cases/large_file.ts")]
        )
        res = self.ase.query_slice(db, "processLargeBatch", depth=3, budget_lines=10)
        self.assertIsInstance(res.data, dict)
        line_cnt = count_lines_in_text_blocks(res.data)
        if line_cnt > 0:
            self.assertLessEqual(line_cnt, 40, "Tight budget_lines=10 should constrain emitted slice lines")

    def test_bva_slice_large_file_handler_budget_lines(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "large_file", [self.fixture_path("edge_cases/large_file.ts")]
        )
        res = self.ase.query_slice(db, "processLargeBatch", depth=2, budget_lines=80)
        self.assertTrue(contains_token(res.data, "processLargeBatch"))
        self.assertTrue(contains_any_token(res.data, ["largeHandler000", "largeHandler599", "operator"]))

    def test_bva_slice_deep_hop_chain_depth_25(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "deep_chain", [self.fixture_path("edge_cases/deep_chain.sol")]
        )
        res = self.ase.query_slice(db, "entryHop00", depth=25, budget_lines=200)
        self.assertTrue(contains_token(res.data, "entryHop00"))
        self.assertTrue(contains_any_token(res.data, ["hop10", "hop20", "terminalSink"]))

    def test_bva_slice_missing_symbol_graceful(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_slice(db, "MissingSliceTarget_404", depth=2, budget_lines=50, expect_ok=False)
        if res.returncode == 0:
            self.assertIsInstance(res.data, dict)

    def test_bva_slice_min_budget_lines_1(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_slice(db, "DepositAndRelay", depth=2, budget_lines=1)
        self.assertIsInstance(res.data, dict)


class Tier2StateflowBoundaries(E2ETestCase):
    """F-CLI-4 boundary tests (5 tests)."""

    def test_bva_stateflow_missing_state_var(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_stateflow(db, state="NoSuchStateVar_999", expect_ok=False)
        if res.returncode == 0:
            self.assertIsInstance(res.data, dict)

    def test_bva_stateflow_nonexistent_repo_filter(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_stateflow(db, repo="nonexistent_repo_name", expect_ok=False)
        if res.returncode == 0:
            self.assertIsInstance(res.data, dict)

    def test_bva_stateflow_malformed_file_neighbor_isolation(self) -> None:
        tmp = self.make_isolated_dir("t2_sf_mal_")
        src = tmp / "mix"
        src.mkdir()
        shutil.copy2(self.fixture_path("edge_cases/malformed_syntax.sol"), src / "malformed_syntax.sol")
        shutil.copy2(self.fixture_path("vyper_vault/vault.vy"), src / "vault.vy")
        db = tmp / "sf_mal.sqlite"
        self.ase.index([src], db_path=db)
        res = self.ase.query_stateflow(db, state="total_assets")
        self.assertTrue(contains_token(res.data, "total_assets"))

    def test_bva_stateflow_wide_fanout_accumulator(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "wide_fanout", [self.fixture_path("edge_cases/wide_fanout.sol")]
        )
        res = self.ase.query_stateflow(db, state="accumulator")
        self.assertTrue(contains_token(res.data, "accumulator"))
        self.assertTrue(contains_token(res.data, "fanoutHub"))

    def test_bva_stateflow_empty_db(self) -> None:
        tmp = self.make_isolated_dir("t2_sf_empty_")
        empty = tmp / "empty"
        empty.mkdir()
        db = tmp / "empty.sqlite"
        self.ase.index([empty], db_path=db)
        res = self.ase.query_stateflow(db)
        self.assertIsInstance(res.data, dict)


class Tier2StorageBoundaries(E2ETestCase):
    """F-CLI-5 boundary tests (5 tests)."""

    def test_bva_storage_missing_contract_name(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_storage(db, contract="NoSuchContract_404", expect_ok=False)
        if res.returncode == 0:
            self.assertIsInstance(res.data, dict)

    def test_bva_storage_empty_db(self) -> None:
        tmp = self.make_isolated_dir("t2_st_empty_")
        empty = tmp / "empty"
        empty.mkdir()
        db = tmp / "empty.sqlite"
        self.ase.index([empty], db_path=db)
        res = self.ase.query_storage(db)
        self.assertIsInstance(res.data, dict)

    def test_bva_storage_vyper_nested_hashmap_layout(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_storage(db)
        self.assertTrue(contains_token(res.data, "allowances"))
        self.assertTrue(contains_token(res.data, "HashMap"))

    def test_bva_storage_go_map_and_struct_fields(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_storage(db, contract="VaultState")
        self.assertTrue(contains_token(res.data, "Balances"))
        self.assertTrue(contains_token(res.data, "PendingNonce"))

    def test_bva_storage_leading_space_solidity_file(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "leading_space", [self.fixture_path("edge_cases/leading_space")]
        )
        res = self.ase.query_storage(db, contract="LeadingSpaceEdge")
        if not contains_token(res.data, "edgeCount"):
            res = self.ase.query_storage(db)
        self.assertTrue(contains_token(res.data, "edgeCount"))
        self.assertTrue(contains_token(res.data, "guardian"))


class Tier2SeamsBoundaries(E2ETestCase):
    """F-CLI-6 boundary tests (5 tests)."""

    def test_bva_seams_single_language_isolated_no_false_crash(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "deep_chain", [self.fixture_path("edge_cases/deep_chain.sol")]
        )
        res = self.ase.query_seams(db)
        self.assertIsInstance(res.data, dict)

    def test_bva_seams_empty_db(self) -> None:
        tmp = self.make_isolated_dir("t2_seams_empty_")
        empty = tmp / "empty"
        empty.mkdir()
        db = tmp / "empty.sqlite"
        self.ase.index([empty], db_path=db)
        res = self.ase.query_seams(db)
        self.assertIsInstance(res.data, dict)

    def test_bva_seams_malformed_neighbor_preserves_valid_seams(self) -> None:
        tmp = self.make_isolated_dir("t2_seams_mal_")
        src = tmp / "mix"
        shutil.copytree(self.fixture_path("go_bridge"), src)
        shutil.copy2(self.fixture_path("edge_cases/malformed_syntax.sol"), src / "malformed_syntax.sol")
        db = tmp / "mix.sqlite"
        self.ase.index([src], db_path=db)
        res = self.ase.query_seams(db)
        self.assertTrue(contains_any_token(res.data, ["bridgeDeposit", "submitToSolidityBridge"]))

    def test_bva_seams_large_corpus_seams_completeness(self) -> None:
        db, _ = self.cfg.get_indexed_db("cross_vm_pairs", [self.fixture_path("cross_vm_pairs")])
        res = self.ase.query_seams(db)
        for token in ("createEscrow", "receiveFromNear", "deposit_spl", "deposit_coin", "initiate_l1_withdraw"):
            self.assertTrue(contains_token(res.data, token), f"Missing cross-VM seam token {token}")

    def test_bva_seams_incremental_seam_update(self) -> None:
        tmp = self.make_isolated_dir("t2_seams_inc_")
        src = tmp / "repo"
        shutil.copytree(self.fixture_path("cross_vm_pairs/pair7_go_solidity"), src)
        db = tmp / "seams_inc.sqlite"
        self.ase.index([src], db_path=db)
        # Add vyper_vault files incrementally and verify new seams appear
        shutil.copy2(self.fixture_path("vyper_vault/vault.vy"), src / "vault.vy")
        shutil.copy2(self.fixture_path("vyper_vault/vault_client.ts"), src / "vault_client.ts")
        self.ase.index([src], db_path=db, incremental=True)
        res = self.ase.query_seams(db)
        self.assertTrue(contains_any_token(res.data, ["submitBatch", "SubmitBatchToSolidity"]))
        self.assertTrue(contains_any_token(res.data, ["deposit", "emergency_withdraw"]))


class Tier2RecoveryBoundaries(E2ETestCase):
    """F-CLI-7 boundary tests (5 tests)."""

    def test_bva_recovery_missing_symbol(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        res = self.ase.query_recovery(db, symbol="NonExistentRecovery_404", expect_ok=False)
        if res.returncode == 0:
            self.assertIsInstance(res.data, dict)

    def test_bva_recovery_empty_db(self) -> None:
        tmp = self.make_isolated_dir("t2_rec_empty_")
        empty = tmp / "empty"
        empty.mkdir()
        db = tmp / "empty.sqlite"
        self.ase.index([empty], db_path=db)
        res = self.ase.query_recovery(db)
        self.assertIsInstance(res.data, dict)

    def test_bva_recovery_contract_with_zero_recovery_paths(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "wide_fanout", [self.fixture_path("edge_cases/wide_fanout.sol")]
        )
        res = self.ase.query_recovery(db)
        self.assertIsInstance(res.data, dict)
        self.assertFalse(contains_token(res.data, "emergency_withdraw"))

    def test_bva_recovery_large_file_recovery_function(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "large_file", [self.fixture_path("edge_cases/large_file.ts")]
        )
        res = self.ase.query_recovery(db)
        self.assertTrue(contains_token(res.data, "recoverLargeState"))

    def test_bva_recovery_independence_flag_for_emergency_withdraw(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        res = self.ase.query_recovery(db, symbol="emergency_withdraw")
        self.assertTrue(contains_token(res.data, "emergency_withdraw"))
        self.assertTrue(contains_any_token(res.data, ["owner", "independent", "paused", "total_assets"]))


class Tier2StatsBoundaries(E2ETestCase):
    """F-CLI-8 boundary tests (5 tests)."""

    def test_bva_stats_empty_db(self) -> None:
        tmp = self.make_isolated_dir("t2_st_empty2_")
        empty = tmp / "empty"
        empty.mkdir()
        db = tmp / "empty.sqlite"
        self.ase.index([empty], db_path=db)
        st = assert_stats_schema(self.ase.stats(db).data)
        self.assertEqual(get_stat_int(st, "files", "files_indexed", "total_files", "files_count"), 0)

    def test_bva_stats_missing_db_path_nonzero_exit(self) -> None:
        tmp = self.make_isolated_dir("t2_st_missing_")
        missing_db = tmp / "does_not_exist.sqlite"
        res = self.ase.stats(missing_db, expect_ok=False)
        self.assertNotEqual(res.returncode, 0, "Querying missing DB should return non-zero exit code")

    def test_bva_stats_single_large_file_line_count_over_5000(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "large_file", [self.fixture_path("edge_cases/large_file.ts")]
        )
        st = assert_stats_schema(self.ase.stats(db).data)
        self.assertGreater(get_stat_int(st, "total_lines", "lines", "loc", "total_loc"), 5000)

    def test_bva_stats_incremental_deleted_file_removed_from_counts(self) -> None:
        tmp = self.make_isolated_dir("t2_st_del_")
        repo = tmp / "repo"
        shutil.copytree(self.fixture_path("edge_cases/incremental_base"), repo)
        db = tmp / "del.sqlite"
        self.ase.index([repo], db_path=db)
        st_before = assert_stats_schema(self.ase.stats(db).data)
        (repo / "helper.ts").unlink()
        self.ase.index([repo], db_path=db, incremental=True)
        st_after = assert_stats_schema(self.ase.stats(db).data)
        self.assertLess(
            get_stat_int(st_after, "files", "files_indexed", "total_files", "files_count"),
            get_stat_int(st_before, "files", "files_indexed", "total_files", "files_count"),
        )

    def test_bva_stats_leading_space_file_counted(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "leading_space", [self.fixture_path("edge_cases/leading_space")]
        )
        st = assert_stats_schema(self.ase.stats(db).data)
        self.assertGreaterEqual(get_stat_int(st, "files", "files_indexed", "total_files", "files_count"), 1)


@unittest.skipUnless(
    os.environ.get("ASE_RUN_DEFENSIVE", "1") == "1",
    "M2 defensive tier not requested in --tiers",
)
class Tier2DefensiveBoundaries(E2ETestCase):
    """F-DEF-1 boundary tests (5 tests)."""

    def test_bva_defensive_missing_claim_spec_error(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        tmp = self.make_isolated_dir("t2_def_missing_")
        res = self.defensive.verify_claim(db, tmp / "missing_claim.json", expect_ok=False)
        self.assertNotEqual(res.returncode, 0)

    def test_bva_defensive_missing_symbol_inconclusive_or_falsified(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        spec = self.write_claim_spec(
            {
                "schema_version": "1.0",
                "claim_id": "CLM-MISSING-SYM",
                "title": "Non-existent symbol claim",
                "target_repo": "go_bridge",
                "language": "go",
                "claim_type": "missing_guard",
                "target": {"symbol": "CompletelyMissingSymbol_999"},
                "control": {"expected_guards": ["requireAdmin"]},
            }
        )
        res = self.defensive.verify_claim(db, spec, expect_ok=False)
        if res.returncode == 0 and res.data is not None:
            verdict = assert_verdict_schema(res.data)
            self.assertIn(verdict, ("INCONCLUSIVE", "FALSIFIED"))
        assert_zero_weaponized_payloads(res.stdout)

    def test_bva_defensive_empty_db_handling(self) -> None:
        tmp = self.make_isolated_dir("t2_def_empty_")
        empty = tmp / "empty"
        empty.mkdir()
        db = tmp / "empty.sqlite"
        self.ase.index([empty], db_path=db)
        res = self.defensive.check_invariants(db, expect_ok=False)
        if res.returncode == 0 and res.data is not None:
            self.assertIsInstance(res.data, dict)
        assert_zero_weaponized_payloads(res.stdout)

    def test_bva_defensive_malformed_claim_json_error(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        tmp = self.make_isolated_dir("t2_def_badjson_")
        bad_spec = tmp / "bad.json"
        bad_spec.write_text("{broken json", encoding="utf-8")
        res = self.defensive.verify_claim(db, bad_spec, expect_ok=False)
        self.assertNotEqual(res.returncode, 0)

    def test_bva_defensive_adversarial_special_chars_in_claim_description(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        base_claim = dict(self.gt["fixtures"]["vyper_vault"]["claims"]["positive"])
        base_claim["claim_id"] = "CLM-ADV-ESCAPING"
        base_claim["title"] = "Escaping test: quotes \"'`; $() <tag> \\n\t & unicode Ω"
        spec = self.write_claim_spec(base_claim)
        res = self.defensive.verify_claim(db, spec)
        verdict = assert_verdict_schema(res.data)
        self.assertEqual(verdict, "PASS")
        assert_zero_weaponized_payloads(res.stdout)


if __name__ == "__main__":
    import unittest

    unittest.main()
