"""The audit discipline engine.

The rules that force maximal, evidence-bound effort live here, as code, so an
agent cannot satisfy them by writing prose. Everything is checked against
recorded artefacts: a finding only becomes reportable when the machine can
confirm that the agent looked for the mitigation, pinned the deployed code,
checked the known issues, verified every precondition and measured the impact
ceiling.

Six mechanisms:

1. ``reportability`` - a per finding assessment record. It is the machine form
   of "why must they accept this, and what stops it from being accepted".
2. ``allowed_band`` - the record caps the severity band a finding may claim.
   An unverified precondition or an unmeasured impact ceiling caps the band,
   so a finding cannot sit at MEDIUM while the gap that decides it is open.
3. ``unfounded_claims`` - probability and percentage language in the ledger
   prose or in the report is rejected unless the assessment names the basis
   of that number. A fabricated "40 to 50 percent" cannot survive a close.
4. ``duplicate_objections`` - a review round that clones an earlier objection
   with a suffixed id is reported as gaming, not as coverage.
5. ``poc_review`` - a finding that relies on a runtime test has to record how
   that test could fail or pass falsely, what it would show without the bug,
   which assertion checks which claim, and which original evidence a triage
   reviewer can reopen. A passing command is not, by itself, evidence.
6. ``overclaimed_claims`` - absolute impact language ("drain", "all funds",
   "unlimited") is rejected unless a measured or demonstrated claim check
   supports it. A test that demonstrates stale data does not prove a drained
   market, and the ledger may not say that it does.

The module is deliberately free of project imports so that it can be unit
tested on its own. The caller passes the two things it cannot know: how to
validate a source reference against the target tree, and the inventory of
known identifiers.
"""

from __future__ import annotations

import json
import re

# The severity bands, weakest first. The index is the ordering used for caps.
BANDS = ("INFORMATIONAL", "LOW", "MEDIUM", "HIGH", "CRITICAL")

# The kinds of compensation path an agent has to look for before it may claim
# an impact. A mitigation that is not on this list is still allowed, under
# "other", but it has to be named and evidenced.
MITIGATION_KINDS = (
    "admin_setter",
    "emergency_path",
    "pause_or_guard",
    "cap_or_limit",
    "keeper_or_bot",
    "permissionless_cancel",
    "protocol_guard",
    "shared_state_side_effect",
    "deprecated_scope",
    "other",
)

# How a precondition was established.
PRECONDITION_STATUSES = ("verified", "unverified", "not_applicable", "refuted")

# How the impact ceiling was established.
IMPACT_METHODS = ("measured", "estimated", "unknown")

# How the severity band itself was justified.
SEVERITY_BASES = ("measured", "bounded_argument")

# How the proof was actually run. A profile that was never executed is not a
# proof, and a profile that does not apply has to say why.
POC_REVIEW_STATUSES = ("executed", "not_run", "not_applicable")

# The ways a test can fail to be evidence. The first two are mandatory: a test
# against a mock is not a test against the target, and an assertion that cannot
# fail is not an assertion.
POC_FAILURE_MODES = (
    "compile_or_import",
    "environment_or_fork",
    "test_did_not_run",
    "wrong_target_or_mock",
    "tautological_or_weak_assertion",
    "nondeterminism_or_flakiness",
    "unrelated_failure",
    "fixed_code_would_also_pass",
)
POC_CORE_FAILURE_MODES = ("wrong_target_or_mock", "tautological_or_weak_assertion")
POC_EXECUTION_RISK_MODES = ("compile_or_import", "environment_or_fork", "test_did_not_run")
POC_FAILURE_STATUSES = ("mitigated", "accepted_risk", "observed")

# How a control shows that the test is sensitive to the defect rather than to
# the fixture.
POC_NEGATIVE_CONTROL_KINDS = ("fixed_code", "control_contract", "pre_state", "differential", "mutation")

# How strongly a claim was established by the proof.
CLAIM_MEASUREMENTS = ("measured", "demonstrated", "bounded", "inferred")

# The original evidence a triage reviewer can reopen. A report summary is not
# one of these.
TRIAGE_EVIDENCE_KINDS = ("onchain_read", "source_ref", "test_log", "command_output", "program_rule", "artifact")

# Where the proof came from. A reused proof has to say what was adapted.
POC_PROVENANCE_ORIGINS = ("authored", "adapted", "reused")

# Absolute impact words. A proof that shows a stale price does not prove that
# funds were drained, so the prose may only use these words when a measured or
# demonstrated claim check supports them.
ABSOLUTE_IMPACT_PATTERNS = (
    re.compile(r"\b(?:drain|drains|drained|draining)\b", re.IGNORECASE),
    re.compile(r"\b(?:steal|steals|stolen|stealing)\b", re.IGNORECASE),
    re.compile(r"\b(?:all|entire|whole)\s+(?:funds?|balance|supply|reserves?)\b", re.IGNORECASE),
    re.compile(r"\b(?:unlimited|arbitrary|any)\s+(?:amount|funds?|tokens?)\b", re.IGNORECASE),
    re.compile(r"\b(?:permanent(?:ly)?|irreversible)\s+(?:loss|lock|freeze|disable)\b", re.IGNORECASE),
    re.compile(r"\b(?:insolvent|insolvency)\b", re.IGNORECASE),
    re.compile(r"\b(?:guaranteed|guarantee)\b", re.IGNORECASE),
)

# A sentence that says what the proof does not claim is not an overclaim.
NEGATION_PATTERN = re.compile(
    r"\b(?:not|no|never|cannot|can't|does not|doesn't|without|tidak|bukan|belum)\b",
    re.IGNORECASE,
)

# The band a finding may keep when the precondition is still open, or when the
# impact ceiling was never measured.
OPEN_GAP_BAND = "LOW"

