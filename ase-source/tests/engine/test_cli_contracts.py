#!/usr/bin/env python3
"""Integration tests for all 8 `ase` CLI subcommands, JSON contracts, --roots-file, --incremental, and ase_client.py."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT_DIR = Path("/root/.gemini/antigravity/scratch/all-seeing-eyes")
BIN_ASE = ROOT_DIR / "bin" / "ase"
FIXTURES = ROOT_DIR / "tests" / "engine" / "fixtures"

sys.path.insert(0, str(ROOT_DIR / "engine" / "py"))
from ase_client import ASEClient  # noqa: E402


def run_ase(*args: str) -> dict:
    cmd = [str(BIN_ASE), *args, "--json"]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"cmd {cmd} failed ({proc.returncode}): {proc.stderr}"
    return json.loads(proc.stdout)


def main() -> None:
    assert BIN_ASE.exists(), f"missing binary {BIN_ASE}"
    with tempfile.TemporaryDirectory(prefix="ase_cli_test_") as td:
        tmp = Path(td)
        work_repo = tmp / "poly_repo"
        shutil.copytree(FIXTURES, work_repo)
        db_path = tmp / "test.db"

        # 1. Test `ase index --roots-file ... --json`
        roots_file = tmp / "roots.txt"
        roots_file.write_text(f"# test manifest\n{work_repo}\n", encoding="utf-8")
        idx_res = run_ase("index", "--roots-file", str(roots_file), "--db", str(db_path), "--workers", "4")
        for key in (
            "db_path",
            "files_indexed",
            "files_skipped_unchanged",
            "total_lines",
            "languages",
            "symbols",
            "edges",
            "state_flows",
            "guards",
            "storage_slots",
            "recovery_paths",
            "seams",
            "elapsed_ms",
            "peak_rss_kb",
        ):
            assert key in idx_res, f"missing key {key} in index output"
        assert idx_res["files_indexed"] >= 13, f"expected >=13 fixture files, got {idx_res['files_indexed']}"
        assert idx_res["peak_rss_kb"] > 0, f"expected peak_rss_kb > 0, got {idx_res['peak_rss_kb']}"
        assert idx_res["seams"] >= 12, f"expected >=12 seams, got {idx_res['seams']}"

        # 2. Test `--incremental`: unchanged -> skipped == total
        inc1 = run_ase("index", str(work_repo), "--db", str(db_path), "--incremental")
        assert inc1["files_indexed"] == 0, f"expected 0 reindexed files, got {inc1}"
        assert inc1["files_skipped_unchanged"] == idx_res["files_indexed"]

        # Modify 1 file, add 1 file, delete 1 file -> incremental updates accurately
        py_file = work_repo / "worker.py"
        py_file.write_text(py_file.read_text(encoding="utf-8") + "\ndef added_helper():\n    return 42\n", encoding="utf-8")
        (work_repo / "extra.sol").write_text("pragma solidity ^0.8.24;\ncontract ExtraNew { uint256 public val; }\n", encoding="utf-8")
        (work_repo / "deploy.sh").unlink()

        inc2 = run_ase("index", str(work_repo), "--db", str(db_path), "--incremental")
        assert inc2["files_indexed"] == 2, f"expected 2 files indexed (1 modified + 1 added), got {inc2}"
        assert inc2["files_deleted"] == 1, f"expected 1 deleted file, got {inc2}"

        # 3. Test `ase stats --json`
        stats = run_ase("stats", "--db", str(db_path))
        assert stats["files_count"] == idx_res["files_indexed"] + 1 - 1
        assert stats["symbols_count"] > 0
        assert stats["resolved_edges"] > 0

        # 4. Test `ase query callgraph --json`
        cg = run_ase("query", "callgraph", "--db", str(db_path), "--symbol", "batchExecuteMany", "--direction", "callees", "--depth", "15")
        assert len(cg["root_symbols"]) >= 1
        hop1 = [c for c in cg["callees"] if c["hop"] == 1]
        assert len(hop1) >= 14, f"[:8] truncation regression: got {len(hop1)}"

        # 5. Test `ase query slice --json`
        sl = run_ase("query", "slice", "--db", str(db_path), "--symbol", "depositNative", "--budget-lines", "40")
        assert sl["definition"] is not None
        assert "depositNative" in sl["source_excerpt"]
        assert len(sl["seams"]) >= 1

        # 6. Test `ase query stateflow --json`
        sf = run_ase("query", "stateflow", "--db", str(db_path), "--state", "stepCount")
        assert len(sf["transitions"]) >= 14
        assert len(sf["coupled_writers"]) >= 1

        # 7. Test `ase query storage --json` (and verify zero incremental corruption of VaultImpl + mainPos.*)
        stor = run_ase("query", "storage", "--db", str(db_path), "--contract", "VaultImpl")
        assert len(stor["layouts"]) == 1
        assert stor["layouts"][0]["c3_mro"] == ["BaseOwnableUpgradeable", "VaultBase", "IVault", "VaultImpl"]
        slot_names = [s["var_name"] for s in stor["layouts"][0]["slots"]]
        expected_slots = [
            "owner", "paused", "capA", "capB", "version", "guardian",
            "mainPos.owner", "mainPos.shares", "mainPos.debt",
            "balances", "totalAssets", "exchangeRate", "stepCount",
        ]
        assert slot_names == expected_slots, f"incremental storage regression: got {slot_names} want {expected_slots}"

        # 7b. Test 0-change `--incremental` fast early exit preserves storage slots
        inc0 = run_ase("index", str(work_repo), "--db", str(db_path), "--incremental")
        assert inc0["files_indexed"] == 0, f"expected 0 files indexed on 0-change incremental, got {inc0}"
        assert inc0["files_skipped_unchanged"] == stats["files_count"]
        assert inc0["storage_slots"] == inc2["storage_slots"]

        # 7c. Test `routeViaInterface` has no duplicate plain `calls` to transform and no spurious `returns` edge
        cg_route = run_ase("query", "callgraph", "--db", str(db_path), "--symbol", "routeViaInterface", "--direction", "callees")
        assert not any(u["dst_name"] == "returns" for u in cg_route["unresolved_edges"]), f"spurious returns edge: {cg_route['unresolved_edges']}"
        transform_edges = [c for c in cg_route["callees"] if c["name"] == "transform"]
        assert len(transform_edges) == 2, f"expected interface + concrete implementor edges, got {transform_edges}"
        assert all(c["edge_kind"] == "calls_interface" and c["resolution_status"] == "interface_dispatched" for c in transform_edges), f"duplicate plain calls edge: {transform_edges}"
        assert {c["fqn"] for c in transform_edges} == {"poly_repo::IVault::transform", "poly_repo::VaultImpl::transform"}

        # 7d. Test CLI validation: invalid --direction rejected with non-zero exit code & missing symbol uses []
        bad_dir = subprocess.run(
            [str(BIN_ASE), "query", "callgraph", "--db", str(db_path), "--symbol", "depositNative", "--direction", "bogus", "--json"],
            capture_output=True, text=True, check=False,
        )
        assert bad_dir.returncode != 0, "expected non-zero exit on invalid --direction"

        missing_cg = run_ase("query", "callgraph", "--db", str(db_path), "--symbol", "DoesNotExistXYZ999")
        assert missing_cg["root_symbols"] == [], f"expected [] not null for missing root_symbols, got {missing_cg['root_symbols']}"

        # 7e. Test single-file root `--incremental` (unchanged skip + modified replace without UNIQUE constraint error)
        single_sol = tmp / "Single.sol"
        single_sol.write_text("pragma solidity ^0.8.24;\ncontract Single { uint256 public x; }\n", encoding="utf-8")
        single_db = tmp / "single.db"
        s1 = run_ase("index", str(single_sol), "--db", str(single_db), "--incremental")
        assert s1["files_indexed"] == 1
        s2 = run_ase("index", str(single_sol), "--db", str(single_db), "--incremental")
        assert s2["files_indexed"] == 0 and s2["files_skipped_unchanged"] == 1, f"single-file unchanged incremental failed: {s2}"
        single_sol.write_text("pragma solidity ^0.8.24;\ncontract Single { uint256 public x; uint256 public y; }\n", encoding="utf-8")
        s3 = run_ase("index", str(single_sol), "--db", str(single_db), "--incremental")
        assert s3["files_indexed"] == 1, f"single-file modified incremental failed: {s3}"

        # 8. Test `ase query seams --json`
        seams = run_ase("query", "seams", "--db", str(db_path))
        assert seams["total"] >= 10
        assert "ton_opcode_ts" in seams["by_kind"]

        # 9. Test `ase query recovery --json`
        rec = run_ase("query", "recovery", "--db", str(db_path))
        assert rec["independent_count"] >= 1
        assert rec["state_dependent_count"] >= 1

        # 10. Test Python ASEClient (CLI wrappers + read-only SQLite URI query + #hash path + materialized L0 stats)
        client = ASEClient(db_path)
        c_stats = client.stats()
        assert c_stats["files_count"] == stats["files_count"]
        c_snap = client.query_sql_readonly("SELECT value FROM meta WHERE key = 'stats_snapshot_json'")
        assert len(c_snap) == 1 and json.loads(c_snap[0]["value"])["files_count"] == stats["files_count"]
        c_rows = client.query_sql_readonly("SELECT name FROM symbols WHERE name = ?", ("added_helper",))
        assert len(c_rows) == 1 and c_rows[0]["name"] == "added_helper"
        c_del = client.query_sql_readonly("SELECT COUNT(*) AS cnt FROM files WHERE rel_path = ?", ("deploy.sh",))
        assert c_del[0]["cnt"] == 0

        hash_db = tmp / "db with #hash space.db"
        shutil.copy2(db_path, hash_db)
        hash_client = ASEClient(hash_db)
        h_rows = hash_client.query_sql_readonly("SELECT COUNT(*) AS cnt FROM symbols")
        assert h_rows[0]["cnt"] == stats["symbols_count"]

        # 11. Test CLI `ase query slice --budget-lines 150 --json` stays <= 40 KB on a 120-callee hub
        hub_dir = tmp / "hub_repo"
        hub_dir.mkdir()
        hub_lines = ["pragma solidity ^0.8.24;", "contract HubCLI {"]
        for idx in range(80):
            hub_lines.append(f"    uint256 public v{idx};")
        hub_lines.append("    function withdraw(uint256 x) external {")
        for idx in range(120):
            hub_lines.append(f"        _fn{idx}(x);")
        hub_lines.append("    }")
        for idx in range(120):
            hub_lines.append(f"    function _fn{idx}(uint256 a) internal {{ v{idx % 80} += a; }}")
        hub_lines.append("}")
        (hub_dir / "HubCLI.sol").write_text("\n".join(hub_lines) + "\n", encoding="utf-8")
        hub_db = tmp / "hub.db"
        run_ase("index", str(hub_dir), "--db", str(hub_db))
        proc = subprocess.run(
            [str(BIN_ASE), "query", "slice", "--db", str(hub_db), "--symbol", "withdraw", "--depth", "3", "--budget-lines", "150", "--json"],
            capture_output=True, text=True, check=False,
        )
        assert proc.returncode == 0, proc.stderr
        assert len(proc.stdout.encode("utf-8")) <= 40960, f"slice JSON exceeded 40 KB: {len(proc.stdout)} bytes"
        hub_sl = json.loads(proc.stdout)
        assert hub_sl["omitted_items"] > 0, f"expected omitted_items > 0, got {hub_sl['omitted_items']}"

        # 12. Test DEFECT-1 (same-name contract storage isolation, UDVT, contract-type width) & DEFECT-3 (Move &*Cap)
        d_root_a = tmp / "repo_a"
        d_root_b = tmp / "repo_b"
        (d_root_a / "contracts").mkdir(parents=True)
        (d_root_a / "test" / "v2").mkdir(parents=True)
        d_root_b.mkdir(parents=True)
        (d_root_a / "contracts" / "RelayHub.sol").write_text(
            "pragma solidity ^0.8.24;\ncontract RelayHub { uint256 public h; }\n", encoding="utf-8"
        )
        (d_root_a / "contracts" / "Vault.sol").write_text(
            'pragma solidity ^0.8.24;\nimport "./RelayHub.sol";\ntype Price is uint128;\n'
            "contract Vault {\n    Price public price;\n    uint128 public other;\n"
            "    RelayHub public hub;\n    uint96 public fee;\n}\n",
            encoding="utf-8",
        )
        (d_root_b / "Vault.sol").write_text(
            "pragma solidity ^0.8.24;\ncontract Vault { uint256 public onlyInRepoB; }\n", encoding="utf-8"
        )
        (d_root_a / "contracts" / "RelayAllocator.sol").write_text(
            "pragma solidity ^0.8.24;\ncontract RelayAllocator { mapping(bytes32 => bool) public payloadBuilders; }\n",
            encoding="utf-8",
        )
        (d_root_a / "test" / "v2" / "RelayAllocator.sol").write_text(
            "pragma solidity ^0.8.24;\ncontract RelayAllocator { uint256 public extra; mapping(bytes32 => bool) public payloadBuilders; }\n",
            encoding="utf-8",
        )
        (d_root_a / "cap_vault.move").write_text(
            "module repo_a::cap_vault {\n"
            "    struct AdminCap has key { id: UID }\n"
            "    struct Pool has key { id: UID, fee: u64 }\n"
            "    public entry fun set_fee(_cap: &AdminCap, pool: &mut Pool, new_fee: u64) { pool.fee = new_fee; }\n"
            "    public entry fun swap(pool: &mut Pool, ctx: &mut TxContext) {}\n"
            "}\n",
            encoding="utf-8",
        )
        d_db = tmp / "defects13.db"
        run_ase("index", str(d_root_a), str(d_root_b), "--db", str(d_db))

        v_stor = run_ase("query", "storage", "--db", str(d_db), "--contract", "Vault")
        assert len(v_stor["layouts"]) == 2, f"expected 2 separate Vault layouts, got {v_stor['layouts']}"
        va = next(lay for lay in v_stor["layouts"] if lay.get("contract_fqn") == "repo_a::Vault")
        va_slots = {s["var_name"]: s for s in va["slots"]}
        assert va_slots["price"]["slot_index"] == 0 and va_slots["price"]["byte_offset"] == 0 and va_slots["price"]["byte_size"] == 16
        assert va_slots["other"]["slot_index"] == 0 and va_slots["other"]["byte_offset"] == 16 and va_slots["other"]["byte_size"] == 16
        assert va_slots["hub"]["slot_index"] == 1 and va_slots["hub"]["byte_offset"] == 0 and va_slots["hub"]["byte_size"] == 20
        assert va_slots["fee"]["slot_index"] == 1 and va_slots["fee"]["byte_offset"] == 20 and va_slots["fee"]["byte_size"] == 12

        ra_stor = run_ase("query", "storage", "--db", str(d_db), "--contract", "RelayAllocator")
        assert len(ra_stor["layouts"]) == 2, f"expected 2 unmerged RelayAllocator layouts, got {ra_stor['layouts']}"
        for lay in ra_stor["layouts"]:
            names = [s["var_name"] for s in lay["slots"]]
            assert names.count("payloadBuilders") == 1, f"merged payloadBuilders in {lay}"

        sl_fee = run_ase("query", "slice", "--db", str(d_db), "--symbol", "set_fee")
        assert sl_fee["definition"]["is_unprivileged_callable"] is False
        assert any(g["guard_kind"] == "move_cap" and g["guard_name"] == "AdminCap" for g in sl_fee["guards"])
        cg_swap = run_ase("query", "callgraph", "--db", str(d_db), "--symbol", "swap")
        assert cg_swap["root_symbols"][0]["is_unprivileged_callable"] is True

    print("ALL CLI CONTRACT & CLIENT TESTS PASSED")


if __name__ == "__main__":
    main()
