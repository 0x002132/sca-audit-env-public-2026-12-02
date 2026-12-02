#!/usr/bin/env python3
"""bounty_assess.py - direct assessment of a finding for a bug bounty.

The assessment is computed, not asserted. Two independent ceilings decide how
severe a finding may claim to be, and the lower one wins:

  1. the discipline engine ceiling (scripts/audit_discipline.py) - an
     unverified precondition, an unmeasured impact ceiling or a missing
     counter argument holds the finding down;
  2. the deep map ceiling (scripts/deepmap.py) - a finding that touches no
     value-bearing state, that only privileged callers reach, or that no
     public entry point reaches cannot be more than the facts allow.

The final band is the minimum of the claimed band and the two ceilings. A
finding cannot raise its own severity, and it cannot talk its way past the
evidence either: a probability claim without a declared basis is rejected, and
a runtime-test finding without an executed ``poc_review`` is not reportable.

Usage:
  python3 scripts/bounty_assess.py --finding <finding.json> [--deepmap <map.json>]
                                   [--assessment <discipline.json>] [--out <file.json>]
  python3 scripts/bounty_assess.py --finding -            # read from stdin
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from audit_discipline import (
        band_index,
        allowed_band,
        poc_review_errors,
        relies_on_runtime_test,
        unfounded_claims,
        validate_reportability,
    )
except ImportError:  # pragma: no cover
    raise SystemExit("bounty_assess.py needs audit_discipline.py next to it")

SCHEMA = "bounty-assessment/1"

BANDS = ("INFORMATIONAL", "LOW", "MEDIUM", "HIGH", "CRITICAL")

VALUE_STATE_PATTERNS = (
    "balance", "amount", "reserve", "collateral", "debt", "supply", "liquidity",
    "price", "fee", "reward", "stake", "shares", "vault", "pool", "value",
    "deposit", "loan", "borrow", "principal", "escrow", "treasury", "token",
)

VALUE_ENTRY_PATTERNS = (
    "deposit", "withdraw", "stake", "unstake", "borrow", "repay", "mint",
    "burn", "redeem", "swap", "liquidate", "harvest", "claim", "transfer",
    "flashloan", "flash_loan",
)

PRIVILEGE_MARKERS = (
    "onlyowner", "only_owner", "onlyrole", "hasrole", "accesscontrol",
    "governance", "guardian", "admin", "operator", "auth", "owner",
    "capability", "admincap",
)

BOUNTY_CATEGORIES = {
    "funds-at-risk": ("balance", "amount", "reserve", "withdraw", "stake", "borrow",
                      "mint", "burn", "redeem", "claim", "transfer", "deposit",
                      "liquidat", "collateral", "price"),
    "loss-of-funds": ("steal", "drain", "withdraw", "transfer", "redeem", "claim"),
    "denial-of-service": ("dos", "revert", "stuck", "freeze", "brick", "grief", "block"),
    "privilege-escalation": ("onlyowner", "role", "admin", "owner", "authority",
                             "upgrade", "governance"),
    "arbitrary-call": ("delegatecall", "callcode", "arbitrary", "unknown"),
    "state-corruption": ("storage", "slot", "corrupt", "invariant", "overflow",
                         "underflow", "precision", "rounding"),
    "oracle-manipulation": ("oracle", "price", "twap", "feed", "answer", "quote"),
    "reentrancy": ("reentran", "callback", "hook", "erc777", "erc721"),
    "signature-auth": ("signature", "ecdsa", "eip712", "permit", "nonce", "malleab"),
    "information-disclosure": ("leak", "disclos", "private", "secret", "metadata"),
}

IMPACT_CEILING_RULES = (
    ("no reachable entry point", "INFORMATIONAL"),
    ("only privileged callers reach it", "MEDIUM"),
    ("no value-bearing state is touched", "LOW"),
    ("the path crosses a delegatecall", "CRITICAL"),
)


def _text(value) -> str:
    if isinstance(value, str):
        return value.strip()
    return ""


def _blob(record) -> str:
    """Flatten a record to text for pattern search."""
    if isinstance(record, str):
        return record.lower()
    try:
        return json.dumps(record, default=str).lower()
    except Exception:  # noqa: BLE001
        return str(record).lower()


def _min_band(a: str, b: str) -> str:
    return a if band_index(a) <= band_index(b) else b


class DeepMapView:
    """Read-only view over a deep map document."""

    def __init__(self, doc: dict):
        self.doc = doc or {}
        self.access = (self.doc.get("access_control") or {}).get("matrix", [])
        self.unguarded = (self.doc.get("access_control") or {}).get("unguarded", [])
        self.trust = self.doc.get("trust_boundaries") or []
        self.token_flows = self.doc.get("token_flows") or []
        self.mechanisms = self.doc.get("mechanisms") or []
        self.invariants = self.doc.get("invariants") or []
        self.functions = self.doc.get("functions") or {}
        self.contracts = self.doc.get("contracts") or {}
        self.events = self.doc.get("events") or {}

    def rows_for(self, names: set) -> list:
        rows = []
        for row in self.access:
            key = f"{row.get('contract')}.{row.get('function')}".lower()
            if any(n and n.lower() in key for n in names):
                rows.append(row)
        return rows

    def mechanisms_for(self, names: set) -> list:
        out = []
        for mech in self.mechanisms:
            for ep in mech.get("entry_points", []):
                key = f"{ep.get('contract')}.{ep.get('function')}".lower()
                if any(n and n.lower() in key for n in names):
                    out.append(mech)
                    break
        return out


def deepmap_ceiling(finding: dict, view: DeepMapView) -> tuple:
    """The band the source facts allow, and the reason for the limit."""
    blob = _blob(finding)
    names = set()
    for key in ("function", "functions", "contract", "contracts", "entry_point"):
        val = finding.get(key)
        if isinstance(val, str):
            names.add(val)
        elif isinstance(val, list):
            names.update(str(v) for v in val)
    loc = finding.get("location") or {}
    if isinstance(loc, dict):
        for key in ("function", "contract", "symbol"):
            if isinstance(loc.get(key), str):
                names.add(loc[key])

    ceiling = "CRITICAL"
    reasons = []

    rows = view.rows_for(names) if names else []
    if names and view.access and not rows:
        ceiling = _min_band(ceiling, "INFORMATIONAL")
        reasons.append("no reachable entry point: the deep map has no public function matching the finding")

    privileged_only = True
    for row in rows:
        guards = " ".join(row.get("guards", [])).lower()
        roles = " ".join(row.get("roles", [])).lower()
        blob_guards = guards + " " + roles
        if not any(marker in blob_guards for marker in PRIVILEGE_MARKERS):
            privileged_only = False
            break
    if rows and privileged_only:
        ceiling = _min_band(ceiling, "MEDIUM")
        reasons.append("only privileged callers reach it: every matching entry point carries an owner or role guard")

    value_state = False
    for name in view.functions:
        for row in view.functions[name]:
            for field in ("writes", "reads"):
                for item in row.get(field, []) or []:
                    sname = str(item.get("name", "")).lower()
                    if any(p in sname for p in VALUE_STATE_PATTERNS):
                        value_state = True
    token_ops = {str(t.get("operation", "")).lower() for t in view.token_flows}
    if not value_state and not any(
        any(p in op for p in VALUE_ENTRY_PATTERNS) for op in token_ops
    ):
        if any(p in blob for p in VALUE_STATE_PATTERNS) or any(p in blob for p in VALUE_ENTRY_PATTERNS):
            ceiling = _min_band(ceiling, "LOW")
            reasons.append("no value-bearing state is touched: the deep map records no balance, reserve, collateral or token flow on this path")
        else:
            ceiling = _min_band(ceiling, "LOW")
            reasons.append("no value-bearing state is touched by the mapped path")

    crossed = [t for t in view.trust if t.get("kind") == "delegatecall"]
    if crossed:
        reasons.append(f"the path crosses a delegatecall ({len(crossed)} site(s))")
    else:
        ceiling = _min_band(ceiling, "HIGH")

    return ceiling, reasons


def bounty_categories(finding: dict, view: DeepMapView) -> list:
    blob = _blob(finding)
    hits = []
    for category, needles in BOUNTY_CATEGORIES.items():
        if any(n in blob for n in needles):
            hits.append(category)
    for t in view.trust:
        if t.get("kind") == "delegatecall" and "arbitrary-call" not in hits:
            hits.append("arbitrary-call")
    return sorted(hits)


def exploit_path(finding: dict, view: DeepMapView) -> dict:
    """Entry point, mechanism and trust boundary on the finding's path."""
    names = set()
    for key in ("function", "contract", "entry_point"):
        val = finding.get(key)
        if isinstance(val, str):
            names.add(val)
        elif isinstance(val, list):
            names.update(str(v) for v in val)
    loc = finding.get("location") or {}
    if isinstance(loc, dict) and isinstance(loc.get("function"), str):
        names.add(loc["function"])

    entry_points = []
    for mech in view.mechanisms_for(names):
        for ep in mech.get("entry_points", []):
            key = f"{ep.get('contract')}.{ep.get('function')}".lower()
            if any(n and n.lower() in key for n in names) or not names:
                entry_points.append({
                    "mechanism": mech.get("name"),
                    "contract": ep.get("contract"),
                    "function": ep.get("function"),
                    "file": ep.get("file"),
                    "line": ep.get("line"),
                })
    boundaries = []
    for t in view.trust:
        key = f"{t.get('contract')}.{t.get('function')}".lower()
        if not names or any(n and n.lower() in key for n in names):
            boundaries.append(t)
    return {
        "entry_points": entry_points[:20],
        "trust_boundaries": boundaries[:20],
        "invariants_on_path": [
            inv for inv in view.invariants
            if not names or any(n and n.lower() in f"{inv.get('contract')}.{inv.get('function')}".lower() for n in names)
        ][:20],
    }


