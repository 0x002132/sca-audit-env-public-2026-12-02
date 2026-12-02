#!/usr/bin/env python3
"""E2E tests for PoC-free defensive verification scripts (`defensive/verify_claim.py` & `check_invariants.py`)."""

from __future__ import annotations

import json
from pathlib import Path

from conftest_e2e import E2ETestCase
from e2e_lib import (
    assert_verdict_schema,
    assert_zero_weaponized_payloads,
)

AURORA_BASE = Path("/root/.gemini/antigravity/scratch/aurora-audit")
SCA_TARGETS_BASE = Path("/root/SMART_CONTRACT_AUDIT") / "targets"


class DefensiveVerificationE2ETests(E2ETestCase):
    """End-to-end defensive claim & invariant verification with zero weaponized payloads."""

    def test_def_e2e_go_bridge_positive_and_negative_controls(self) -> None:
        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])
        pos_spec = self.write_claim_spec(self.gt["fixtures"]["go_bridge"]["claims"]["positive"], "go_pos.json")
        neg_spec = self.write_claim_spec(self.gt["fixtures"]["go_bridge"]["claims"]["negative"], "go_neg.json")

        pos_res = self.defensive.verify_claim(db, pos_spec)
        self.assertEqual(assert_verdict_schema(pos_res.data), "PASS")
        assert_zero_weaponized_payloads(pos_res.stdout)

        neg_res = self.defensive.verify_claim(db, neg_spec)
        self.assertEqual(assert_verdict_schema(neg_res.data), "FALSIFIED")
        assert_zero_weaponized_payloads(neg_res.stdout)

    def test_def_e2e_vyper_vault_positive_and_negative_controls(self) -> None:
        db, _ = self.cfg.get_indexed_db("vyper_vault", [self.fixture_path("vyper_vault")])
        pos_spec = self.write_claim_spec(self.gt["fixtures"]["vyper_vault"]["claims"]["positive"], "vy_pos.json")
        neg_spec = self.write_claim_spec(self.gt["fixtures"]["vyper_vault"]["claims"]["negative"], "vy_neg.json")

        pos_res = self.defensive.verify_claim(db, pos_spec)
        self.assertEqual(assert_verdict_schema(pos_res.data), "PASS")
        assert_zero_weaponized_payloads(pos_res.stdout)

        neg_res = self.defensive.verify_claim(db, neg_spec)
        self.assertEqual(assert_verdict_schema(neg_res.data), "FALSIFIED")
        assert_zero_weaponized_payloads(neg_res.stdout)

    def test_def_e2e_check_invariants_on_cross_vm_pairs(self) -> None:
        db, _ = self.cfg.get_indexed_db("cross_vm_pairs", [self.fixture_path("cross_vm_pairs")])
        res = self.defensive.check_invariants(db)
        self.assertIsInstance(res.data, dict)
        assert_zero_weaponized_payloads(res.stdout)
        assert_zero_weaponized_payloads(res.data)

    def _assert_invariant_report_schema(self, data: object, label: str) -> None:
        self.assertIsInstance(data, dict, f"{label}: invariant report must be a dict")
        assert isinstance(data, dict)

        checks_run = data.get("checks_run")
        self.assertIsInstance(checks_run, list, f"{label}: checks_run must be a list")
        self.assertGreater(len(checks_run), 0, f"{label}: checks_run must be non-empty")
        self.assertTrue(
            all(isinstance(c, str) and c.strip() for c in checks_run),
            f"{label}: checks_run entries must be non-empty strings: {checks_run}",
        )

        summary = data.get("summary")
        self.assertIsInstance(summary, dict, f"{label}: summary must be a dict")
        for key in ("total_checked", "passed", "violated", "inconclusive"):
            self.assertIn(key, summary, f"{label}: summary missing {key!r}")
            self.assertIsInstance(summary[key], int, f"{label}: summary[{key!r}] must be int")
            self.assertGreaterEqual(summary[key], 0, f"{label}: summary[{key!r}] must be >= 0")

        self.assertGreater(
            summary["total_checked"],
            0,
            f"{label}: expected summary.total_checked > 0, got {summary}",
        )
        self.assertEqual(
            summary["passed"] + summary["violated"] + summary["inconclusive"],
            summary["total_checked"],
            f"{label}: summary counts must sum to total_checked: {summary}",
        )

        findings = data.get("findings")
        self.assertIsInstance(findings, list, f"{label}: findings must be a list")
        violated_count = sum(
            1 for item in findings if isinstance(item, dict) and item.get("status") == "VIOLATED"
        )
        self.assertEqual(
            violated_count,
            summary["violated"],
            f"{label}: findings VIOLATED count ({violated_count}) != summary.violated ({summary['violated']})",
        )

        corpus_stats = data.get("corpus_stats")
        self.assertIsInstance(corpus_stats, dict, f"{label}: corpus_stats must be a dict")
        self.assertGreater(corpus_stats.get("files_indexed", 0), 0, f"{label}: files_indexed must be > 0")
        self.assertGreater(corpus_stats.get("symbols", 0), 0, f"{label}: symbols must be > 0")

        safety = data.get("safety_attestation")
        self.assertIsInstance(safety, dict, f"{label}: safety_attestation must be a dict")
        self.assertIs(safety.get("weaponized_payloads"), False)
        self.assertIs(safety.get("target_edits"), False)

    def test_def_e2e_real_target_ember_invariants_and_claims(self) -> None:
        ember_dir = SCA_TARGETS_BASE / "ember"
        if not ember_dir.is_dir():
            self.skipTest(f"Target dir not present: {ember_dir}")
        db, _ = self.cfg.get_indexed_db("real_ember", [ember_dir], workers=4)
        inv_res = self.defensive.check_invariants(db, timeout=180)
        self._assert_invariant_report_schema(inv_res.data, "ember")
        assert_zero_weaponized_payloads(inv_res.stdout)
        assert_zero_weaponized_payloads(inv_res.data)

    def test_def_e2e_real_target_omni_bridge_invariants_and_claims(self) -> None:
        omni_dir = AURORA_BASE / "omni-bridge"
        if not omni_dir.is_dir():
            self.skipTest(f"Target dir not present: {omni_dir}")
        db, _ = self.cfg.get_indexed_db("real_omni_bridge", [omni_dir], workers=4)
        inv_res = self.defensive.check_invariants(db, timeout=180)
        self._assert_invariant_report_schema(inv_res.data, "omni-bridge")
        assert_zero_weaponized_payloads(inv_res.stdout)
        assert_zero_weaponized_payloads(inv_res.data)

    def test_def_e2e_discovered_defensive_claim_specs(self) -> None:
        claims_dir = self.cfg.defensive_dir / "claims"
        if not claims_dir.is_dir():
            self.skipTest("No defensive/claims directory present")
        claim_files = sorted(claims_dir.glob("*.json"))
        if not claim_files:
            self.skipTest("No *.json claim specs in defensive/claims/")

        for cf in claim_files:
            raw = json.loads(cf.read_text(encoding="utf-8"))
            target_hint = raw.get("target_repo") or raw.get("repo") or "omni-bridge"
            candidate_aurora = AURORA_BASE / target_hint
            candidate_sca = SCA_TARGETS_BASE / target_hint
            target_path = candidate_aurora if candidate_aurora.is_dir() else candidate_sca
            if not target_path.is_dir():
                continue
            db, _ = self.cfg.get_indexed_db(f"real_{target_path.name}", [target_path], workers=4)
            res = self.defensive.verify_claim(db, cf, timeout=180)
            verdict = assert_verdict_schema(res.data)
            expected = raw.get("expected_verdict")
            if isinstance(expected, str):
                self.assertEqual(verdict, expected.upper(), f"Claim {cf.name} expected {expected}, got {verdict}")
            assert_zero_weaponized_payloads(res.stdout)
            assert_zero_weaponized_payloads(res.data)

    def test_def_e2e_solc_smtchecker_z3_bmc_positive_and_negative(self) -> None:
        solc_bin = Path("/root/.svm/0.8.30/solc-0.8.30")
        if not solc_bin.exists():
            self.skipTest(f"solc-0.8.30 not present at {solc_bin}")

        db, _ = self.cfg.get_indexed_db("go_bridge", [self.fixture_path("go_bridge")])

        pos_claim = {
            "schema_version": "1.0",
            "claim_id": "CLM-SOLC-SMT-POS-001",
            "title": "solc-0.8.30 Z3 BMC confirms missing monotonic nonce check vs safe sibling",
            "target_repo": "go_bridge",
            "language": "solidity",
            "claim_type": "missing_guard",
            "expected_verdict": "PASS",
            "target": {
                "symbol": "go_bridge::RelayerService::ProcessWithdraw",
                "contract": "RelayerService",
                "file_hint": "bridge_relayer.go",
                "state_vars": ["PendingNonce", "TotalLocked"],
            },
            "control": {
                "sibling_symbol": "go_bridge::GoBridgeVault::bridgeDeposit",
                "expected_guards": ["requireNonceIncrement"],
                "rationale": "GoBridgeVault.bridgeDeposit enforces nonce > processedNonce.",
            },
            "participants": {"attacker_nature": "any-user", "victim_nature": "protocol-asset", "trust_role": "none"},
            "links": {
                "upstream_guard_preserved": True,
                "downstream_consumers": ["go_bridge::GoBridgeVault::releaseWithProof"],
                "victim_ne_mover": True,
            },
            "compiler_smt": {
                "engine": "bmc",
                "timeout_ms": 2000,
                "target_source": (
                    "contract WithdrawRelayTarget {\n"
                    "    uint64 public processedNonce;\n"
                    "    mapping(uint64 => bool) public used;\n"
                    "    function processWithdraw(uint64 nonce) public {\n"
                    "        bool isFresh = !used[nonce];\n"
                    "        used[nonce] = true;\n"
                    "        processedNonce = nonce;\n"
                    "        assert(isFresh);\n"
                    "    }\n"
                    "}"
                ),
                "control_source": (
                    "contract WithdrawRelayControl {\n"
                    "    uint64 public processedNonce;\n"
                    "    function processWithdraw(uint64 nonce) public {\n"
                    "        require(nonce > processedNonce);\n"
                    "        uint64 prev = processedNonce;\n"
                    "        processedNonce = nonce;\n"
                    "        assert(processedNonce > prev);\n"
                    "    }\n"
                    "}"
                ),
            },
        }
        pos_spec = self.write_claim_spec(pos_claim, "solc_smt_pos.json")
        pos_res = self.defensive.verify_claim(db, pos_spec, timeout=120)
        self.assertEqual(assert_verdict_schema(pos_res.data), "PASS")
        smt_pos = pos_res.data.get("smt_result") or {}
        self.assertTrue(smt_pos.get("available"), f"Expected solc SMT available: {smt_pos}")
        self.assertIn("solc_smtchecker", smt_pos.get("backend", ""))
        self.assertEqual(smt_pos.get("target_sat"), "SAT")
        self.assertEqual(smt_pos.get("control_sat"), "UNSAT")
        assert_zero_weaponized_payloads(pos_res.stdout)

        neg_claim = {
            "schema_version": "1.0",
            "claim_id": "CLM-SOLC-SMT-NEG-001",
            "title": "solc-0.8.30 Z3 BMC falsifies claim when target enforces monotonic nonce",
            "target_repo": "go_bridge",
            "language": "solidity",
            "claim_type": "missing_guard",
            "expected_verdict": "FALSIFIED",
            "target": {
                "symbol": "go_bridge::RelayerService::ProcessWithdraw",
                "contract": "RelayerService",
                "file_hint": "bridge_relayer.go",
                "state_vars": ["PendingNonce", "TotalLocked"],
            },
            "control": {
                "sibling_symbol": "go_bridge::GoBridgeVault::bridgeDeposit",
                "expected_guards": ["requireNonceIncrement"],
                "rationale": "Monotonic nonce guard holds under solc BMC+Z3.",
            },
            "participants": {"attacker_nature": "any-user", "victim_nature": "protocol-asset", "trust_role": "none"},
            "links": {
                "upstream_guard_preserved": True,
                "downstream_consumers": ["go_bridge::GoBridgeVault::releaseWithProof"],
                "victim_ne_mover": True,
            },
            "compiler_smt": {
                "engine": "bmc",
                "timeout_ms": 2000,
                "target_source": (
                    "contract SafeMonotonicTarget {\n"
                    "    uint64 public processedNonce;\n"
                    "    function processWithdraw(uint64 nonce) public {\n"
                    "        require(nonce > processedNonce);\n"
                    "        uint64 prev = processedNonce;\n"
                    "        processedNonce = nonce;\n"
                    "        assert(processedNonce > prev);\n"
                    "    }\n"
                    "}"
                ),
            },
        }
        neg_spec = self.write_claim_spec(neg_claim, "solc_smt_neg.json")
        neg_res = self.defensive.verify_claim(db, neg_spec, timeout=120)
        self.assertEqual(assert_verdict_schema(neg_res.data), "FALSIFIED")
        smt_neg = neg_res.data.get("smt_result") or {}
        self.assertTrue(smt_neg.get("available"), f"Expected solc SMT available: {smt_neg}")
        self.assertEqual(smt_neg.get("target_sat"), "UNSAT")
        assert_zero_weaponized_payloads(neg_res.stdout)


if __name__ == "__main__":
    import unittest

    unittest.main()
