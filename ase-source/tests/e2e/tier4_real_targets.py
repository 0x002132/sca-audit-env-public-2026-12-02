#!/usr/bin/env python3
"""Tier 4: Real-World Workload E2E Tests across all 22 target directories."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any

from conftest_e2e import E2ETestCase, get_config
from e2e_lib import (
    assert_index_summary_schema,
    assert_stats_schema,
    get_stat_int,
    has_language,
)

AURORA_BASE = Path("/root/.gemini/antigravity/scratch/aurora-audit")
SCA_AUDIT_ROOT = Path("/root/SMART_CONTRACT_AUDIT")
SCA_TARGETS_BASE = SCA_AUDIT_ROOT / "targets"

# Authoritative fallback specification derived from survey_targets.md (all 22 directories).
FALLBACK_22_TARGETS: list[dict[str, Any]] = [
    {"name": "aurora-controller-factory", "path": str(AURORA_BASE / "aurora-controller-factory"), "expected_langs": ["rust"], "expect_edges": True, "expect_recovery": True},
    {"name": "aurora-engine-develop", "path": str(AURORA_BASE / "aurora-engine-develop"), "expected_langs": ["rust", "solidity"], "expect_edges": True, "expect_seams": True, "expect_storage": True},
    {"name": "aurora-engine-master", "path": str(AURORA_BASE / "aurora-engine-master"), "expected_langs": ["rust", "solidity"], "expect_edges": True, "expect_seams": True, "expect_storage": True},
    {"name": "aurora-eth-connector", "path": str(AURORA_BASE / "aurora-eth-connector"), "expected_langs": ["rust"], "expect_edges": True},
    {"name": "aurora-forwarder-contracts", "path": str(AURORA_BASE / "aurora-forwarder-contracts"), "expected_langs": ["rust"], "expect_edges": True, "leading_space_test": True},
    {"name": "btc-light-client-contract", "path": str(AURORA_BASE / "btc-light-client-contract"), "expected_langs": ["rust", "python"], "expect_edges": True},
    {"name": "near-plugins", "path": str(AURORA_BASE / "near-plugins"), "expected_langs": ["rust"], "expect_edges": True},
    {"name": "omni-bridge", "path": str(AURORA_BASE / "omni-bridge"), "expected_langs": ["rust", "solidity", "typescript", "move", "cairo", "python"], "expect_edges": True, "expect_seams": True, "expect_storage": True, "expect_recovery": True},
    {"name": "sputnikvm", "path": str(AURORA_BASE / "sputnikvm"), "expected_langs": ["rust"], "expect_edges": True},
    {"name": "1inch", "path": str(SCA_TARGETS_BASE / "1inch"), "expected_langs": ["solidity", "rust", "typescript"], "expect_edges": True, "expect_seams": True, "expect_storage": True},
    {"name": "ember", "path": str(SCA_TARGETS_BASE / "ember"), "expected_langs": ["typescript", "solidity"], "expect_edges": True, "expect_seams": True, "expect_storage": True, "expect_recovery": True},
    {"name": "navi-fresh-20261021", "path": str(SCA_TARGETS_BASE / "navi-fresh-20261021"), "expected_langs": ["move", "typescript"], "expect_edges": True, "expect_seams": True, "expect_storage": True},
    {"name": "relay-depository", "path": str(SCA_TARGETS_BASE / "relay-depository"), "expected_langs": ["typescript", "rust", "solidity", "func", "move"], "expect_edges": True, "expect_seams": True, "expect_storage": True, "expect_recovery": True},
    {"name": "relay-docs", "path": str(SCA_TARGETS_BASE / "relay-docs"), "expected_langs": ["javascript"], "expect_edges": False},
    {"name": "relay-kit", "path": str(SCA_TARGETS_BASE / "relay-kit"), "expected_langs": ["typescript"], "expect_edges": True},
    {"name": "relay-periphery", "path": str(SCA_TARGETS_BASE / "relay-periphery"), "expected_langs": ["solidity"], "expect_edges": True, "expect_storage": True},
    {"name": "relay-protocol-oracle", "path": str(SCA_TARGETS_BASE / "relay-protocol-oracle"), "expected_langs": ["typescript"], "expect_edges": True},
    {"name": "relay-protocol-sdk", "path": str(SCA_TARGETS_BASE / "relay-protocol-sdk"), "expected_langs": ["typescript"], "expect_edges": True},
    {"name": "relay-settlement", "path": str(SCA_TARGETS_BASE / "relay-settlement"), "expected_langs": ["solidity", "typescript", "rust", "sql"], "expect_edges": True, "expect_seams": True, "expect_storage": True, "expect_recovery": True},
    {"name": "solidity-utils", "path": str(SCA_TARGETS_BASE / "solidity-utils"), "expected_langs": ["typescript", "solidity"], "expect_edges": True, "expect_seams": True},
    {"name": "swap-vm", "path": str(SCA_TARGETS_BASE / "swap-vm"), "expected_langs": ["solidity"], "expect_edges": True, "expect_storage": True},
    {"name": "v4lend", "path": str(SCA_TARGETS_BASE / "v4lend"), "expected_langs": ["solidity"], "expect_edges": True, "expect_storage": True, "expect_recovery": True},
]


def load_targets_manifest() -> list[dict[str, Any]]:
    cfg = get_config()
    manifest_path = cfg.manifests_dir / "targets_meta.json"
    by_name = {t["name"]: dict(t) for t in FALLBACK_22_TARGETS}
    if manifest_path.exists():
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
            entries = (
                raw
                if isinstance(raw, list)
                else raw.get("targets") or raw.get("repos") or raw.get("repositories") or []
            )
            if isinstance(entries, dict):
                entries = [{"name": k, **v} if isinstance(v, dict) else {"name": k, "path": v} for k, v in entries.items()]
            for item in entries:
                if not isinstance(item, dict):
                    continue
                name = item.get("name") or item.get("repo") or (Path(item["path"]).name if "path" in item else None)
                if name and name in by_name:
                    if item.get("path"):
                        by_name[name]["path"] = item["path"]
        except Exception:
            pass
    return [by_name[t["name"]] for t in FALLBACK_22_TARGETS]


def _nonempty_items(payload: Any, keys: tuple[str, ...]) -> int:
    if isinstance(payload, list):
        return len(payload)
    if isinstance(payload, dict):
        for k in keys:
            v = payload.get(k)
            if isinstance(v, list):
                return len(v)
            if isinstance(v, dict):
                return len(v)
            if isinstance(v, int):
                return v
    return 0


class Tier4RealTargetsTests(E2ETestCase):
    """Per-repo and combined workload verification across all 22 real target directories."""

    def _run_single_target(self, target_spec: dict[str, Any]) -> None:
        name = target_spec["name"]
        target_path = Path(target_spec["path"])
        self.assertTrue(target_path.is_dir(), f"Target directory missing: {target_path}")

        tmp = self.make_isolated_dir(f"t4_{name}_")
        db = tmp / f"{name}.sqlite"

        idx_res = self.ase.index([target_path], db_path=db, workers=4, timeout=300)
        idx = assert_index_summary_schema(idx_res.data)
        stats = assert_stats_schema(self.ase.stats(db).data)

        metric = {
            "repo": name,
            "path": str(target_path),
            "files": idx["files_indexed"],
            "total_lines": idx["total_lines"],
            "languages": idx["languages"],
            "symbols": idx["symbols"],
            "edges": idx["edges"],
            "seams": idx["seams"],
            "cold_ms": idx["elapsed_ms"],
            "runner_wall_ms": idx_res.elapsed_ms,
            "peak_rss_kb": max(idx["peak_rss_kb"], idx_res.peak_rss_kb),
            "status": "PASS",
        }
        self.cfg.tier4_metrics.append(metric)

        try:
            self.assertGreater(idx["files_indexed"], 0, f"{name}: zero files indexed")
            for lang in target_spec.get("expected_langs", []):
                self.assertTrue(
                    has_language(stats, lang),
                    f"{name}: expected language {lang} missing in stats={stats.get('languages')}",
                )

            if target_spec.get("expect_edges", True):
                self.assertGreater(idx["symbols"], 0, f"{name}: expected non-empty symbols")
                self.assertGreater(idx["edges"], 0, f"{name}: expected non-empty edges")

            if target_spec.get("expect_seams"):
                seams_data = self.ase.query_seams(db).data
                self.assertGreater(
                    max(idx["seams"], _nonempty_items(seams_data, ("seams", "links", "items"))),
                    0,
                    f"{name}: expected non-empty cross-VM/cross-file seams",
                )

            if target_spec.get("expect_storage"):
                storage_data = self.ase.query_storage(db).data
                self.assertGreater(
                    _nonempty_items(storage_data, ("contracts", "layouts", "storage", "items", "structs")),
                    0,
                    f"{name}: expected non-empty storage layouts",
                )

            if target_spec.get("expect_recovery"):
                rec_data = self.ase.query_recovery(db).data
                self.assertGreater(
                    _nonempty_items(rec_data, ("recovery_paths", "paths", "items", "functions", "symbols")),
                    0,
                    f"{name}: expected non-empty recovery paths",
                )

            if target_spec.get("leading_space_test"):
                # Verify aurora-forwarder-contracts indexed cleanly including `fees/ .catalog-info.yaml`
                self.assertGreaterEqual(get_stat_int(stats, "files", "files_indexed", "total_files", "files_count"), 20)
        except AssertionError as exc:
            metric["status"] = "FAIL"
            metric["failure"] = str(exc)
            raise

    def test_t4_01_aurora_controller_factory(self) -> None:
        self._run_single_target(load_targets_manifest()[0])

    def test_t4_02_aurora_engine_develop(self) -> None:
        self._run_single_target(load_targets_manifest()[1])

    def test_t4_03_aurora_engine_master(self) -> None:
        self._run_single_target(load_targets_manifest()[2])

    def test_t4_04_aurora_eth_connector(self) -> None:
        self._run_single_target(load_targets_manifest()[3])

    def test_t4_05_aurora_forwarder_contracts(self) -> None:
        self._run_single_target(load_targets_manifest()[4])

    def test_t4_06_btc_light_client_contract(self) -> None:
        self._run_single_target(load_targets_manifest()[5])

    def test_t4_07_near_plugins(self) -> None:
        self._run_single_target(load_targets_manifest()[6])

    def test_t4_08_omni_bridge(self) -> None:
        self._run_single_target(load_targets_manifest()[7])

    def test_t4_09_sputnikvm(self) -> None:
        self._run_single_target(load_targets_manifest()[8])

    def test_t4_10_1inch(self) -> None:
        self._run_single_target(load_targets_manifest()[9])

    def test_t4_11_ember(self) -> None:
        self._run_single_target(load_targets_manifest()[10])

    def test_t4_12_navi_fresh_20261021(self) -> None:
        self._run_single_target(load_targets_manifest()[11])

    def test_t4_13_relay_depository(self) -> None:
        self._run_single_target(load_targets_manifest()[12])

    def test_t4_14_relay_docs(self) -> None:
        self._run_single_target(load_targets_manifest()[13])

    def test_t4_15_relay_kit(self) -> None:
        self._run_single_target(load_targets_manifest()[14])

    def test_t4_16_relay_periphery(self) -> None:
        self._run_single_target(load_targets_manifest()[15])

    def test_t4_17_relay_protocol_oracle(self) -> None:
        self._run_single_target(load_targets_manifest()[16])

    def test_t4_18_relay_protocol_sdk(self) -> None:
        self._run_single_target(load_targets_manifest()[17])

    def test_t4_19_relay_settlement(self) -> None:
        self._run_single_target(load_targets_manifest()[18])

    def test_t4_20_solidity_utils(self) -> None:
        self._run_single_target(load_targets_manifest()[19])

    def test_t4_21_swap_vm(self) -> None:
        self._run_single_target(load_targets_manifest()[20])

    def test_t4_22_v4lend(self) -> None:
        self._run_single_target(load_targets_manifest()[21])

    def test_t4_23_combined_all_22_targets_multi_repo_db(self) -> None:
        targets = load_targets_manifest()
        tmp = self.make_isolated_dir("t4_combined_")
        roots_file = tmp / "all_22_roots.txt"
        roots_file.write_text("\n".join(t["path"] for t in targets) + "\n", encoding="utf-8")
        db = tmp / "combined_22.sqlite"

        idx_res = self.ase.index(roots=[], db_path=db, workers=8, roots_file=roots_file, timeout=600)
        idx = assert_index_summary_schema(idx_res.data)
        stats = assert_stats_schema(self.ase.stats(db).data)

        self.assertGreaterEqual(idx["files_indexed"], 2500)
        self.assertGreaterEqual(idx["total_lines"], 500000)
        for lang in ("solidity", "typescript", "rust", "move", "javascript", "cairo", "python", "func", "sql"):
            self.assertTrue(has_language(stats, lang), f"Combined 22-repo DB missing language {lang}")
        self.assertGreater(idx["seams"], 0)

        self.cfg.tier4_metrics.append(
            {
                "repo": "__combined_22_targets__",
                "path": str(roots_file),
                "files": idx["files_indexed"],
                "total_lines": idx["total_lines"],
                "languages": idx["languages"],
                "symbols": idx["symbols"],
                "edges": idx["edges"],
                "seams": idx["seams"],
                "cold_ms": idx["elapsed_ms"],
                "runner_wall_ms": idx_res.elapsed_ms,
                "peak_rss_kb": max(idx["peak_rss_kb"], idx_res.peak_rss_kb),
                "status": "PASS",
            }
        )


if __name__ == "__main__":
    unittest.main()
