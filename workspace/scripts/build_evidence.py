#!/usr/bin/env python3
"""Collect corpus grounding for each report of this run.

For every finding domain the script routes the target-derived surface signals to
corpus terms, then runs the approved lookup for every candidate term.  The
resulting check ids, finding ids and the exact search terms are written to
`.state/audit-runs/<audit_id>/evidence/<domain>.json` so the report evidence
manifests can cite only ids that the corpus actually returned.
"""

import json
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = os.path.join(REPO, ".state", "audit-runs")

DOMAINS = {
    "emode": "emode activation flag deactivation collateral ltv threshold parameter not enforced for existing positions",
    "oracle": "oracle price feed deviation check skipped while only one source is available stale price anchor overwritten",
    "liquidation": "liquidation reserve cash insufficient to seize the debt settlement reverts the depositor keeps the loss",
    "incentive": "reward accrual keeps increasing while the emission rule is disabled the pause does not stop the index",
    "borrowweight": "borrow weight applied to the debt differs from the weight used at liquidation the account is liquidated early",
    "anchor": "price history anchor overwritten inside the window the deviation bound is recomputed from a new anchor",
}


def brain(args):
    result = subprocess.run(
        [sys.executable, os.path.join(REPO, "scripts", "audit_brain.py")] + args,
        capture_output=True, text=True, cwd=REPO,
    )
    try:
        return json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        return {"error": (result.stderr or result.stdout or "")[:400]}


def main():
    audit_id = sys.argv[1] if len(sys.argv) > 1 else "892cf4533a070264a991f262"
    out_dir = os.path.join(RUNS, audit_id, "evidence")
    os.makedirs(out_dir, exist_ok=True)
    for domain, signals in DOMAINS.items():
        routed = brain(["route", "--signals", signals, "--runtime", "move"])
        terms = []
        for item in routed.get("candidate_terms") or []:
            term = item.get("term")
            if term and term not in terms:
                terms.append(term)
        bundle = {
            "domain": domain,
            "signals": signals,
            "routed_candidate_terms": terms,
            "lookups": [],
            "retrieved_check_ids": [],
            "retrieved_finding_ids": [],
        }
        for term in terms[:3]:
            found = brain(["lookup", "--term", term, "--runtime", "move", "--limit", "5"])
            if found.get("error"):
                bundle["lookups"].append({"term": term, "error": found["error"]})
                continue
            checks = [item.get("check_id") for item in found.get("checklist") or [] if item.get("check_id") is not None]
            findings = [
                {
                    "finding_id": item.get("finding_id"),
                    "title": item.get("title"),
                    "impact": item.get("impact"),
                }
                for item in found.get("top_findings") or []
                if item.get("finding_id") is not None
            ]
            bundle["lookups"].append({
                "term": term,
                "finding_count_for_term": found.get("finding_count_for_term"),
                "check_ids": checks,
                "findings": findings,
                "retrieval_scope": found.get("retrieval_scope"),
            })
            for check_id in checks:
                if check_id not in bundle["retrieved_check_ids"]:
                    bundle["retrieved_check_ids"].append(check_id)
            for item in findings:
                if item["finding_id"] not in bundle["retrieved_finding_ids"]:
                    bundle["retrieved_finding_ids"].append(item["finding_id"])
        path = os.path.join(out_dir, f"{domain}.json")
        with open(path, "w") as handle:
            json.dump(bundle, handle, indent=1)
        print(domain, "terms", terms, "checks", len(bundle["retrieved_check_ids"]), "findings", len(bundle["retrieved_finding_ids"]))


if __name__ == "__main__":
    main()
