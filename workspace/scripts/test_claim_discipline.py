#!/usr/bin/env python3
"""Negative and positive controls for the claim-discipline lint and the five validity gates.

Run: python3 -m unittest scripts/test_claim_discipline.py -v
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import report_generator as rg  # noqa: E402
import audit_preflight as pf  # noqa: E402

GOOD_BOUNDARY = (
    "The proof does not establish profitability on mainnet, does not measure gas, "
    "and does not cover the owner-only setter path."
)
GOOD_LOSS = (
    "Depositors lose 1,250.00 USDC (1250000000 raw, 6 decimals) of withdrawable value "
    "per cycle when the rate is stale; the protocol absorbs the shortfall."
)


def good_report(**overrides):
    base = {
        "title": "Stale rate lets borrowers withdraw collateral early",
        "severity": "MEDIUM",
        "category": "Oracle Manipulation / Price Manipulation",
        "target": "0xabc",
        "impacts": ["Depositors lose withdrawable value"],
        "summary": "A stale rate lets a borrower withdraw collateral before the health check runs.",
        "root_cause": "The health check reads the cached rate at src/Vault.sol:42.",
        "vulnerability_details": "Step one: the cache is not refreshed. Step two: withdraw passes.",
        "impact_details": "Measured on the fork: 1 cycle, output.txt:12 shows 1250000000 raw USDC moved.",
        "mitigation": "Refresh the rate inside the health check.",
        "claim_boundary": GOOD_BOUNDARY,
        "loss_paragraph": GOOD_LOSS,
        "target_refs": ["src/Vault.sol:42"],
        "finding_ids": [1],
        "likely_objections": [
            {
                "objection": "design choice: the cache is intentional",
                "class": "design_choice",
                "measurement": "measured",
                "evidence_ref": "output.txt:12",
                "refutation": (
                    "The cache has no documented intent; src/Vault.sol:42 reads it without a freshness bound, "
                    "and the fork run at output.txt:12 moved 1250000000 raw USDC."
                ),
            },
            {
                "objection": "no impact: the window is short",
                "class": "no_impact",
                "measurement": "measured",
                "evidence_ref": "output.txt:20",
                "refutation": (
                    "Across 10 cycles in output.txt:20 the shortfall accumulates to 12500000000 raw USDC "
                    "(src/Vault.sol:42 has no bound), so the window is not short."
                ),
            },
        ],
    }
    base.update(overrides)
    return base


class LintRules(unittest.TestCase):
    def test_good_report_passes(self):
        errors, _ = rg.lint_report(good_report())
        self.assertEqual(errors, [])

    def test_title_over_128_fails(self):
        errors, _ = rg.lint_report(good_report(title="x" * 129))
        self.assertTrue(any("title is 129" in e for e in errors))

    def test_title_128_passes(self):
        errors, _ = rg.lint_report(good_report(title="x" * 128))
        self.assertFalse(any("title" in e for e in errors))

    def test_invalid_category_fails(self):
        errors, _ = rg.lint_report(good_report(category="Denial of Service"))
        self.assertTrue(any("not a valid category" in e for e in errors))

    def test_missing_category_fails(self):
        r = good_report()
        del r["category"]
        errors, _ = rg.lint_report(r)
        self.assertTrue(any("category is required" in e for e in errors))

    def test_actor_framing_in_prose_fails(self):
        for word in ("An attacker can withdraw", "the exploit works", "an adversary holds", "the victim loses"):
            errors, _ = rg.lint_report(good_report(summary=word + " shares."))
            self.assertTrue(any("actor framing" in e for e in errors), word)

    def test_actor_framing_inside_code_span_is_allowed(self):
        errors, _ = rg.lint_report(good_report(root_cause="The call is `exploit()` at src/A.sol:3."))
        self.assertFalse(any("actor framing" in e for e in errors))

    def test_exploitability_schema_key_is_exempt(self):
        errors, _ = rg.lint_report(good_report(exploitability=1))
        self.assertEqual(errors, [])

    def test_slop_patterns_fail(self):
        for text in ("Severity inputs: L=4", "give S = 4.1", "HIGH-adjacent", "chase a band", "not inflated",
                     "the plafon is 4", "(0.5·L + 0.5·I)"):
            errors, _ = rg.lint_report(good_report(summary=text))
            self.assertTrue(any("summary" in e for e in errors), text)

    def test_absolute_without_claim_check_fails(self):
        errors, _ = rg.lint_report(good_report(impact_details="The borrower can drain the pool."))
        self.assertTrue(any("'drain'" in e for e in errors))

    def test_absolute_with_measured_claim_check_passes(self):
        r = good_report(
            impact_details="The borrower can drain the pool.",
            claim_checks=[{"claim": "drain the pool", "measurement": "measured", "ref": "output.txt:9"}],
        )
        errors, _ = rg.lint_report(r)
        self.assertFalse(any("'drain'" in e for e in errors))

    def test_absolute_with_inferred_claim_check_still_fails(self):
        r = good_report(
            impact_details="The borrower can drain the pool.",
            claim_checks=[{"claim": "drain", "measurement": "inferred"}],
        )
        errors, _ = rg.lint_report(r)
        self.assertTrue(any("'drain'" in e for e in errors))

    def test_negated_absolute_is_allowed(self):
        errors, _ = rg.lint_report(good_report(impact_details="The borrower cannot drain the pool."))
        self.assertFalse(any("'drain'" in e for e in errors))

    def test_claim_boundary_required(self):
        r = good_report()
        del r["claim_boundary"]
        errors, _ = rg.lint_report(r)
        self.assertTrue(any("claim_boundary is required" in e for e in errors))

    def test_claim_boundary_needs_negative_boundary(self):
        errors, _ = rg.lint_report(good_report(claim_boundary="This is a long but purely positive statement about the proof."))
        self.assertTrue(any("negative boundary" in e for e in errors))

    def test_unit_warning_for_bare_token_amount(self):
        _, warnings = rg.lint_report(good_report(impact_details="The loss is 1250000000 USDC over the window."))
        self.assertTrue(any("raw/decimal marker" in w for w in warnings))

    def test_unit_marker_silences_warning(self):
        _, warnings = rg.lint_report(good_report(impact_details="The loss is 1250000000 USDC raw over the window."))
        self.assertFalse(any("raw/decimal marker" in w for w in warnings))

    def test_universal_quantifier_warning(self):
        _, warnings = rg.lint_report(good_report(impact_details="Every depositor is affected by the rate."))
        self.assertTrue(any("universal quantifier" in w for w in warnings))

    def test_universal_quantifier_with_measurement_no_warning(self):
        _, warnings = rg.lint_report(good_report(impact_details="Every depositor loses 1 USDC on the fork run."))
        self.assertFalse(any("universal quantifier" in w for w in warnings))

    def test_taxonomy_has_no_invalid_group_entries(self):
        self.assertEqual(rg.taxonomy_issues(), [])


class PreflightGates(unittest.TestCase):
    def setUp(self):
        self.scope = {"excluded_actor_classes": ["mev_searcher"], "excluded_categories": ["Centralization Risk"]}
        self.known = ["Permissionless rate refresh is a known issue in the audit notes"]

    def test_good_report_passes_all_gates_with_inputs(self):
        r = good_report(actor={"class": "third_party"}, impact_type=["value_loss"], dedup={"queries": ["a", "b"]})
        result = pf.run_checks(r, self.scope, self.known, root=None)
        verdicts = {g["gate"]: g["verdict"] for g in result["gates"]}
        self.assertEqual(verdicts["0-LINT"], "PASS")
        self.assertEqual(verdicts["1-SCOPE"], "PASS")
        self.assertEqual(verdicts["3-BAND"], "PASS")
        self.assertEqual(verdicts["5-PRE-MORTEM"], "PASS")
        self.assertEqual(verdicts["2-DESIGN-INTENT"], "UNRESOLVED")  # no target root supplied

    def test_scope_excluded_actor_blocks(self):
        g = pf.gate_scope(good_report(actor={"class": "mev_searcher"}), self.scope)
        self.assertEqual(g["verdict"], "BLOCK")

    def test_scope_missing_inputs_unresolved(self):
        self.assertEqual(pf.gate_scope(good_report(actor={"class": "third_party"}), None)["verdict"], "UNRESOLVED")
        self.assertEqual(pf.gate_scope(good_report(), self.scope)["verdict"], "UNRESOLVED")

    def test_third_party_is_not_auto_discarded(self):
        g = pf.gate_scope(good_report(actor={"class": "third_party"}), {"excluded_actor_classes": ["mev_searcher"]})
        self.assertEqual(g["verdict"], "PASS")

    def test_design_intent_comment_blocks_without_refutation(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "src"))
            with open(os.path.join(root, "src", "Vault.sol"), "w") as fh:
                fh.write("contract V {\n  // rate is cached by design\n  function f() {}\n}\n")
            g = pf.gate_design_intent(good_report(target_refs=["src/Vault.sol:2"]), root)
            self.assertEqual(g["verdict"], "BLOCK")
            ok = pf.gate_design_intent(
                good_report(target_refs=["src/Vault.sol:2"], design_intent_refutation={
                    "measurement": "measured", "command": "forge test", "evidence_ref": "output.txt:1"}),
                root,
            )
            self.assertEqual(ok["verdict"], "PASS")

    def test_target_ref_beyond_file_end_is_unresolved(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "src"))
            with open(os.path.join(root, "src", "Vault.sol"), "w") as fh:
                fh.write("contract V {}\n")
            g = pf.gate_design_intent(good_report(), root)
            self.assertEqual(g["verdict"], "UNRESOLVED")

    def test_design_intent_clean_tree_passes(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "src"))
            with open(os.path.join(root, "src", "Vault.sol"), "w") as fh:
                fh.write("contract V {\n  function f() {}\n}\n")
            self.assertEqual(pf.gate_design_intent(good_report(target_refs=["src/Vault.sol:2"]), root)["verdict"], "PASS")

    def test_fork_lineage_presumes_informative(self):
        g = pf.gate_design_intent(good_report(fork_lineage="Compound v2 cToken accrual"), None)
        self.assertEqual(g["verdict"], "SUGGEST_INFORMATIVE")

    def test_band_missing_loss_paragraph_blocks(self):
        r = good_report()
        del r["loss_paragraph"]
        self.assertEqual(pf.gate_band(r)["verdict"], "BLOCK")

    def test_band_without_token_units_blocks(self):
        g = pf.gate_band(good_report(loss_paragraph="Depositors lose some value in the window."))
        self.assertEqual(g["verdict"], "BLOCK")

    def test_band_delay_only_suggests_informative(self):
        g = pf.gate_band(good_report(
            loss_paragraph="Depositors lose 3 cycles of yield (1250000000 raw USDC) to the delay.",
            impact_type=["delay"],
        ))
        self.assertEqual(g["verdict"], "SUGGEST_INFORMATIVE")

    def test_dedup_known_issue_overlap_blocks(self):
        known = ["Stale rate refresh lets borrowers withdraw collateral early in the vault"]
        g = pf.gate_dedup(good_report(), known)
        self.assertEqual(g["verdict"], "BLOCK")

    def test_dedup_famous_class_presumed_known(self):
        g = pf.gate_dedup(good_report(title="First depositor inflation attack on shares", finding_ids=[2]), [])
        self.assertEqual(g["verdict"], "SUGGEST_INFORMATIVE")

    def test_dedup_missing_corpus_unresolved(self):
        r = good_report()
        del r["finding_ids"]
        self.assertEqual(pf.gate_dedup(r, [])["verdict"], "UNRESOLVED")

    def test_premortem_needs_two_objections(self):
        r = good_report(likely_objections=good_report()["likely_objections"][:1])
        self.assertEqual(pf.gate_premortem(r)["verdict"], "BLOCK")

    def test_premortem_unmeasured_refutation_blocks(self):
        objs = good_report()["likely_objections"]
        objs[1]["measurement"] = "inferred"
        self.assertEqual(pf.gate_premortem(good_report(likely_objections=objs))["verdict"], "BLOCK")

    def test_premortem_triage_without_code_ref_blocks(self):
        objs = good_report()["likely_objections"]
        objs[0]["refutation"] = (
            "This is not a design choice because the window was never documented anywhere in the repository "
            "and the measured output is large enough to matter."
        )
        self.assertEqual(pf.gate_premortem(good_report(likely_objections=objs))["verdict"], "BLOCK")

    def test_premortem_no_triage_objection_blocks(self):
        objs = good_report()["likely_objections"]
        objs[0]["class"] = "other"
        objs[1]["class"] = "other"
        self.assertEqual(pf.gate_premortem(good_report(likely_objections=objs))["verdict"], "BLOCK")

    def test_overall_verdict_is_worst_gate(self):
        result = pf.run_checks(good_report(actor={"class": "mev_searcher"}), self.scope, self.known, None)
        self.assertEqual(result["verdict"], "BLOCK")

    def test_refutation_record_requires_measurement(self):
        rec = {"claim": "x", "verdict": "refuted", "measurement": "inferred", "command": "forge test",
               "output_ref": "o.txt:1", "result_summary": "0 USDC raw"}
        self.assertTrue(any("measured" in e for e in pf.validate_refutation(rec)))
        rec["measurement"] = "measured"
        self.assertEqual(pf.validate_refutation(rec), [])
        rec["command"] = ""
        self.assertTrue(pf.validate_refutation(rec))


if __name__ == "__main__":
    unittest.main()
