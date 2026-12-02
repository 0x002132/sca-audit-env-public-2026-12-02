#!/usr/bin/env python3
"""Follow-up Regression Tests: Verifies the 4 empirical stress-test fixes in bin/ase."""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path

from conftest_e2e import E2ETestCase
from e2e_lib import (
    assert_index_summary_schema,
    assert_stats_schema,
    contains_token,
    get_stat_int,
)

AURORA_BASE = Path("/root/.gemini/antigravity/scratch/aurora-audit")
SCA_TARGETS_BASE = Path("/root/SMART_CONTRACT_AUDIT") / "targets"

MAX_SLICE_BYTES = 40960  # 40 KB strict payload cap
BARE_NAME_SEAM_KINDS = {
    "evm_abi_ts",
    "evm_event_ts",
    "shell_cast_abi",
    "sql_orm_backend",
    "anchor_idl_ts",
    "ton_getter_ts",
}


class Followup1IndexedCallgraphAndStatsTests(E2ETestCase):
    """Fix 1: Indexed SQLite BFS callgraph + materialized L0 stats snapshot."""

    def _get_large_multi_repo_db(self) -> Path:
        roots = [
            AURORA_BASE / "omni-bridge",
            SCA_TARGETS_BASE / "relay-settlement",
            SCA_TARGETS_BASE / "ember",
            SCA_TARGETS_BASE / "v4lend",
        ]
        db, _ = self.cfg.get_indexed_db("followup_large_multi", roots, workers=8)
        return db

    def test_followup1_callgraph_indexed_bfs_fast_on_large_db(self) -> None:
        db = self._get_large_multi_repo_db()
        res = self.ase.query_callgraph(db, "withdraw", direction="both", depth=3, timeout=30)
        self.assertIsInstance(res.data, dict)
        roots = res.data.get("root_symbols") or []
        self.assertGreater(len(roots), 0, "Expected 'withdraw' symbols in large multi-repo DB")
        # Prior full-table RAM scan took 614-2,530 ms; indexed BFS should be well under 500 ms.
        self.assertLess(
            res.elapsed_ms,
            500.0,
            f"Indexed callgraph BFS exceeded 500 ms threshold: {res.elapsed_ms} ms",
        )
        self.cfg.followup_metrics["fix1_callgraph"] = {
            "symbol": "withdraw",
            "elapsed_ms": res.elapsed_ms,
            "peak_rss_kb": res.peak_rss_kb,
            "root_symbols": len(roots),
            "callers": len(res.data.get("callers") or []),
            "callees": len(res.data.get("callees") or []),
        }

    def test_followup1_l0_stats_materialized_snapshot_fast(self) -> None:
        db = self._get_large_multi_repo_db()
        with sqlite3.connect(str(db)) as conn:
            row = conn.execute(
                "SELECT value FROM meta WHERE key = 'stats_snapshot_json'"
            ).fetchone()
        self.assertIsNotNone(row, "Expected materialized L0 stats_snapshot_json in meta table")

        latencies: list[float] = []
        last_stats = None
        for _ in range(5):
            st_res = self.ase.stats(db, timeout=15)
            last_stats = assert_stats_schema(st_res.data)
            latencies.append(st_res.elapsed_ms)

        min_ms = min(latencies)
        median_ms = sorted(latencies)[len(latencies) // 2]
        # Subprocess CLI spawn + SQLite meta lookup should complete rapidly (< 100 ms).
        self.assertLess(
            median_ms,
            100.0,
            f"Materialized L0 ase stats median exceeded 100 ms: {latencies}",
        )
        self.cfg.followup_metrics["fix1_stats_l0"] = {
            "snapshot_present": True,
            "latencies_ms": latencies,
            "min_ms": min_ms,
            "median_ms": median_ms,
            "files_count": get_stat_int(last_stats or {}, "files_count"),
            "symbols_count": get_stat_int(last_stats or {}, "symbols_count"),
        }


class Followup2SliceBudgetAndStateflowsTests(E2ETestCase):
    """Fix 2: <= 40 KB slice payload cap, accurate omitted_items, SQL-filtered state_flows."""

    def test_followup2_slice_budget_fixture_high_fanout(self) -> None:
        db, _ = self.cfg.get_indexed_db(
            "followup_fanout",
            [
                self.fixture_path("edge_cases/wide_fanout.sol"),
                self.fixture_path("edge_cases/large_file.ts"),
            ],
        )
        res = self.ase.query_slice(db, "fanoutHub", depth=3, budget_lines=150)
        payload_bytes = len(res.stdout.encode("utf-8"))
        self.assertLessEqual(
            payload_bytes,
            MAX_SLICE_BYTES,
            f"Slice payload {payload_bytes} bytes exceeded 40 KB cap",
        )
        def_fqn = (res.data.get("definition") or {}).get("fqn", "")
        self.assertTrue(def_fqn, "Expected definition.fqn in slice output")
        for sf in res.data.get("state_flows") or []:
            self.assertEqual(
                sf.get("function_fqn"),
                def_fqn,
                f"state_flows leaked unrelated symbol {sf.get('function_fqn')} != {def_fqn}",
            )
        self.cfg.followup_metrics["fix2_slice_fixture"] = {
            "symbol": "fanoutHub",
            "payload_bytes": payload_bytes,
            "omitted_items": res.data.get("omitted_items", 0),
            "state_flows_count": len(res.data.get("state_flows") or []),
            "elapsed_ms": res.elapsed_ms,
        }

    def test_followup2_slice_budget_real_target_withdraw(self) -> None:
        roots = [
            AURORA_BASE / "omni-bridge",
            SCA_TARGETS_BASE / "relay-settlement",
            SCA_TARGETS_BASE / "ember",
            SCA_TARGETS_BASE / "v4lend",
        ]
        db, _ = self.cfg.get_indexed_db("followup_large_multi", roots, workers=8)
        res = self.ase.query_slice(db, "withdraw", depth=2, budget_lines=150, timeout=30)
        payload_bytes = len(res.stdout.encode("utf-8"))
        self.assertLessEqual(
            payload_bytes,
            MAX_SLICE_BYTES,
            f"Real-target slice payload {payload_bytes} bytes exceeded 40 KB cap",
        )
        def_obj = res.data.get("definition") or {}
        def_fqn = def_obj.get("fqn", "")
        self.assertTrue(def_fqn, "Expected definition.fqn for withdraw")
        for sf in res.data.get("state_flows") or []:
            self.assertEqual(
                sf.get("function_fqn"),
                def_fqn,
                f"SQL-filtered state_flows leaked unrelated function {sf.get('function_fqn')}",
            )
        self.assertGreaterEqual(res.data.get("omitted_items", 0), 0)
        self.assertLess(res.elapsed_ms, 500.0, f"Slice query too slow: {res.elapsed_ms} ms")
        self.cfg.followup_metrics["fix2_slice_real_withdraw"] = {
            "symbol": "withdraw",
            "definition_fqn": def_fqn,
            "payload_bytes": payload_bytes,
            "omitted_items": res.data.get("omitted_items", 0),
            "state_flows_count": len(res.data.get("state_flows") or []),
            "callers_count": len(res.data.get("callers") or []),
            "callees_count": len(res.data.get("callees") or []),
            "elapsed_ms": res.elapsed_ms,
        }


class Followup3SeamsScopingTests(E2ETestCase):
    """Fix 3: Repo/manifest-scoped seams without cross-repo Cartesian bare-name explosion."""

    def test_followup3_seams_no_cross_repo_bare_name_explosion(self) -> None:
        roots = [
            AURORA_BASE / "omni-bridge",
            SCA_TARGETS_BASE / "relay-settlement",
            SCA_TARGETS_BASE / "ember",
            SCA_TARGETS_BASE / "v4lend",
        ]
        db, _ = self.cfg.get_indexed_db("followup_large_multi", roots, workers=8)
        res = self.ase.query_seams(db, timeout=30)
        payload_bytes = len(res.stdout.encode("utf-8"))
        seams = res.data.get("seams") or []
        self.assertGreater(len(seams), 0, "Expected real seams in combined DB")
        # Prior unscoped Cartesian explosion emitted 62,727 evm_abi_ts pairs (59.17 MB).
        self.assertLess(
            payload_bytes,
            5 * 1024 * 1024,
            f"Seams payload unexpectedly huge ({payload_bytes} bytes) - Cartesian explosion?",
        )

        cross_repo_bare = []
        for s in seams:
            if s.get("seam_kind") in BARE_NAME_SEAM_KINDS and s.get("producer_repo") != s.get("consumer_repo"):
                # Cross-repo bare-name pairs are only allowed if consumer explicitly mentions producer contract.
                prod_parts = (s.get("producer_name") or "").split("::")
                prod_contract = prod_parts[-2].lower() if len(prod_parts) >= 3 else ""
                consumer_blob = json.dumps(s).lower()
                if not prod_contract or len(prod_contract) < 3 or prod_contract not in consumer_blob:
                    cross_repo_bare.append(s)

        self.assertEqual(
            cross_repo_bare,
            [],
            f"Found {len(cross_repo_bare)} unscoped cross-repo bare-name seams: {cross_repo_bare[:3]}",
        )
        self.cfg.followup_metrics["fix3_seams_scoping"] = {
            "total_seams": len(seams),
            "by_kind": res.data.get("by_kind") or {},
            "payload_bytes": payload_bytes,
            "unscoped_cross_repo_bare_count": len(cross_repo_bare),
            "elapsed_ms": res.elapsed_ms,
        }


class Followup4IncrementalIdempotencyAndYarnTests(E2ETestCase):
    """Fix 4: 0-change --incremental fast exit, storage_slots idempotency, .yarn skip."""

    def test_followup4_zero_change_fast_exit_and_storage_idempotency(self) -> None:
        # 4a. Real target read-only 0-change incremental fast exit + storage_slots idempotency
        tmp = self.make_isolated_dir("fu4_v4lend_")
        db_real = tmp / "v4lend.sqlite"
        cold = assert_index_summary_schema(
            self.ase.index([SCA_TARGETS_BASE / "v4lend"], db_path=db_real, workers=4).data
        )
        with sqlite3.connect(str(db_real)) as conn:
            slots_before = conn.execute("SELECT COUNT(*) FROM storage_slots").fetchone()[0]
        self.assertGreater(slots_before, 0, "Expected storage slots in v4lend")

        warm = assert_index_summary_schema(
            self.ase.index(
                [SCA_TARGETS_BASE / "v4lend"], db_path=db_real, workers=4, incremental=True
            ).data
        )
        self.assertEqual(warm["files_indexed"], 0)
        self.assertGreater(warm["files_skipped_unchanged"], 0)
        self.assertLess(warm["elapsed_ms"], 1000, f"0-change incremental slow: {warm['elapsed_ms']} ms")
        with sqlite3.connect(str(db_real)) as conn:
            slots_after_noop = conn.execute("SELECT COUNT(*) FROM storage_slots").fetchone()[0]
        self.assertEqual(slots_after_noop, slots_before, "0-change incremental altered storage_slots")

        # 4b. Trigger actual global re-analysis via 1 modified file on inherited Solidity contracts
        # to prove AnalyzeGlobalStorage does not triple storage_slots on --incremental.
        repo = tmp / "inherit_repo"
        repo.mkdir()
        (repo / "Contracts.sol").write_text(
            "// SPDX-License-Identifier: MIT\n"
            "pragma solidity ^0.8.20;\n"
            "contract Base { uint256 public baseSlot; }\n"
            "contract Mid is Base { uint256 public midSlot; }\n"
            "contract Leaf is Mid { uint256 public leafSlot; }\n",
            encoding="utf-8",
        )
        (repo / "Helper.sol").write_text(
            "// SPDX-License-Identifier: MIT\n"
            "pragma solidity ^0.8.20;\n"
            "contract Helper { function ping() external pure returns (uint256) { return 1; } }\n",
            encoding="utf-8",
        )
        db_inh = tmp / "inherit.sqlite"
        self.ase.index([repo], db_path=db_inh)
        with sqlite3.connect(str(db_inh)) as conn:
            inh_before = conn.execute("SELECT COUNT(*) FROM storage_slots").fetchone()[0]
        self.assertGreaterEqual(inh_before, 6)  # Base(1) + Mid(2) + Leaf(3) = 6

        # Modify Helper.sol so incremental index runs full AnalyzeGlobalStorage
        (repo / "Helper.sol").write_text(
            "// SPDX-License-Identifier: MIT\n"
            "pragma solidity ^0.8.20;\n"
            "contract Helper { function ping() external pure returns (uint256) { return 2; } }\n",
            encoding="utf-8",
        )
        inc = assert_index_summary_schema(self.ase.index([repo], db_path=db_inh, incremental=True).data)
        self.assertEqual(inc["files_indexed"], 1)
        with sqlite3.connect(str(db_inh)) as conn:
            inh_after = conn.execute("SELECT COUNT(*) FROM storage_slots").fetchone()[0]
        self.assertEqual(
            inh_after,
            inh_before,
            f"storage_slots not idempotent across --incremental re-analysis: before={inh_before}, after={inh_after}",
        )
        self.cfg.followup_metrics["fix4_incremental"] = {
            "v4lend_cold_ms": cold["elapsed_ms"],
            "v4lend_0change_ms": warm["elapsed_ms"],
            "v4lend_files_skipped": warm["files_skipped_unchanged"],
            "v4lend_slots_before": slots_before,
            "v4lend_slots_after": slots_after_noop,
            "inheritance_slots_before": inh_before,
            "inheritance_slots_after_modify_relink": inh_after,
        }

    def test_followup4_yarn_directory_skipped_fixture_and_relay_settlement(self) -> None:
        # 4c. Fixture with .yarn/releases/*.cjs minified bundle
        tmp = self.make_isolated_dir("fu4_yarn_")
        repo = tmp / "yarn_repo"
        (repo / ".yarn" / "releases").mkdir(parents=True)
        (repo / ".yarn" / "releases" / "yarn-4.0.0.cjs").write_text(
            "function bigBundle(){return 1;}\n" * 500, encoding="utf-8"
        )
        (repo / "Vault.sol").write_text(
            "pragma solidity ^0.8.20;\ncontract Vault { uint256 public total; }\n",
            encoding="utf-8",
        )
        db = tmp / "yarn_fix.sqlite"
        idx = assert_index_summary_schema(self.ase.index([repo], db_path=db).data)
        self.assertEqual(idx["files_indexed"], 1, f"Expected .yarn to be skipped, got {idx}")
        with sqlite3.connect(str(db)) as conn:
            yarn_rows = conn.execute(
                "SELECT COUNT(*) FROM files WHERE rel_path LIKE '%.yarn%'"
            ).fetchone()[0]
        self.assertEqual(yarn_rows, 0)

        # 4d. Real target relay-settlement must also skip .yarn/
        db_rs = tmp / "relay_settlement.sqlite"
        rs_idx = assert_index_summary_schema(
            self.ase.index([SCA_TARGETS_BASE / "relay-settlement"], db_path=db_rs, workers=4).data
        )
        with sqlite3.connect(str(db_rs)) as conn:
            rs_yarn_rows = conn.execute(
                "SELECT COUNT(*) FROM files WHERE rel_path LIKE '%.yarn%'"
            ).fetchone()[0]
        self.assertEqual(rs_yarn_rows, 0, "relay-settlement DB must contain zero .yarn files")
        self.assertTrue(contains_token(rs_idx["languages"], "solidity"))
        self.cfg.followup_metrics["fix4_yarn_skip"] = {
            "fixture_files_indexed": idx["files_indexed"],
            "fixture_yarn_rows": yarn_rows,
            "relay_settlement_files_indexed": rs_idx["files_indexed"],
            "relay_settlement_yarn_rows": rs_yarn_rows,
        }


if __name__ == "__main__":
    import unittest

    unittest.main()