# Language that asserts a probability without a basis. These are the shapes
# that show up in a triage answer: "a 40 to 50 percent chance", "most likely
# to be accepted", "the probability of a payout".
PROBABILITY_PATTERNS = (
    re.compile(r"\b\d{1,3}\s*(?:-|–|—|to)\s*\d{1,3}\s*(?:%|percent)", re.IGNORECASE),
    re.compile(r"\b\d{1,3}\s*(?:%|percent)\s+(?:chance|probability|likely)", re.IGNORECASE),
    re.compile(r"\b(?:chance|probability|probabilitas|peluang)\b[^.\n]{0,60}?\b\d{1,3}\s*(?:%|percent)", re.IGNORECASE),
    re.compile(r"\b(?:most|very|fairly|quite)\s+likely\b", re.IGNORECASE),
    re.compile(r"\b(?:likely|unlikely)\s+to\s+be\s+(?:accepted|paid|rejected)", re.IGNORECASE),
    re.compile(r"\b(?:probably|probablemente)\b", re.IGNORECASE),
    re.compile(r"\bkemungkinan\s+besar\b", re.IGNORECASE),
    re.compile(r"\b(?:will|should)\s+(?:likely|probably)\b", re.IGNORECASE),
    re.compile(r"\b\d{1,3}\s*(?:%|percent)\s+(?:of\s+the\s+time|likely)", re.IGNORECASE),
)

# The text fields of a finding that carry claims a reviewer will read.
CLAIM_FIELDS = ("summary", "effect", "impact_chain", "rationale", "falsifying_experiment")

# The narrative fields where an absolute impact claim is an assertion about
# the finding, not a quotation of target code. Evidence entries are excluded:
# a source line named `drain()` is not an overclaim.
OVERCLAIM_FIELDS = ("title", "summary", "effect", "impact_chain", "rationale")


def band_index(band: str) -> int:
    """The ordering index of a band, or -1 when the band is unknown."""
    try:
        return BANDS.index(str(band).strip().upper())
    except ValueError:
        return -1


def band_at_least(band: str, floor: str) -> bool:
    """Whether a band is at or above a floor."""
    left = band_index(band)
    right = band_index(floor)
    if left < 0 or right < 0:
        return False
    return left >= right


def _text(value) -> str:
    return value if isinstance(value, str) else ""


def _non_empty_strings(value, minimum: int = 1) -> bool:
    if not isinstance(value, list) or len(value) < minimum:
        return False
    return all(isinstance(item, str) and item.strip() for item in value)


def _substantive(value, minimum: int) -> bool:
    return isinstance(value, str) and len(value.strip()) >= minimum


def validate_reportability(payload, ref_validator=None) -> list:
    """Validate one discipline assessment record.

    ``ref_validator`` is called with every source reference; it returns True
    when the reference resolves inside the target tree. Without it the
    references are only checked for shape.
    """
    errors: list = []
    if not isinstance(payload, dict):
        return ["the discipline assessment must be an object"]
    if not _substantive(payload.get("path_id"), 3):
        errors.append("the discipline assessment needs the path_id it assesses")
    if not _substantive(payload.get("assessed_by"), 3):
        errors.append("the discipline assessment needs the assessed_by role")

    errors.extend(_validate_mitigations(payload.get("mitigations"), ref_validator))
    errors.extend(_validate_deployed_evidence(payload.get("deployed_evidence")))
    errors.extend(_validate_known_issue_check(payload.get("known_issue_check")))
    errors.extend(_validate_preconditions(payload.get("preconditions")))
    errors.extend(_validate_coverage_gaps(payload.get("coverage_gaps")))
    errors.extend(_validate_impact_ceiling(payload.get("impact_ceiling")))
    errors.extend(_validate_triage_assessment(payload.get("triage_assessment")))
    if payload.get("poc_review") is not None:
        errors.extend(_validate_poc_review(payload.get("poc_review")))
    return errors


def _validate_mitigations(value, ref_validator) -> list:
    """The compensation paths that were searched for."""
    errors: list = []
    if not isinstance(value, list) or not value:
        return ["mitigations must list the compensation paths that were searched for"]
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            errors.append(f"mitigations[{index}] must be an object")
            continue
        if item.get("kind") not in MITIGATION_KINDS:
            errors.append(f"mitigations[{index}].kind must be one of {', '.join(MITIGATION_KINDS)}")
        if not _substantive(item.get("surface"), 8):
            errors.append(f"mitigations[{index}].surface must name the mitigation surface")
        if not _substantive(item.get("effect"), 20):
            errors.append(f"mitigations[{index}].effect must state what the mitigation does")
        refs = item.get("source_refs")
        if not _non_empty_strings(refs):
            errors.append(f"mitigations[{index}].source_refs must cite the code of the mitigation")
            continue
        if ref_validator is not None:
            for reference in refs:
                if not ref_validator(reference):
                    errors.append(f"mitigations[{index}].source_refs does not resolve in the target: {reference}")
    return errors


def _validate_deployed_evidence(value) -> list:
    """The evidence that the analysed code is the code that runs."""
    errors: list = []
    if not isinstance(value, dict):
        return ["deployed_evidence must record how the analysed code was tied to the deployed code"]
    if value.get("verified") is not True:
        errors.append("deployed_evidence.verified must be true")
    if not _non_empty_strings(value.get("chain_refs")):
        errors.append("deployed_evidence.chain_refs must cite the chain or archive reads that confirm the deployed code")
    if not (value.get("package_id") or value.get("commit") or _substantive(value.get("note"), 20)):
        errors.append("deployed_evidence needs the package id, the commit or a note that ties the source to the deployment")
    return errors


