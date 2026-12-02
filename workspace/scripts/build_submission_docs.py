import json
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = os.path.join(REPO, ".state", "audit-runs", "892cf4533a070264a991f262")

TARGETS = {
    "emode-deactivation-not-enforced": {
        "slug": "emode-deactivation-not-enforced",
        "score": "2.408",
        "score_inputs": "likelihood 2, impact 4, exploitability 1, complexity 0",
        "poc_module": "lending_core::audit_poc2_emode_inactive_test",
        "poc_file": "lending_core/tests/audit_poc2_emode_inactive_test.move",
        "category": "Business Logic Errors",
        "output_note": (
            "The failing test is the expected-behaviour property test: it asserts that a member of a deactivated eMode is "
            "valued with the base loan-to-value and the base liquidation threshold, and it aborts with code 200 because "
            "the deactivation never reaches the parameter application path. That failure is the evidence of the finding, "
            "not a defect of the harness. The other four tests pass, including the control that shows a user who never "
            "entered the eMode keeps the base parameters after the same deactivation, the test that shows the deactivated "
            "eMode cannot be entered again, and the test that shows a member with an open position cannot exit the eMode."
        ),
    },
    "legacy-incentive-index-never-checkpointed": {
        "slug": "legacy-incentive-index-never-checkpointed",
        "score": "1.0",
        "score_inputs": "likelihood 1, impact 1, exploitability 1, complexity 1",
        "poc_module": "lending_core::audit_poc_legacy_incentive_test",
        "poc_file": "lending_core/tests/audit_poc_legacy_incentive_test.move",
        "category": "Business Logic Errors",
        "output_note": (
            "The two tests pass: the first claim of the deprecated v1 module pays 999999999999 base units, which is the "
            "whole reward budget of the pool of 1000000 USDT, although the claimant took its position halfway through the "
            "reward period, and the claim of a second depositor of the same pool then aborts because the cap of the pool "
            "is consumed."
        ),
    },
}


def clean(text):
    text = re.sub(r"\x1b\[[0-9;]*m", "", text or "")
    return text.strip()


def output_block(raw):
    lines = clean(raw).splitlines()
    keep = []
    for line in lines:
        if "PASS" in line or "FAIL" in line or "Test result" in line:
            keep.append(line)
    if not keep:
        keep = lines[-40:]
    return "\n".join(keep)


for slug, meta in TARGETS.items():
    report = json.load(open(os.path.join(RUN, "reports", slug, "report.json"), encoding="utf-8"))
    poc = open(os.path.join(RUN, "reports", slug, "poc.move"), encoding="utf-8").read()
    commands = "\n".join(f"cd navi-smart-contracts && {command}" for command in report["poc_commands"])
    parts = [
        f"# {report['title']}",
        "",
        f"**Severity:** {report['severity']} (Hacken v3.0 formula, {meta['score_inputs']}, score {meta['score']})",
        f"**Vulnerability category:** {meta['category']}",
        f"**Target:** {report['target_path']}",
        f"**Commit:** 77fdf79b9ebdc593f67862803d808b8c3a3e3344",
        f"**Proof of concept module:** `{meta['poc_module']}` ({meta['poc_file']})",
        "",
        "## Vulnerability details",
        "",
        "### Summary",
        "",
        report["summary"].strip(),
        "",
        "### Root Cause",
        "",
        report["root_cause"].strip(),
        "",
        "### Vulnerability Details",
        "",
        report["vulnerability_details"].strip(),
        "",
        "### Impact",
        "",
        report["impact_details"].strip(),
        "",
        "### Validation steps",
        "",
        f"Place the attached proof of concept file at `{meta['poc_file']}` in the repository, then run:",
        "",
        "```bash",
        commands,
        "```",
        "",
        "### Proof of Concept",
        "",
        "```move",
        poc.strip(),
        "```",
        "",
        "### Output",
        "",
        "```text",
        output_block(report.get("poc_output")),
        "```",
        "",
        meta.get("output_note", ""),
        "",
        "### Recommended Mitigation",
        "",
        report["mitigation"].strip(),
        "",
        "### References",
        "",
        "\n".join(f"- {item}" for item in report["references"]),
        "",
    ]
    findings_root = os.path.join(REPO, ".dsh", "findings")
    target_dir = None
    for name in sorted(os.listdir(findings_root)):
        candidate = os.path.join(findings_root, name)
        report_md = os.path.join(candidate, "report.md")
        if os.path.isfile(report_md) and report["title"] in open(report_md, encoding="utf-8").read():
            target_dir = candidate
            break
    if target_dir is None:
        target_dir = os.path.join(findings_root, meta["slug"])
    out = os.path.join(target_dir, "submission.md")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        handle.write("\n".join(parts))
    print("written:", out, os.path.getsize(out), "bytes")
