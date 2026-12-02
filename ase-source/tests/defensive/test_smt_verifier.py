"""Tests for bounded Z3 SMT abstract state-transition verifier."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from defensive.models import AbstractModelSpec, ClaimSpec, CompilerSmtSpec, SchemaValidationError
from defensive.smt_verifier import Z3_AVAILABLE, _run_solc_snippet, verify_abstract_model, verify_compiler_smt


class SmtVerifierTests(unittest.TestCase):
    def test_z3_is_available_in_environment(self) -> None:
        self.assertTrue(Z3_AVAILABLE)

    def test_sat_target_vs_unsat_control_witness(self) -> None:
        model = AbstractModelSpec.from_dict(
            {
                "timeout_ms": 2000,
                "variables": {"assets": "Int", "shares": "Int", "amount": "Int"},
                "preconditions": ["assets >= 0", "shares == assets", "amount > 0"],
                "target_transition": ["assets_next == assets - amount", "shares_next == shares"],
                "control_transition": [
                    "assets_next == assets - amount",
                    "shares_next == shares - amount",
                ],
                "invariant": "assets_next == shares_next",
            }
        )
        res = verify_abstract_model(model)
        self.assertTrue(res.available)
        self.assertEqual(res.target_sat, "SAT")
        self.assertEqual(res.control_sat, "UNSAT")
        self.assertIn("amount", res.abstract_witness)
        self.assertGreater(res.abstract_witness["amount"], 0)

    def test_bitvec_and_modulo_formulas(self) -> None:
        model = AbstractModelSpec.from_dict(
            {
                "timeout_ms": 2000,
                "variables": {"x": "BitVec(64)", "nonce": "Int", "bit_idx": "Int"},
                "preconditions": ["nonce >= 0", "nonce <= 18446744073709551615"],
                "target_transition": ["bit_idx_next == nonce % 251", "x_next == (x & 255)"],
                "invariant": "And(bit_idx_next >= 0, bit_idx_next < 251, ULE(x_next, 255))",
            }
        )
        res = verify_abstract_model(model)
        self.assertEqual(res.target_sat, "UNSAT")

    def test_rejects_unsafe_ast_syntax(self) -> None:
        model = AbstractModelSpec.from_dict(
            {
                "timeout_ms": 1000,
                "variables": {"x": "Int"},
                "preconditions": ["__import__('os').system('id') == 0"],
                "target_transition": ["x_next == x"],
                "invariant": "x_next >= 0",
            }
        )
        res = verify_abstract_model(model)
        self.assertEqual(res.target_sat, "UNKNOWN")
        self.assertIn("parse error", res.details.lower())

    def test_all_declarative_claim_models_match_expected_sat_polarity(self) -> None:
        claim_files = sorted((ROOT / "defensive" / "claims").glob("*.json"))
        for cf in claim_files:
            spec = ClaimSpec.from_dict(json.loads(cf.read_text(encoding="utf-8")))
            if spec.abstract_model is None:
                continue
            with self.subTest(claim_id=spec.claim_id):
                res = verify_abstract_model(spec.abstract_model)
                self.assertTrue(res.available)
                if spec.expected_verdict == "PASS":
                    self.assertEqual(res.target_sat, "SAT")
                    self.assertEqual(res.control_sat, "UNSAT")
                elif spec.expected_verdict == "FALSIFIED":
                    self.assertEqual(res.target_sat, "UNSAT")

    def test_rejects_bool_timeout_and_handles_div_zero_and_z3_exceptions_gracefully(self) -> None:
        with self.assertRaises(SchemaValidationError):
            AbstractModelSpec.from_dict(
                {"timeout_ms": True, "variables": {"x": "Int"}, "invariant": "x >= 0"}
            )
        with self.assertRaises(SchemaValidationError):
            CompilerSmtSpec.from_dict(
                {"timeout_ms": True, "target_source": "contract C { function f() public pure { assert(true); } }"}
            )
        src_ok = "contract C { function f() public pure { assert(true); } }"
        bmc_default_spec = CompilerSmtSpec.from_dict({"target_source": src_ok})
        self.assertEqual(bmc_default_spec.timeout_ms, 2000)
        self.assertFalse(bmc_default_spec.timeout_explicit)
        self.assertEqual(CompilerSmtSpec.from_dict({"engine": "chc", "target_source": src_ok}).timeout_ms, 25000)
        self.assertEqual(CompilerSmtSpec.from_dict({"engine": "auto", "target_source": src_ok}).timeout_ms, 25000)
        explicit_chc_spec = CompilerSmtSpec.from_dict(
            {"engine": "chc", "timeout_ms": 1500, "target_source": src_ok}
        )
        self.assertEqual(explicit_chc_spec.timeout_ms, 1500)
        self.assertTrue(explicit_chc_spec.timeout_explicit)
        self.assertTrue(
            CompilerSmtSpec.from_dict({"engine": "bmc", "timeout_ms": 2000, "target_source": src_ok}).timeout_explicit
        )

        bad_formulas = [
            (["1 / 0 == 0"], {"x": "Int"}, "x >= 0"),
            (["1 // 0 == 0"], {"x": "Int"}, "x >= 0"),
            (["1 % 0 == 0"], {"x": "Int"}, "x >= 0"),
            (["1 << -1 == 0"], {"x": "Int"}, "x >= 0"),
            (["And(x)"], {"x": "Int"}, "x >= 0"),
            (["Not(x)"], {"x": "Int"}, "x >= 0"),
            (["If(x, 1, 2) == 1"], {"x": "Int"}, "x >= 0"),
            (["x_next == a + b"], {"a": "BitVec(8)", "b": "BitVec(16)", "x": "BitVec(8)"}, "x_next == 0"),
        ]
        for trans, vars_map, inv in bad_formulas:
            with self.subTest(trans=trans):
                model = AbstractModelSpec.from_dict(
                    {"variables": vars_map, "target_transition": trans, "invariant": inv}
                )
                res = verify_abstract_model(model)
                self.assertEqual(res.target_sat, "UNKNOWN")
                self.assertEqual(res.control_sat, "UNKNOWN")

        int_div_model = AbstractModelSpec.from_dict(
            {"variables": {"x": "Int"}, "target_transition": ["x_next == 1 / 2"], "invariant": "x_next == 0"}
        )
        self.assertEqual(verify_abstract_model(int_div_model).target_sat, "UNSAT")

    def test_z3_timeout_returns_unknown(self) -> None:
        model = AbstractModelSpec.from_dict(
            {
                "timeout_ms": 1,
                "variables": {"x": "Int", "y": "Int", "z": "Int"},
                "preconditions": ["x > 1", "y > 1", "z > 1"],
                "target_transition": [
                    "x_next == x",
                    "y_next == y",
                    "z_next == z",
                    "x_next * x_next * x_next + y_next * y_next * y_next == z_next * z_next * z_next",
                ],
                "invariant": "x_next == 0",
            }
        )
        res = verify_abstract_model(model)
        self.assertTrue(res.available)
        self.assertEqual(res.target_sat, "UNKNOWN")

    def test_solc_0830_bmc_and_chc_smtchecker_mode(self) -> None:
        target_src = """
        contract SkewCheck {
            function check(uint256 assets, uint256 shares, uint256 amount) public pure {
                require(assets == shares && amount > 0 && assets >= amount);
                uint256 assetsNext = assets - amount;
                uint256 sharesNext = shares;
                assert(assetsNext == sharesNext);
            }
        }
        """
        control_src = """
        contract ParityCheck {
            function check(uint256 assets, uint256 shares, uint256 amount) public pure {
                require(assets == shares && amount > 0 && assets >= amount);
                uint256 assetsNext = assets - amount;
                uint256 sharesNext = shares - amount;
                assert(assetsNext == sharesNext);
            }
        }
        """
        for engine in ("bmc", "chc"):
            with self.subTest(engine=engine):
                spec = CompilerSmtSpec.from_dict(
                    {
                        "engine": engine,
                        "timeout_ms": 2000,
                        "target_source": target_src,
                        "control_source": control_src,
                    }
                )
                res = verify_compiler_smt(spec)
                self.assertTrue(res.available)
                self.assertEqual(res.target_sat, "SAT")
                self.assertEqual(res.control_sat, "UNSAT")
                self.assertEqual(res.backend, f"solc_smtchecker_{engine}")
                self.assertGreater(len(res.abstract_witness), 0)

        missing_solc = CompilerSmtSpec.from_dict(
            {
                "engine": "bmc",
                "target_source": target_src,
                "solc_bin": "/nonexistent/bin/solc-0.8.30",
            }
        )
        res_missing = verify_compiler_smt(missing_solc)
        self.assertFalse(res_missing.available)
        self.assertEqual(res_missing.target_sat, "SKIPPED")

    def test_cross_backend_control_disagreement_returns_unknown(self) -> None:
        # z3_ast gives target_sat=SAT, control_sat=UNSAT;
        # compiler_smt gives target_sat=SAT, control_sat=SAT (control violates invariant!).
        model = AbstractModelSpec.from_dict(
            {
                "timeout_ms": 2000,
                "variables": {"x": "Int"},
                "preconditions": ["x > 0"],
                "target_transition": ["x_next == x - 1"],
                "control_transition": ["x_next == x + 1"],
                "invariant": "x_next > x",
                "compiler_smt": {
                    "engine": "bmc",
                    "timeout_ms": 3000,
                    "target_source": (
                        "contract T { function f(uint256 x) public pure { "
                        "require(x > 0); uint256 xNext = x - 1; assert(xNext > x); } }"
                    ),
                    "control_source": (
                        "contract C { function f(uint256 x) public pure { "
                        "require(x > 0); uint256 xNext = x; assert(xNext > x); } }"
                    ),
                },
            }
        )
        res = verify_abstract_model(model)
        self.assertTrue(res.available)
        self.assertEqual(res.target_sat, "SAT")
        self.assertEqual(res.control_sat, "UNKNOWN")
        self.assertIn("Cross-backend SMT control disagreement", res.details)
        self.assertIn("solc_smtchecker_bmc", res.backend)

    def test_defect4_loop_bug_bmc_never_returns_unsat(self) -> None:
        loop_bug_src = """
        contract LoopBug {
            function check(uint8 n) public pure {
                uint256 s = 0;
                for (uint8 i = 0; i < n; i++) {
                    s += 1;
                }
                assert(s < 10);
            }
        }
        """
        loop_safe_src = """
        contract LoopSafe {
            function check(uint8 n) public pure {
                require(n < 10);
                uint256 s = 0;
                for (uint8 i = 0; i < n; i++) {
                    s += 1;
                }
                assert(s < 10);
            }
        }
        """
        for eng in ("bmc", "auto", "chc"):
            with self.subTest(engine=eng):
                spec = CompilerSmtSpec.from_dict(
                    {
                        "engine": eng,
                        "timeout_ms": 25000,
                        "target_source": loop_bug_src,
                        "control_source": loop_safe_src,
                    }
                )
                res = verify_compiler_smt(spec)
                self.assertTrue(res.available)
                self.assertNotEqual(res.target_sat, "UNSAT")
                self.assertEqual(res.target_sat, "SAT")
                self.assertEqual(res.control_sat, "UNSAT")
                self.assertEqual(res.backend, "solc_smtchecker_chc")
                self.assertEqual(res.abstract_witness.get("n"), 10)
                self.assertEqual(res.abstract_witness.get("s"), 10)

        # Omitted timeout_ms on engine="bmc" escalated to CHC uses DEFAULT_CHC_TIMEOUT_MS (25000),
        # while explicit timeout_ms on engine="bmc" is preserved.
        escalated_default_spec = CompilerSmtSpec.from_dict(
            {
                "engine": "bmc",
                "target_source": loop_bug_src,
                "control_source": loop_safe_src,
            }
        )
        escalated_res = verify_compiler_smt(escalated_default_spec)
        self.assertTrue(escalated_res.available)
        self.assertEqual(escalated_res.target_sat, "SAT")
        self.assertEqual(escalated_res.control_sat, "UNSAT")
        self.assertEqual(escalated_res.backend, "solc_smtchecker_chc")
        self.assertIn("timeout=25000ms", escalated_res.details)
        self.assertIn("[loop construct escalated bmc->chc]", escalated_res.details)
        self.assertEqual(escalated_res.abstract_witness.get("n"), 10)
        self.assertEqual(escalated_res.abstract_witness.get("s"), 10)

        trivial_loop_src = """
        contract TrivialLoop {
            function check() public pure {
                uint256 s = 0;
                for (uint8 i = 0; i < 2; i++) {
                    s += 1;
                }
                assert(s == 2);
            }
        }
        """
        explicit_bmc_escalated_res = verify_compiler_smt(
            CompilerSmtSpec.from_dict(
                {"engine": "bmc", "timeout_ms": 2000, "target_source": trivial_loop_src}
            )
        )
        self.assertTrue(explicit_bmc_escalated_res.available)
        self.assertEqual(explicit_bmc_escalated_res.target_sat, "UNSAT")
        self.assertEqual(explicit_bmc_escalated_res.backend, "solc_smtchecker_chc")
        self.assertIn("timeout=2000ms", explicit_bmc_escalated_res.details)

        # Defense in depth: direct _run_solc_snippet with engine="bmc" on LoopBug must never emit UNSAT
        direct_sat, _, direct_msg = _run_solc_snippet(
            loop_bug_src,
            engine="bmc",
            timeout_ms=3000,
            solc_bin=Path("/root/.svm/0.8.30/solc-0.8.30"),
            context_label="test_loop_direct",
        )
        self.assertEqual(direct_sat, "UNKNOWN")
        self.assertIn("BMC bounded 1-iteration loop", direct_msg)

        # Comments mentioning `for (...)` must not trigger loop escalation on loop-free contracts
        comment_only_src = """
        contract LoopCommentOnly {
            // for (uint8 i = 0; i < n; i++) s += 1;
            function check(uint256 x) public pure {
                require(x > 0);
                assert(x >= 1);
            }
        }
        """
        c_res = verify_compiler_smt(
            CompilerSmtSpec.from_dict({"engine": "bmc", "timeout_ms": 2000, "target_source": comment_only_src})
        )
        self.assertEqual(c_res.target_sat, "UNSAT")
        self.assertEqual(c_res.backend, "solc_smtchecker_bmc")


if __name__ == "__main__":
    unittest.main()