def missing_evidence(finding: dict, assessment: dict, view: DeepMapView) -> list:
    """What the assessment still needs before the finding is reportable."""
    missing = []
    if not assessment:
        missing.append("no discipline assessment is recorded for this finding")
    else:
        for error in validate_reportability(assessment):
            missing.append(f"discipline assessment: {error}")
        for error in poc_review_errors(finding, assessment):
            missing.append(f"poc review: {error}")

    if not finding.get("poc") and not finding.get("proof_of_concept") and not finding.get("reproduction"):
        missing.append("no reproduction: the finding has no runnable proof")
    deployed = finding.get("deployed_evidence") or assessment.get("deployed_evidence")
    if not deployed:
        missing.append("no deployed evidence: a bug bounty needs the deployed address and chain")
    impact = _text(finding.get("impact")).upper()
    if not impact or impact not in BANDS:
        missing.append("no impact band is claimed by the finding")
    ceiling = assessment.get("impact_ceiling") if isinstance(assessment, dict) else None
    if not isinstance(ceiling, dict) or ceiling.get("method") != "measured":
        missing.append("the impact ceiling was not measured")
    preconditions = assessment.get("preconditions") if isinstance(assessment, dict) else None
    if not preconditions:
        missing.append("no preconditions were stated")
    elif any(p.get("status") == "unverified" for p in preconditions if isinstance(p, dict)):
        missing.append("at least one precondition is still unverified")
    if not finding.get("mechanism") and not view.mechanisms:
        missing.append("the finding names no mechanism and the deep map has none")
    return missing