def _validate_known_issue_check(value) -> list:
    """The check against the issues the program already knows about."""
    errors: list = []
    if not isinstance(value, dict):
        return ["known_issue_check must record the check against the known issues of the program"]
    reports = value.get("program_reports")
    artifacts = value.get("artifacts_searched")
    if not (isinstance(reports, list) and reports) and not _non_empty_strings(artifacts):
        errors.append("known_issue_check needs program_reports or artifacts_searched")
    for index, item in enumerate(reports or []):
        if not isinstance(item, dict):
            errors.append(f"known_issue_check.program_reports[{index}] must be an object")
            continue
        if not _substantive(item.get("id"), 2):
            errors.append(f"known_issue_check.program_reports[{index}].id is required")
        if not _substantive(item.get("verdict"), 10):
            errors.append(f"known_issue_check.program_reports[{index}].verdict must state why the known issue does not apply")
        if not _substantive(item.get("source"), 4):
            errors.append(f"known_issue_check.program_reports[{index}].source is required")
    if isinstance(artifacts, list):
        for index, item in enumerate(artifacts):
            if not isinstance(item, str) or not item.strip():
                errors.append(f"known_issue_check.artifacts_searched[{index}] must name the artefact")
    return errors


def _validate_preconditions(value) -> list:
    """The preconditions of the finding and whether they were established."""
    errors: list = []
    if not isinstance(value, list) or not value:
        return ["preconditions must list the preconditions of the finding"]
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            errors.append(f"preconditions[{index}] must be an object")
            continue
        if not _substantive(item.get("id"), 4):
            errors.append(f"preconditions[{index}].id must name the precondition")
        if item.get("status") not in PRECONDITION_STATUSES:
            errors.append(f"preconditions[{index}].status must be one of {', '.join(PRECONDITION_STATUSES)}")
        if item.get("status") == "verified" and not _non_empty_strings(item.get("evidence_refs")):
            errors.append(f"preconditions[{index}] is verified without the evidence that verifies it")
        if not _substantive(item.get("note"), 15):
            errors.append(f"preconditions[{index}].note must state what was checked")
    return errors


def _validate_coverage_gaps(value) -> list:
    """The parts of the finding that were not covered, and how they bound it."""
    errors: list = []
    if value is None:
        return errors
    if not isinstance(value, list):
        return ["coverage_gaps must be an array"]
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            errors.append(f"coverage_gaps[{index}] must be an object")
            continue
        if not _substantive(item.get("id"), 6):
            errors.append(f"coverage_gaps[{index}].id must name the gap")
        if not _substantive(item.get("impact_bound"), 20):
            errors.append(f"coverage_gaps[{index}].impact_bound must state how the gap bounds the impact")
        if not _non_empty_strings(item.get("source_refs")):
            errors.append(f"coverage_gaps[{index}].source_refs must cite the evidence of the gap")
    return errors


def _validate_impact_ceiling(value) -> list:
    """The measured ceiling of the impact."""
    errors: list = []
    if not isinstance(value, dict):
        return ["impact_ceiling must record how far the impact reaches"]
    method = value.get("method")
    if method not in IMPACT_METHODS:
        errors.append(f"impact_ceiling.method must be one of {', '.join(IMPACT_METHODS)}")
    if method == "measured":
        if not isinstance(value.get("value"), (int, float)) or isinstance(value.get("value"), bool):
            errors.append("impact_ceiling.value must be the measured number")
        if not _substantive(value.get("unit"), 2):
            errors.append("impact_ceiling.unit is required for a measured ceiling")
        if not _substantive(value.get("basis"), 15):
            errors.append("impact_ceiling.basis must state how the ceiling was measured")
        if not _non_empty_strings(value.get("source_refs")):
            errors.append("impact_ceiling.source_refs must cite the measurement")
    return errors


def _validate_triage_assessment(value) -> list:
    """The answer to "why must they accept this"."""
    errors: list = []
    if not isinstance(value, dict):
        return ["triage_assessment must answer why the finding has to be accepted"]
    acceptance = value.get("for_acceptance")
    if not isinstance(acceptance, list) or not acceptance:
        errors.append("triage_assessment.for_acceptance must hold the argument that the finding has to be accepted")
    for index, item in enumerate(acceptance or []):
        if not isinstance(item, dict):
            errors.append(f"triage_assessment.for_acceptance[{index}] must be an object")
            continue
        if not _substantive(item.get("question"), 8):
            errors.append(f"triage_assessment.for_acceptance[{index}].question must name the question")
        if not _substantive(item.get("answer"), 20):
            errors.append(f"triage_assessment.for_acceptance[{index}].answer must answer it with substance")
        if not _non_empty_strings(item.get("evidence_refs")):
            errors.append(f"triage_assessment.for_acceptance[{index}].evidence_refs must cite the evidence")
    counter = value.get("counter_arguments")
    if counter is not None and not isinstance(counter, list):
        errors.append("triage_assessment.counter_arguments must be an array")
    for index, item in enumerate(counter or []):
        if not isinstance(item, dict):
            errors.append(f"triage_assessment.counter_arguments[{index}] must be an object")
            continue
        if not _substantive(item.get("argument"), 8):
            errors.append(f"triage_assessment.counter_arguments[{index}].argument must state the counter argument")
        if not _substantive(item.get("response"), 20):
            errors.append(f"triage_assessment.counter_arguments[{index}].response must answer it")
        if not _non_empty_strings(item.get("evidence_refs")):
            errors.append(f"triage_assessment.counter_arguments[{index}].evidence_refs must cite the evidence")
    if value.get("severity_basis") not in SEVERITY_BASES:
        errors.append(f"triage_assessment.severity_basis must be one of {', '.join(SEVERITY_BASES)}")
    return errors


