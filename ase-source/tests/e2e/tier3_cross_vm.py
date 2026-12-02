#!/usr/bin/env python3
"""Tier 3: Pairwise Cross-VM Seam Linking & Multi-Query Composition E2E Tests (12 tests)."""

from __future__ import annotations

from conftest_e2e import E2ETestCase
from e2e_lib import (
    assert_index_summary_schema,
    assert_stats_schema,
    contains_any_token,
    contains_token,
    has_language,
)


class Tier3CrossVmPairsTests(E2ETestCase):
    """All 8 Cross-VM pair verification tests."""

    def _verify_pair(self, pair_key: str) -> None:
        meta = self.gt["fixtures"]["cross_vm_pairs"][pair_key]
        db, idx_res = self.cfg.get_indexed_db(pair_key, [self.fixture_path(meta["path"])])
        idx_data = assert_index_summary_schema(idx_res.data)
        for lang in meta["languages"]:
            if lang == "json":
                continue
            self.assertTrue(
                has_language(idx_data, lang),
                f"{pair_key}: expected language {lang} in {idx_data['languages']}",
            )
        seams = self.ase.query_seams(db).data
        self.assertTrue(
            contains_any_token(seams, meta["seam_tokens"]),
            f"{pair_key}: expected at least one seam token from {meta['seam_tokens']} in seams={seams}",
        )

    def test_cross_vm_pair1_solidity_ts(self) -> None:
        self._verify_pair("pair1_solidity_ts")

    def test_cross_vm_pair2_near_aurora_solidity(self) -> None:
        self._verify_pair("pair2_near_aurora")

    def test_cross_vm_pair3_solana_ts_evm(self) -> None:
        self._verify_pair("pair3_solana_ts_evm")

    def test_cross_vm_pair4_move_ts(self) -> None:
        self._verify_pair("pair4_move_ts")

    def test_cross_vm_pair5_cairo_bridge(self) -> None:
        self._verify_pair("pair5_cairo_bridge")

    def test_cross_vm_pair6_func_ts(self) -> None:
        self._verify_pair("pair6_func_ts")

    def test_cross_vm_pair7_go_solidity(self) -> None:
        self._verify_pair("pair7_go_solidity")

    def test_cross_vm_pair8_vyper_ts(self) -> None:
        self._verify_pair("pair8_vyper_ts")


class Tier3QueryCompositionTests(E2ETestCase):
    """Pairwise composition of seams + callgraph + slice + stateflow + storage + recovery."""

    def test_compose_seams_to_callgraph_to_slice(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        seams = self.ase.query_seams(db).data
        self.assertTrue(contains_any_token(seams, ["submitToSolidityBridge", "bridgeDeposit"]))

        cg_go = self.ase.query_callgraph(db, "submitToSolidityBridge", direction="callers", depth=2).data
        self.assertTrue(contains_token(cg_go, "DepositAndRelay"))

        sl_go = self.ase.query_slice(db, "DepositAndRelay", depth=2, budget_lines=120).data
        self.assertTrue(contains_token(sl_go, "TotalLocked"))

        sl_sol = self.ase.query_slice(db, "bridgeDeposit", depth=2, budget_lines=120).data
        self.assertTrue(contains_token(sl_sol, "totalLocked"))

    def test_compose_stateflow_to_recovery_independence(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        sf = self.ase.query_stateflow(db, state="total_assets").data
        self.assertTrue(contains_token(sf, "deposit"))
        self.assertTrue(contains_token(sf, "emergency_withdraw"))

        rec = self.ase.query_recovery(db, symbol="emergency_withdraw").data
        self.assertTrue(contains_token(rec, "emergency_withdraw"))
        self.assertTrue(contains_any_token(rec, ["owner", "paused", "total_assets"]))

    def test_compose_storage_to_stateflow_parity(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        st = self.ase.query_storage(db).data
        sf = self.ase.query_stateflow(db).data
        for var in ("total_assets", "total_shares", "paused", "balances"):
            self.assertTrue(contains_token(st, var), f"Storage missing {var}")
            self.assertTrue(contains_token(sf, var), f"Stateflow missing {var}")

    def test_compose_all_8_pairs_combined_index_no_cross_contamination(self) -> None:
        db, _ = self.cfg.get_indexed_db("cross_vm_pairs", [self.fixture_path("cross_vm_pairs")])
        stats = assert_stats_schema(self.ase.stats(db).data)
        for lang in ("solidity", "typescript", "rust", "move", "cairo", "func", "go", "vyper"):
            self.assertTrue(has_language(stats, lang), f"Combined index missing language {lang}")
        seams = self.ase.query_seams(db).data
        for pair_key, meta in self.gt["fixtures"]["cross_vm_pairs"].items():
            self.assertTrue(
                contains_any_token(seams, meta["seam_tokens"]),
                f"Combined index missing seams for {pair_key}",
            )


if __name__ == "__main__":
    import unittest

    unittest.main()