def assess(finding: dict, assessment: dict, deepmap: dict | None) -> dict:
    view = DeepMapView(deepmap or {})
    claimed = _text(finding.get("impact")).upper()
    if claimed not in BANDS:
        claimed = "INFORMATIONAL"

    discipline_cap, discipline_reason = allowed_band(
        assessment,
        finding,
        require_poc_review=relies_on_runtime_test(finding),
    )
    deep_cap, deep_reasons = deepmap_ceiling(finding, view)

    final = _min_band(_min_band(claimed, discipline_cap), deep_cap)

    claims = unfounded_claims(finding, assessment, extra_texts=[_text(finding.get("title"))])
    evidence = missing_evidence(finding, assessment, view)
    categories = bounty_categories(finding, view)
    path = exploit_path(finding, view)

    reportable = (
        band_index(final) >= band_index("MEDIUM")
        and not evidence
        and not claims
    )

    blockers = []
    if claims:
        blockers.extend(claims)
    if evidence:
        blockers.extend(evidence)
    if discipline_reason:
        blockers.append(f"discipline ceiling: {discipline_reason}")
    blockers = list(dict.fromkeys(blockers))

    return {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "finding_id": finding.get("id") or finding.get("path_id"),
        "title": finding.get("title") or finding.get("summary"),
        "claimed_band": claimed,
        "discipline_cap": discipline_cap,
        "discipline_reason": discipline_reason,
        "deepmap_cap": deep_cap,
        "deepmap_reasons": deep_reasons,
        "assessed_band": final,
        "capped": final != claimed,
        "reportable": reportable,
        "bounty_categories": categories,
        "exploit_path": path,
        "missing_evidence": evidence,
        "unfounded_claims": claims,
        "blockers": blockers,
        "deepmap_sha256": (deepmap or {}).get("sha256"),
        "next_action": (
            "reportable: write the submission from the mapped path"
            if reportable else
            "resolve the blockers before the finding can be submitted"
        ),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Assess a finding for a bug bounty")
    ap.add_argument("--finding", required=True, help="finding JSON file, or - for stdin")
    ap.add_argument("--assessment", help="discipline assessment JSON file")
    ap.add_argument("--deepmap", help="deep map JSON file")
    ap.add_argument("--out", help="write the assessment to this file")
    args = ap.parse_args(argv)

    if args.finding == "-":
        finding = json.load(sys.stdin)
    else:
        finding = json.loads(Path(args.finding).read_text(encoding="utf-8"))

    assessment = {}
    if args.assessment:
        assessment = json.loads(Path(args.assessment).read_text(encoding="utf-8"))

    deepmap = None
    if args.deepmap:
        deepmap = json.loads(Path(args.deepmap).read_text(encoding="utf-8"))

    result = assess(finding, assessment, deepmap)
    text = json.dumps(result, indent=2, sort_keys=True, default=str)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0 if result["reportable"] else 2


if __name__ == "__main__":
    sys.exit(main())
