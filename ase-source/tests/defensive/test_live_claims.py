"""Live polyglot integration tests against M1 `bin/ase` and the 8 M2 target repositories."""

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

from defensive.ase_client import AseClient, DEFAULT_ASE_BIN
from defensive.check_invariants import main as inv_main, run_invariant_checks
from defensive.models import ClaimSpec
from defensive.verify_claim import load_claim_spec, main as verify_main, verify_claim

CLAIMS_DIR = ROOT / "defensive" / "claims"

TARGET_REPOS = (
    "/root/.gemini/antigravity/scratch/aurora-audit/omni-bridge",
    "/root/.gemini/antigravity/scratch/aurora-audit/aurora-controller-factory",
    "/root/.gemini/antigravity/scratch/aurora-audit/aurora-eth-connector",
    "/root/SMART_CONTRACT_AUDIT/targets/ember",
    "/root/SMART_CONTRACT_AUDIT/targets/v4lend",
    "/root/SMART_CONTRACT_AUDIT/targets/navi-fresh-20261021",
    "/root/SMART_CONTRACT_AUDIT/targets/relay-depository",
    "/root/SMART_CONTRACT_AUDIT/targets/relay-settlement",
)


class LiveClaimsTests(unittest.TestCase):
    _tmpdir: tempfile.TemporaryDirectory[str]
    _db_path: Path
    _ase_bin: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._ase_bin = Path(os.environ.get("ASE_BIN", DEFAULT_ASE_BIN))
        if not cls._ase_bin.exists():
            raise AssertionError(f"M1 bin/ase binary missing at {cls._ase_bin}")
        for repo in TARGET_REPOS:
            if not Path(repo).exists():
                raise AssertionError(f"Required read-only target repo missing: {repo}")

        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._db_path = Path(cls._tmpdir.name) / "m2_live.db"
        roots_file = Path(cls._tmpdir.name) / "roots.txt"
        roots_file.write_text("\n".join(TARGET_REPOS) + "\n", encoding="utf-8")

        proc = subprocess.run(
            [
                str(cls._ase_bin),
                "index",
                "--roots-file",
                str(roots_file),
                "--db",
                str(cls._db_path),
                "--json",
            ],
            shell=False,
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode != 0:
            raise AssertionError(f"bin/ase index failed ({proc.returncode}): {proc.stderr or proc.stdout}")
        cls._index_summary = json.loads(proc.stdout)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmpdir.cleanup()

    def test_live_stats_and_zero_missing_fields_across_8_repos(self) -> None:
        client = AseClient(db_path=self._db_path, ase_bin=self._ase_bin)
        stats = client.stats()
        self.assertEqual(stats.missing_fields, [])
        self.assertGreater(stats.files_indexed, 1000)
        self.assertGreater(stats.total_lines, 300000)
        self.assertGreater(stats.symbols, 15000)
        self.assertGreater(stats.edges, 50000)
        self.assertGreater(stats.seams, 1000)
        for lang in ("solidity", "move", "rust", "cairo", "func", "typescript"):
            self.assertIn(lang, stats.languages)
            self.assertGreater(stats.languages[lang], 0)

    def test_live_pass_claims_across_move_rust_and_func(self) -> None:
        pass_specs = (
            "navi_sui_dust_treasury_skew.json",
            "aurora_eth_connector_missing_refund_seam.json",
            "relay_depository_ton_jetton_gas_gap.json",
        )
        for spec_name in pass_specs:
            with self.subTest(spec=spec_name):
                claim = load_claim_spec(CLAIMS_DIR / spec_name)
                report = verify_claim(claim, db_path=self._db_path, ase_bin=self._ase_bin)
                self.assertEqual(report.mode, "live_db")
                self.assertEqual(report.verdict, "PASS")
                self.assertEqual(report.confidence, "high")
                self.assertEqual(report.pillars["semantic_slice"].status, "PASS")
                self.assertEqual(report.pillars["negative_control"].status, "PASS")
                self.assertEqual(report.pillars["caller_consumer"].status, "PASS")
                self.assertEqual(report.pillars["defensive_invariants"].status, "PASS")
                self.assertTrue(report.four_link_summary.link1_upstream_entry)
                self.assertTrue(report.four_link_summary.link2_unprivileged)
                self.assertTrue(report.four_link_summary.link3_consumer)
                self.assertTrue(report.four_link_summary.link4_delta_vs_control)
                self.assertFalse(any("Adaptive normalizer" in lim for lim in report.limitations))
                self.assertFalse(report.safety_attestation["weaponized_payloads"])

        # CLI --json + --expect PASS check
        with tempfile.TemporaryDirectory() as out_dir:
            out_file = Path(out_dir) / "navi_live.json"
            rc = verify_main(
                [
                    "--db",
                    str(self._db_path),
                    "--ase-bin",
                    str(self._ase_bin),
                    "--claim-spec",
                    str(CLAIMS_DIR / "navi_sui_dust_treasury_skew.json"),
                    "--json",
                    "--out",
                    str(out_file),
                    "--expect",
                    "PASS",
                ]
            )
            self.assertEqual(rc, 0)
            parsed = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(parsed["verdict"], "PASS")
            self.assertEqual(parsed["mode"], "live_db")

    def test_live_falsified_claims_across_polyglot_repos(self) -> None:
        falsified_specs = (
            "ember_forwarded_rbac_pause.json",
            "ember_bridgemint_blacklist_falsified.json",
            "v4lend_self_liquidation_parity.json",
            "v4lend_daily_net_inflow_conservation.json",
            "relay_depository_cei_and_constructor.json",
            "omni_bridge_aptos_last_admin_bitmap.json",
            "omni_bridge_cairo_251bit_bitmap.json",
            "relay_settlement_oracle_dedup.json",
        )
        for spec_name in falsified_specs:
            with self.subTest(spec=spec_name):
                claim = load_claim_spec(CLAIMS_DIR / spec_name)
                report = verify_claim(claim, db_path=self._db_path, ase_bin=self._ase_bin)
                self.assertEqual(report.mode, "live_db")
                self.assertEqual(report.verdict, "FALSIFIED")
                self.assertEqual(report.pillars["semantic_slice"].status, "PASS")
                self.assertEqual(report.pillars["negative_control"].status, "FALSIFIED")
                self.assertGreater(len(report.falsification_reasons), 0)
                self.assertFalse(any("Adaptive normalizer" in lim for lim in report.limitations))

        # Aptos permanent_freeze falsification must specifically detect independent set_pause_flags
        aptos_rep = verify_claim(
            load_claim_spec(CLAIMS_DIR / "omni_bridge_aptos_last_admin_bitmap.json"),
            db_path=self._db_path,
            ase_bin=self._ase_bin,
        )
        self.assertEqual(aptos_rep.pillars["recovery_paths"].status, "FALSIFIED")
        self.assertIn("set_pause_flags", aptos_rep.pillars["recovery_paths"].summary)

        # Ember forwarded RBAC & bridgeMint must be capability-closed on caller_consumer
        ember_rep = verify_claim(
            load_claim_spec(CLAIMS_DIR / "ember_bridgemint_blacklist_falsified.json"),
            db_path=self._db_path,
            ase_bin=self._ase_bin,
        )
        self.assertEqual(ember_rep.pillars["caller_consumer"].status, "FALSIFIED")
        self.assertIn("onlyBridgeAdapter", ember_rep.pillars["caller_consumer"].summary)

        # Aurora controller factory: M1 rust.go `pub const fn` bug omits add_release_blob,
        # so Pillar 1 is honestly INCONCLUSIVE while Z3 UNSAT falsifies the claim at medium confidence.
        aurora_cf_rep = verify_claim(
            load_claim_spec(CLAIMS_DIR / "aurora_controller_add_release_blob_closed.json"),
            db_path=self._db_path,
            ase_bin=self._ase_bin,
        )
        self.assertEqual(aurora_cf_rep.verdict, "FALSIFIED")
        self.assertEqual(aurora_cf_rep.confidence, "medium")
        self.assertEqual(aurora_cf_rep.pillars["semantic_slice"].status, "INCONCLUSIVE")

        # CLI --json + --expect FALSIFIED check
        with tempfile.TemporaryDirectory() as out_dir:
            out_file = Path(out_dir) / "ember_live.json"
            rc = verify_main(
                [
                    "--db",
                    str(self._db_path),
                    "--ase-bin",
                    str(self._ase_bin),
                    "--claim-spec",
                    str(CLAIMS_DIR / "ember_bridgemint_blacklist_falsified.json"),
                    "--json",
                    "--out",
                    str(out_file),
                    "--expect",
                    "FALSIFIED",
                ]
            )
            self.assertEqual(rc, 0)
            parsed = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(parsed["verdict"], "FALSIFIED")

    def test_live_check_invariants_across_repos(self) -> None:
        full_rep = run_invariant_checks(db_path=self._db_path, ase_bin=self._ase_bin)
        self.assertEqual(full_rep.mode, "live_db")
        self.assertGreater(full_rep.corpus_stats["files_indexed"], 1000)
        self.assertGreater(full_rep.corpus_stats["seams"], 1000)
        self.assertGreater(full_rep.summary["total_checked"], 1000)
        self.assertEqual(full_rep.summary["inconclusive"], 0)
        self.assertFalse(any("Absent upstream fields" in lim for lim in full_rep.limitations))
        self.assertFalse(full_rep.safety_attestation["weaponized_payloads"])

        # Per-repo live CLI sweep on relay-depository should detect allocator constructor parity divergence
        with tempfile.TemporaryDirectory() as out_dir:
            out_file = Path(out_dir) / "inv_relay.json"
            rc = inv_main(
                [
                    "--db",
                    str(self._db_path),
                    "--ase-bin",
                    str(self._ase_bin),
                    "--repo",
                    "relay-depository",
                    "--json",
                    "--out",
                    str(out_file),
                ]
            )
            self.assertEqual(rc, 0)
            parsed = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(parsed["mode"], "live_db")
            self.assertEqual(parsed["summary"]["inconclusive"], 0)
            self.assertGreater(parsed["summary"]["passed"], 0)

        # Live coupled-writers sweep must evaluate multi-variable peer skew without cross-repo mixing
        # or 1:1 duplication with sibling-parity, and filter clock/handler/E2E noise.
        cw_rep = run_invariant_checks(
            db_path=self._db_path, ase_bin=self._ase_bin, checks=["coupled-writers"]
        )
        sp_rep = run_invariant_checks(
            db_path=self._db_path, ase_bin=self._ase_bin, checks=["sibling-parity"]
        )
        self.assertGreater(cw_rep.summary["total_checked"], 0)
        self.assertEqual(cw_rep.summary["inconclusive"], 0)
        cw_syms = {(f.symbol, tuple(f.evidence.get("missing_coupled_writes", []))) for f in cw_rep.findings}
        sp_syms = {(f.symbol, (f.evidence.get("state_name", ""),)) for f in sp_rep.findings}
        self.assertEqual(cw_syms & sp_syms, set())
        for finding in cw_rep.findings + sp_rep.findings:
            low = (finding.symbol + " " + finding.message).lower()
            self.assertNotIn("clock.timestamp_ms", low)
            self.assertNotIn("v4vaulthandler", low)
            self.assertNotIn("unichainforkhookathone2e", low)
            repo_prefix = finding.symbol.split("::", 1)[0] if "::" in finding.symbol else ""
            if repo_prefix:
                for gw in finding.evidence.get("guarded_writers", []):
                    self.assertTrue(gw.startswith(repo_prefix + "::"))

        # Live relay-settlement sweep must emit 0 storage-collision false positives,
        # 0 /test/ sibling-parity leaks, and 0 self-peer findings.
        rs_rep = run_invariant_checks(
            db_path=self._db_path, ase_bin=self._ase_bin, repo="relay-settlement"
        )
        self.assertEqual([f for f in rs_rep.findings if f.check == "storage-collision"], [])
        for sp_f in (f for f in rs_rep.findings if f.check == "sibling-parity"):
            self.assertNotIn("/test/", sp_f.file.lower())
            self.assertNotIn(sp_f.symbol, sp_f.evidence.get("guarded_peers", []))

    def test_live_unresolved_symbol_zero_consumer_isolation_and_slice_cap(self) -> None:
        # 1. Unresolved symbol with --strict must return exit 3 and INCONCLUSIVE on P1/P3/P5
        with tempfile.TemporaryDirectory() as out_dir:
            out_file = Path(out_dir) / "nonexistent.json"
            rc = verify_main(
                [
                    "--db",
                    str(self._db_path),
                    "--ase-bin",
                    str(self._ase_bin),
                    "--symbol",
                    "nonexistent::Fake::foo",
                    "--claim-type",
                    "missing_guard",
                    "--repo",
                    "ember",
                    "--json",
                    "--strict",
                    "--out",
                    str(out_file),
                ]
            )
            self.assertEqual(rc, 3)
            parsed = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(parsed["verdict"], "INCONCLUSIVE")
            self.assertEqual(parsed["pillars"]["semantic_slice"]["status"], "INCONCLUSIVE")
            self.assertEqual(parsed["pillars"]["caller_consumer"]["status"], "INCONCLUSIVE")
            self.assertEqual(parsed["pillars"]["defensive_invariants"]["status"], "INCONCLUSIVE")
            self.assertFalse(parsed["four_link_summary"]["link2_unprivileged"])
            self.assertFalse(parsed["four_link_summary"]["link3_consumer"])

        # 2. Small budget_lines triggers M1 omitted_items cap while preserving PASS verdict
        navi_claim = load_claim_spec(CLAIMS_DIR / "navi_sui_dust_treasury_skew.json")
        capped_rep = verify_claim(
            navi_claim, db_path=self._db_path, ase_bin=self._ase_bin, budget_lines=5
        )
        self.assertEqual(capped_rep.verdict, "PASS")
        self.assertEqual(capped_rep.pillars["semantic_slice"].status, "PASS")

        # 3. Isolated contract indexed alongside omni-bridge + aurora-eth-connector cannot borrow foreign seams
        with tempfile.TemporaryDirectory() as iso_dir:
            iso_repo = Path(iso_dir) / "iso_repo"
            iso_repo.mkdir()
            (iso_repo / "Lonely.sol").write_text(
                "// SPDX-License-Identifier: MIT\n"
                "pragma solidity ^0.8.20;\n"
                "contract Lonely {\n"
                "    uint256 public counter;\n"
                "    function poke(uint256 x) external { counter = x; }\n"
                "}\n",
                encoding="utf-8",
            )
            iso_db = Path(iso_dir) / "iso_multi.db"
            idx_proc = subprocess.run(
                [
                    str(self._ase_bin),
                    "index",
                    TARGET_REPOS[0],
                    TARGET_REPOS[2],
                    str(iso_repo),
                    "--db",
                    str(iso_db),
                    "--json",
                ],
                shell=False,
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(idx_proc.returncode, 0, msg=idx_proc.stderr)
            lonely_claim = ClaimSpec.from_dict(
                {
                    "claim_id": "LIVE-ISO-LONELY-001",
                    "title": "Isolated contract with zero consumers",
                    "target_repo": "iso_repo",
                    "language": "solidity",
                    "claim_type": "missing_guard",
                    "target": {
                        "symbol": "iso_repo::Lonely::poke",
                        "contract": "Lonely",
                        "state_vars": ["counter"],
                    },
                    "control": {"expected_guards": ["onlyOwner"]},
                    "links": {
                        "upstream_guard_preserved": True,
                        "downstream_consumers": [],
                        "victim_ne_mover": True,
                    },
                }
            )
            iso_rep = verify_claim(lonely_claim, db_path=iso_db, ase_bin=self._ase_bin)
            self.assertEqual(iso_rep.verdict, "FALSIFIED")
            self.assertEqual(iso_rep.pillars["caller_consumer"].status, "FALSIFIED")
            self.assertFalse(iso_rep.four_link_summary.link3_consumer)


if __name__ == "__main__":
    unittest.main()