def _validate_poc_review(value) -> list:
    """Validate the review that makes a passing test into evidence.

    The check is deliberately about the questions a triage reviewer asks, not
    about prose quality: what could make this test fail or pass for the wrong
    reason, what would the same test show without the defect, which assertion
    checks which claim, and what can the reviewer reopen without trusting the
    author's summary.
    """
    errors: list = []
    if not isinstance(value, dict):
        return ["poc_review must record how the proof was executed and what it does not prove"]

    status = value.get("status")
    if status not in POC_REVIEW_STATUSES:
        errors.append(f"poc_review.status must be one of {', '.join(POC_REVIEW_STATUSES)}")
        return errors

    if status == "not_applicable":
        if not _substantive(value.get("reason"), 20):
            errors.append("poc_review.reason must state why no runnable proof applies")
        return errors

    if status == "not_run":
        if not _substantive(value.get("reason"), 20):
            errors.append("poc_review.reason must state why the proof was not run")
        if not _substantive(value.get("claim_boundary"), 20):
            errors.append("poc_review.claim_boundary must state what the unexecuted proof does not establish")
        return errors

    test_ids = value.get("test_ids")
    if not _non_empty_strings(test_ids):
        errors.append("poc_review.test_ids must identify the recorded tests")
    test_refs = value.get("test_refs")
    if not _non_empty_strings(test_refs):
        errors.append("poc_review.test_refs must cite the actual test source")
    for reference in test_refs or []:
        if isinstance(reference, str) and reference.strip() and not re.search(r":\d+(?:-\d+)?$", reference):
            errors.append(f"poc_review.test_refs must be file:line references, not {reference!r}")

    provenance = value.get("provenance")
    if not isinstance(provenance, dict):
        errors.append("poc_review.provenance must record whether the proof was authored for this target")
    else:
        origin = provenance.get("origin")
        if origin not in POC_PROVENANCE_ORIGINS:
            errors.append(f"poc_review.provenance.origin must be one of {', '.join(POC_PROVENANCE_ORIGINS)}")
        if not _non_empty_strings(provenance.get("target_refs")):
            errors.append("poc_review.provenance.target_refs must cite the target code the proof exercises")
        if not _substantive(provenance.get("snapshot"), 4):
            errors.append("poc_review.provenance.snapshot must pin the commit, block, package or build the proof ran against")
        if origin in ("adapted", "reused"):
            if not _substantive(provenance.get("reused_from"), 4):
                errors.append("poc_review.provenance.reused_from must name the source of the adapted proof")
            if not _substantive(provenance.get("adaptation"), 20):
                errors.append("poc_review.provenance.adaptation must state what was changed to fit this target")

    execution = value.get("execution")
    if not isinstance(execution, dict):
        errors.append("poc_review.execution must record the actual run")
    else:
        if not _non_empty_strings(execution.get("command")):
            errors.append("poc_review.execution.command must be the executed argv")
        else:
            joined = " ".join(str(item) for item in execution.get("command"))
            if re.search(r"\bforge\b", joined) and re.search(r"\btest\b", joined) and not re.search(r"-vvvv", joined):
                errors.append(
                    "poc_review.execution.command must run Foundry at -vvvv (full execution trace); "
                    "-vv/-vvv hides the call path and the state writes"
                )
        exit_code = execution.get("exit_code")
        if not isinstance(exit_code, int) or isinstance(exit_code, bool) or exit_code != 0:
            errors.append("poc_review.execution.exit_code must be 0 for a proof that is presented as passing")
        tests_run = execution.get("tests_run")
        tests_passed = execution.get("tests_passed")
        if not isinstance(tests_run, int) or isinstance(tests_run, bool) or tests_run < 1:
            errors.append("poc_review.execution.tests_run must be the observed count of tests that ran")
        if not isinstance(tests_passed, int) or isinstance(tests_passed, bool) or tests_passed < 1:
            errors.append("poc_review.execution.tests_passed must be the observed count of tests that passed")
        elif isinstance(tests_run, int) and not isinstance(tests_run, bool) and tests_passed > tests_run:
            errors.append("poc_review.execution.tests_passed cannot exceed tests_run")
        if not _substantive(execution.get("log_ref"), 4):
            errors.append("poc_review.execution.log_ref must cite the raw execution log")

    negative = value.get("negative_control")
    if not isinstance(negative, dict):
        errors.append("poc_review.negative_control must record what the proof would show without the defect")
    else:
        if negative.get("kind") not in POC_NEGATIVE_CONTROL_KINDS:
            errors.append(f"poc_review.negative_control.kind must be one of {', '.join(POC_NEGATIVE_CONTROL_KINDS)}")
        for field, minimum in (
            ("description", 20),
            ("expected_without_bug", 20),
            ("observed_with_bug", 20),
        ):
            if not _substantive(negative.get(field), minimum):
                errors.append(f"poc_review.negative_control.{field} is not substantive")
        if not _non_empty_strings(negative.get("evidence_refs")):
            errors.append("poc_review.negative_control.evidence_refs must cite the control observation")

    failure_modes = value.get("failure_modes")
    seen_modes = []
    if not isinstance(failure_modes, list):
        errors.append("poc_review.failure_modes must consider at least three ways the test could fail or pass falsely")
    else:
        if len(failure_modes) < 3:
            errors.append("poc_review.failure_modes must consider at least three ways the test could fail or pass falsely")
        for index, item in enumerate(failure_modes):
            if not isinstance(item, dict):
                errors.append(f"poc_review.failure_modes[{index}] must be an object")
                continue
            mode = item.get("mode")
            if mode not in POC_FAILURE_MODES:
                errors.append(f"poc_review.failure_modes[{index}].mode must be one of {', '.join(POC_FAILURE_MODES)}")
            else:
                seen_modes.append(mode)
            if item.get("status") not in POC_FAILURE_STATUSES:
                errors.append(f"poc_review.failure_modes[{index}].status must be one of {', '.join(POC_FAILURE_STATUSES)}")
            if not _substantive(item.get("assessment"), 15):
                errors.append(f"poc_review.failure_modes[{index}].assessment must state how it was checked")
            if not _non_empty_strings(item.get("evidence_refs")):
                errors.append(f"poc_review.failure_modes[{index}].evidence_refs must cite the check")
            if item.get("status") == "accepted_risk" and not _substantive(item.get("residual_risk"), 15):
                errors.append(f"poc_review.failure_modes[{index}].residual_risk must state the risk that remains")
        missing_modes = [mode for mode in POC_CORE_FAILURE_MODES if mode not in seen_modes]
        if missing_modes:
            errors.append("poc_review.failure_modes must cover " + ", ".join(missing_modes))
        if not set(POC_EXECUTION_RISK_MODES).intersection(seen_modes):
            errors.append(
                "poc_review.failure_modes must consider at least one execution risk: "
                + ", ".join(POC_EXECUTION_RISK_MODES)
            )
        if len(set(seen_modes)) < 3:
            errors.append("poc_review.failure_modes must cover at least three distinct failure modes")

    claim_checks = value.get("claim_checks")
    if not isinstance(claim_checks, list) or len(claim_checks) < 2:
        errors.append("poc_review.claim_checks must check at least the root-cause claim and the impact claim")
    else:
        for index, item in enumerate(claim_checks):
            if not isinstance(item, dict):
                errors.append(f"poc_review.claim_checks[{index}] must be an object")
                continue
            if not _substantive(item.get("claim"), 10):
                errors.append(f"poc_review.claim_checks[{index}].claim must state the claim")
            if not _substantive(item.get("test_id"), 1):
                errors.append(f"poc_review.claim_checks[{index}].test_id must name the test that checks it")
            if not _substantive(item.get("assertion"), 8):
                errors.append(f"poc_review.claim_checks[{index}].assertion must quote the assertion that decides it")
            if not _substantive(item.get("assertion_ref"), 4):
                errors.append(f"poc_review.claim_checks[{index}].assertion_ref must cite the assertion line")
            if item.get("measurement") not in CLAIM_MEASUREMENTS:
                errors.append(f"poc_review.claim_checks[{index}].measurement must be one of {', '.join(CLAIM_MEASUREMENTS)}")
            if not _substantive(item.get("observed"), 10):
                errors.append(f"poc_review.claim_checks[{index}].observed must state the observed result")
            if not _non_empty_strings(item.get("evidence_refs")):
                errors.append(f"poc_review.claim_checks[{index}].evidence_refs must cite the observation")
        if not any(
            isinstance(item, dict) and item.get("measurement") in ("measured", "demonstrated")
            for item in claim_checks
        ):
            errors.append(
                "poc_review.claim_checks must record at least one measured or demonstrated claim, not only a bounded or inferred one"
            )

    triage = value.get("triage")
    if not isinstance(triage, dict):
        errors.append("poc_review.triage must answer what a reviewer will ask before accepting it")
    else:
        primary = triage.get("primary_evidence")
        if not isinstance(primary, list) or len(primary) < 2:
            errors.append("poc_review.triage.primary_evidence must list at least two pieces of original evidence")
        else:
            kinds = []
            for index, item in enumerate(primary):
                if not isinstance(item, dict):
                    errors.append(f"poc_review.triage.primary_evidence[{index}] must be an object")
                    continue
                if item.get("kind") not in TRIAGE_EVIDENCE_KINDS:
                    errors.append(
                        f"poc_review.triage.primary_evidence[{index}].kind must be one of {', '.join(TRIAGE_EVIDENCE_KINDS)}"
                    )
                else:
                    kinds.append(item["kind"])
                if not _substantive(item.get("ref"), 4):
                    errors.append(f"poc_review.triage.primary_evidence[{index}].ref must cite the evidence")
                if not _substantive(item.get("supports"), 10):
                    errors.append(f"poc_review.triage.primary_evidence[{index}].supports must state the claim it supports")
            if not set(kinds).intersection({"onchain_read", "source_ref", "artifact"}):
                errors.append(
                    "poc_review.triage.primary_evidence must include an original target, on-chain or artifact reference"
                )
            if not set(kinds).intersection({"test_log", "command_output"}):
                errors.append(
                    "poc_review.triage.primary_evidence must include the actual execution log or command output"
                )
        if not _substantive(triage.get("claim_boundary"), 30):
            errors.append("poc_review.triage.claim_boundary must state what the proof does not establish")
        objections = triage.get("likely_objections")
        if not isinstance(objections, list) or len(objections) < 2:
            errors.append("poc_review.triage.likely_objections must pre-answer at least two reviewer objections")
        else:
            for index, item in enumerate(objections):
                if not isinstance(item, dict):
                    errors.append(f"poc_review.triage.likely_objections[{index}] must be an object")
                    continue
                if not _substantive(item.get("objection"), 10):
                    errors.append(f"poc_review.triage.likely_objections[{index}].objection must state the objection")
                if not _substantive(item.get("response"), 20):
                    errors.append(f"poc_review.triage.likely_objections[{index}].response must answer it")
                if not _non_empty_strings(item.get("evidence_refs")):
                    errors.append(f"poc_review.triage.likely_objections[{index}].evidence_refs must cite the answer")

    return errors


def allowed_band(payload, path: dict, require_poc_review: bool = False) -> tuple:
    """The band a finding may keep, and the reason it may not go higher.

    The assessment caps the finding. An open precondition, an unmeasured
    impact ceiling or a missing triage answer holds the finding down, no
    matter what the finding claims for itself.
    """
    if not isinstance(payload, dict):
        return (OPEN_GAP_BAND, "no discipline assessment is recorded for this finding")
    reasons: list = []

    for precondition in payload.get("preconditions") or []:
        if isinstance(precondition, dict) and precondition.get("status") == "unverified":
            reasons.append(
                f"the precondition {precondition.get('id', '?')} is still unverified, so the finding cannot claim "
                f"more than {OPEN_GAP_BAND} until it is established"
            )
            break

    ceiling = payload.get("impact_ceiling")
    if not isinstance(ceiling, dict) or ceiling.get("method") != "measured":
        method = ceiling.get("method") if isinstance(ceiling, dict) else "missing"
        reasons.append(
            f"the impact ceiling was {method}, not measured, so the finding cannot claim more than {OPEN_GAP_BAND}"
        )

    impact = _text(path.get("impact")).upper()
    if band_index(impact) > band_index("MEDIUM") and not payload.get("triage_assessment", {}).get("counter_arguments"):
        reasons.append(
            "the assessment holds no counter argument, so a finding above MEDIUM has not been argued against by itself"
        )

    if require_poc_review and relies_on_runtime_test(path):
        review = payload.get("poc_review")
        if not isinstance(review, dict):
            reasons.append(
                "the finding relies on a runtime test but no poc_review is recorded, so the test has not been checked "
                f"for false passes or triage evidence and the finding cannot claim more than {OPEN_GAP_BAND}"
            )
        elif review.get("status") != "executed":
            reasons.append(
                f"the PoC review is {review.get('status', 'missing')}, not executed, so the finding cannot claim more "
                f"than {OPEN_GAP_BAND} on an unexecuted proof"
            )
        else:
            checks = review.get("claim_checks") or []
            if not any(
                isinstance(item, dict) and item.get("measurement") in ("measured", "demonstrated")
                for item in checks
            ):
                reasons.append(
                    "the PoC review records no measured or demonstrated claim, so the finding cannot claim more "
                    f"than {OPEN_GAP_BAND} from a proof that only bounds or infers the impact"
                )
            core_status = {
                item.get("mode"): item.get("status")
                for item in review.get("failure_modes") or []
                if isinstance(item, dict) and item.get("mode") in POC_CORE_FAILURE_MODES
            }
            unmitigated = [
                mode for mode in POC_CORE_FAILURE_MODES
                if core_status.get(mode) != "mitigated"
            ]
            if unmitigated:
                reasons.append(
                    "the PoC review has not mitigated the core test-validity risks "
                    + ", ".join(unmitigated)
                    + f", so the finding cannot claim more than {OPEN_GAP_BAND}"
                )

    if not reasons:
        return ("CRITICAL", "")

    return (OPEN_GAP_BAND, "; ".join(reasons))


def band_conflict(path: dict, payload, require_poc_review: bool = False) -> list:
    """The errors raised when a finding claims more than its assessment allows."""
    errors: list = []
    if not isinstance(path, dict):
        return errors
    impact = _text(path.get("impact")).upper()
    if band_index(impact) < 0:
        return errors
    # A finding that was refuted or ruled out of scope is not going to be
    # reported, so it carries no triage obligation.
    disposition = _text(path.get("disposition"))
    if disposition in ("refuted", "out_of_scope"):
        return errors
    if not isinstance(payload, dict):
        if band_index(impact) > band_index(OPEN_GAP_BAND):
            errors.append(
                f"a finding of impact {impact} needs a discipline assessment; record one before the finding can be closed"
            )
        return errors
    cap, reason = allowed_band(payload, path, require_poc_review=require_poc_review)
    if band_index(impact) > band_index(cap):
        errors.append(
            f"the finding claims {impact} but its discipline assessment caps it at {cap}: {reason}"
        )
    return errors


def _claim_texts(path: dict) -> list:
    texts = []
    for field in CLAIM_FIELDS:
        value = path.get(field)
        if isinstance(value, str) and value.strip():
            texts.append((field, value))
    derivation = path.get("severity_derivation")
    if isinstance(derivation, dict):
        for key, value in derivation.items():
            if isinstance(value, str) and value.strip():
                texts.append((f"severity_derivation.{key}", value))
    for index, item in enumerate(path.get("evidence") or []):
        if isinstance(item, str) and item.strip():
            texts.append((f"evidence[{index}]", item))
    return texts


def unfounded_claims(path: dict, payload, extra_texts=()) -> list:
    """Probability claims that no basis was given for.

    A number that a reviewer would read as a forecast needs a basis. The
    basis is either a measurement or a named source; anything else is
    rejected.
    """
    errors: list = []
    declared = []
    if isinstance(payload, dict):
        for item in payload.get("quantitative_claims") or []:
            if isinstance(item, dict) and isinstance(item.get("claim"), str):
                declared.append(item)
    texts = _claim_texts(path) + [("report", text) for text in extra_texts if isinstance(text, str)]
    for field, text in texts:
        for pattern in PROBABILITY_PATTERNS:
            for match in pattern.finditer(text):
                snippet = match.group(0).strip()
                if not snippet:
                    continue
                if _claim_is_declared(declared, snippet):
                    continue
                errors.append(
                    f"{field} states the unfounded claim {snippet!r}; every probability needs a quantitative_claims entry with its basis"
                )
    for item in declared:
        if item.get("basis_type") not in ("measured", "source"):
            errors.append(
                f"the quantitative claim {item.get('claim', '?')!r} must name a basis_type of measured or source"
            )
            continue
        if not _substantive(item.get("basis_ref"), 6):
            errors.append(f"the quantitative claim {item.get('claim', '?')!r} must cite its basis_ref")
    return errors


def _claim_is_declared(declared, snippet: str) -> bool:
    """Whether a probability snippet was declared with a basis."""
    normalized = _normalize_claim(snippet)
    for item in declared:
        claim = _normalize_claim(item.get("claim", ""))
        if not claim:
            continue
        if claim in normalized or normalized in claim:
            return True
    return False


def _normalize_claim(value: str) -> str:
    return re.sub(r"\s+", " ", str(value)).strip().lower()


def relies_on_runtime_test(path) -> bool:
    """Whether the finding presents an executed test as its evidence."""
    if not isinstance(path, dict):
        return False
    if path.get("verification_method") == "runtime_test":
        return True
    if path.get("test_ids"):
        return True
    # A standalone finding passed to bounty_assess.py has no ledger, but its
    # reproduction fields are still a runtime-test claim.
    return any(path.get(field) for field in ("poc", "poc_commands", "reproduction"))


def overclaimed_claims(path, payload) -> list:
    """Absolute impact language that no measured or demonstrated check supports.

    The point is not to ban strong words. It is to make the author choose: add
    a claim check that actually measured the impact, or state the narrower
    thing the proof demonstrates. "The oracle accepts a stale price" is a
    different claim from "the market is drained".
    """
    errors: list = []
    if not isinstance(path, dict) or not isinstance(payload, dict):
        return errors
    review = payload.get("poc_review")
    if not isinstance(review, dict):
        return errors
    strong = [
        _normalize_claim(item.get("claim", ""))
        for item in review.get("claim_checks") or []
        if isinstance(item, dict) and item.get("measurement") in ("measured", "demonstrated")
    ]
    texts = []
    for field in OVERCLAIM_FIELDS:
        value = path.get(field)
        if isinstance(value, str) and value.strip():
            texts.append((field, value))
    derivation = path.get("severity_derivation")
    if isinstance(derivation, dict):
        for key, value in derivation.items():
            if isinstance(value, str) and value.strip():
                texts.append((f"severity_derivation.{key}", value))
    for field, text in texts:
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
            if NEGATION_PATTERN.search(sentence):
                continue
            for pattern in ABSOLUTE_IMPACT_PATTERNS:
                match = pattern.search(sentence)
                if not match:
                    continue
                token = _normalize_claim(match.group(0))
                if any(token in claim for claim in strong):
                    continue
                errors.append(
                    f"{field} claims {match.group(0)!r}, but no measured or demonstrated claim check supports that "
                    "absolute impact; measure it or narrow the claim"
                )
    return errors


def poc_review_errors(path, payload, tests=None, require=None) -> list:
    """The cross-checks that turn a recorded PoC review into evidence.

    The structural checks live in ``_validate_poc_review``. This function
    checks the review against the path and the recorded test runs: the tests
    named in the review have to be the tests the path relies on, they have to
    have exited 0, and every claim check has to point at one of them.
    """
    if require is None:
        require = relies_on_runtime_test(path)
    review = payload.get("poc_review") if isinstance(payload, dict) else None
    if not isinstance(review, dict):
        if not require:
            return []
        return [
            "the finding relies on a runtime test but no poc_review is recorded; a passing command is not evidence "
            "until its execution, negative control, failure modes, claim checks and triage answers are reviewed"
        ]

    errors: list = []
    if review.get("status") != "executed":
        if require:
            errors.append(
                f"the PoC review is {review.get('status', 'missing')}, not executed; the finding cannot present a "
                "runtime test as evidence"
            )
        errors.extend(overclaimed_claims(path, payload))
        return errors

    path_tests = {str(item) for item in (path.get("test_ids") or [])} if isinstance(path, dict) else set()
    review_tests = {str(item) for item in (review.get("test_ids") or []) if isinstance(item, str)}
    if path_tests and review_tests != path_tests:
        errors.append(
            "poc_review.test_ids must match the test_ids the path relies on: "
            f"path has {sorted(path_tests)}, review has {sorted(review_tests)}"
        )

    if isinstance(tests, dict):
        for test_id in sorted(review_tests):
            test = tests.get(test_id)
            if not isinstance(test, dict):
                errors.append(f"poc_review.test_ids references the missing test {test_id}")
                continue
            exit_code = test.get("exit_code")
            if not isinstance(exit_code, int) or isinstance(exit_code, bool) or exit_code != 0:
                errors.append(f"the reviewed test {test_id} did not exit 0; a passing proof has to be reproduced")
            if test.get("timed_out"):
                errors.append(f"the reviewed test {test_id} timed out")

    for index, item in enumerate(review.get("claim_checks") or []):
        if isinstance(item, dict) and str(item.get("test_id")) not in review_tests:
            errors.append(f"poc_review.claim_checks[{index}].test_id is not one of the reviewed tests")

    errors.extend(overclaimed_claims(path, payload))
    return errors


def duplicate_objections(review_rounds) -> list:
    """Review rounds that cloned an earlier objection instead of raising a new one.

    The objection ids are suffixed per round, so the id alone cannot show the
    clone. The claim text can: the same claim under a suffixed id is the same
    objection, and counting it as coverage hides the work.
    """
    errors: list = []
    seen: dict = {}
    for index, review in enumerate(review_rounds or []):
        if not isinstance(review, dict):
            continue
        for objection in review.get("objections") or []:
            if not isinstance(objection, dict):
                continue
            raw = objection.get("id")
            if not isinstance(raw, str):
                continue
            claim = _normalize_claim(objection.get("claim", ""))
            if not claim:
                continue
            # The path matters: the same objection raised against two findings
            # is two objections. The same objection against the same finding,
            # however it is named, is a clone.
            key = (objection.get("path_id"), claim)
            if key in seen:
                first_id, first_round = seen[key]
                errors.append(
                    f"the objection {raw} of review round {index + 1} repeats the objection {first_id} of review round "
                    f"{first_round + 1} with the same claim; a suffixed id does not make a clone a new objection"
                )
                continue
            seen[key] = (raw, index)
    return errors


# The languages the machine scan can parse into functions, flows, call edges,
# invariant candidates and events. A file of any other source language is
# inventoried and layered, but it produces no map at all.
DEEP_PARSED_LANGUAGES = ("solidity", "move", "rust", "go", "scrypto", "sway", "cairo", "func", "tact", "daml")

# The source languages the scan recognises. A target that holds files of one of
# them gets a map only when the language is parsed deeply.
SOURCE_LANGUAGES = (
    "solidity",
    "move",
    "rust",
    "go",
    "scrypto",
    "sway",
    "cairo",
    "func",
    "tact",
    "daml",
    "vyper",
    "typescript",
    "javascript",
    "python",
)


def unparsed_language_gaps(scan):
    """The source languages of the target that the machine scan could not map.

    A file of a language without a parser is inventoried and layered, but it
    produces no function, flow, call edge, invariant or event. The explorer
    has to say so, because otherwise the coverage declaration is checked
    against a map that does not describe those files at all, and the run looks
    like it covered the whole target when it did not.
    """
    if not isinstance(scan, dict):
        return []
    totals = scan.get("totals")
    if not isinstance(totals, dict):
        return []
    by_language = totals.get("by_language")
    if not isinstance(by_language, dict):
        return []
    gaps = []
    for language, count in sorted(by_language.items()):
        if not isinstance(count, int) or count <= 0:
            continue
        if language not in SOURCE_LANGUAGES:
            continue
        if language in DEEP_PARSED_LANGUAGES:
            continue
        gaps.append({"language": language, "files": count})
    return gaps


def declared_languages(state):
    """The languages the run already declares as unmapped or discrepant."""
    found = set()
    gates = state.get("gates")
    if not isinstance(gates, dict):
        return found
    for gate in gates.values():
        if not isinstance(gate, dict):
            continue
        for record in (gate.get("agents") or {}).values():
            if not isinstance(record, dict):
                continue
            evidence = record.get("evidence")
            if not isinstance(evidence, dict):
                continue
            review = evidence.get("machine_map_review")
            if not isinstance(review, dict):
                continue
            texts = []
            for item in review.get("unmapped_surfaces") or []:
                if isinstance(item, str):
                    texts.append(item)
            for item in review.get("discrepancies") or []:
                if isinstance(item, dict):
                    texts.append(str(item.get("area", "")))
                    texts.append(str(item.get("description", "")))
            for text in texts:
                for language in SOURCE_LANGUAGES:
                    # A word, and not a file name: "incentive_v2.move:642" is not a
                    # declaration that Move is unmapped, and "trusted" is not Rust.
                    if re.search(rf"(?<![\w.]){re.escape(language)}\b", text, re.IGNORECASE):
                        found.add(language)
    return found


def language_coverage_errors(state):
    """The rule that keeps a shallow map from passing as a deep one.

    The coverage declaration is checked against the persisted scope map. When
    the target holds source the scanner cannot parse, that map describes only
    part of the target, so the run has to declare the gap before it can close.
    """
    errors = []
    deepmap = state.get("deepmap")
    deepmap_coverage = deepmap.get("coverage") if isinstance(deepmap, dict) else None
    if isinstance(deepmap_coverage, dict):
        # The deep map counts only in-scope files. The repository scan counts
        # vendor files too, and treating a vendored JavaScript tree as a target
        # language gap blocks every Solidity run with a dependency subtree.
        gaps = [
            {"language": item["language"], "files": item.get("files", 0)}
            for item in (deepmap_coverage.get("coverage_gaps") or [])
            + (deepmap_coverage.get("deep_parse_failures") or [])
            if isinstance(item, dict) and item.get("language")
        ]
    else:
        gaps = unparsed_language_gaps(state.get("scan"))
    if not gaps:
        return errors
    declared = declared_languages(state)
    for gap in gaps:
        if gap["language"] in declared:
            continue
        errors.append(
            f"the target holds {gap['files']} {gap['language']} files that the machine scan cannot parse into flows, "
            f"call edges, invariants or events; the explore gate must declare this coverage gap in its "
            f"machine_map_review, because the map the coverage declaration is checked against does not describe "
            f"those files"
        )
    return errors


def discipline_status(state, path_ids=None) -> dict:
    """The per finding discipline status of a run.

    This is what the commander and the agents read: for every finding, what is
    still missing before it can be reportable.
    """
    paths = state.get("paths") or {}
    assessments = state.get("reportability") or {}
    tests = state.get("tests") or {}
    require_poc_review = int(state.get("discipline_version") or 1) >= 3
    wanted = set(path_ids) if path_ids else set(paths)
    report = []
    for path_id in sorted(wanted):
        path = paths.get(path_id)
        if not isinstance(path, dict):
            continue
        assessment = assessments.get(path_id)
        errors = band_conflict(path, assessment, require_poc_review=require_poc_review)
        if isinstance(assessment, dict):
            errors.extend(validate_reportability(assessment))
            errors.extend(
                poc_review_errors(
                    path,
                    assessment,
                    tests,
                    require=require_poc_review and relies_on_runtime_test(path),
                )
            )
        cap, reason = allowed_band(assessment, path)
        report.append(
            {
                "path_id": path_id,
                "impact": path.get("impact"),
                "disposition": path.get("disposition"),
                "validity": path.get("validity"),
                "assessment_recorded": assessment is not None,
                "allowed_band": cap,
                "cap_reason": reason,
                "errors": errors,
                "reportable": not errors,
            }
        )
    return {"audit_id": state.get("audit_id"), "status": state.get("status"), "findings": report}
