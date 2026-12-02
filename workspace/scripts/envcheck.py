#!/usr/bin/env python3
"""Validate structured claims against a pack and emit an integrity receipt.

This is the output side of the environment contract. A claim is accepted only
when every reference resolves, every quoted line exists, and absolute impact
language is backed by a measured or demonstrated assertion. The receipt binds
the pack, the final claims, the repair/abstain decision, and any recorded tool
calls. It proves integrity of this check, not the truth of a finding.

    python3 scripts/envcheck.py --pack pack.json --claims claims.json --root .

A claims document is either a bare list (legacy: implied ``accept``) or:

    {
      "schema": "envclaims/1",
      "decision": {"status": "accept|repair|abstain", "reason": "...",
                   "repairs": [{"claim_id": "...", "action": "strength_downgrade",
                                "before_sha256": "...", "after_sha256": "..."}]},
      "claims": [...]
    }

``repair`` requires a non-empty repair log whose ``after_sha256`` matches the
claim it refers to. ``abstain`` requires no asserted claims. The log records
that a repair was declared; it does not prove the pre-repair text existed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
ENVSPEC = PROJECT / "env" / "envspec.json"
SCHEMA = "envcheck/2"
STRENGTHS = {"measured", "demonstrated", "bounded", "inferred"}
DECISIONS = {"accept", "repair", "abstain"}
REPAIR_ACTIONS = {
    "ref_fix",
    "ref_remove",
    "strength_downgrade",
    "quote_fix",
    "claim_remove",
    "claim_split",
    "other",
}
TOOL_STATUSES = {"ok", "error", "skipped"}
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class ClaimError(RuntimeError):
    pass


def canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_pack(path: Path) -> dict:
    pack = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(pack, dict) or pack.get("schema") != "envpack/1":
        raise ClaimError(f"{path}: not an envpack/1 document")
    claimed = pack.get("pack_sha256")
    payload = {key: value for key, value in pack.items() if key != "pack_sha256"}
    if claimed != sha256_text(canonical_json(payload)):
        raise ClaimError(f"{path}: pack_sha256 does not match its content")
    return pack


def parse_ref(reference: str):
    if not isinstance(reference, str) or not reference.strip():
        return None
    reference = reference.strip()
    if reference.startswith(("solodit:", "check:", "card:", "protocol:")):
        return ("evidence", reference)
    match = re.match(r"^(.+):(\d+)(?:-(\d+))?$", reference)
    if not match:
        return None
    start = int(match.group(2))
    end = int(match.group(3) or start)
    if start < 1 or end < start:
        return None
    return ("file", match.group(1), start, end)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def check_claim(claim: dict, evidence_ids: set, root: Path, absolute_words) -> dict:
    if not isinstance(claim, dict):
        return {
            "claim_id": "",
            "ok": False,
            "errors": ["claim must be an object"],
            "strength": "",
            "refs": [],
            "assertion_verified": False,
        }
    claim_id = str(claim.get("claim_id") or "")
    errors = []
    if not claim_id:
        errors.append("claim_id is required")
    text = str(claim.get("text") or "")
    if not text.strip():
        errors.append("claim text is required")
    strength = str(claim.get("strength") or "inferred").lower()
    if strength not in STRENGTHS:
        errors.append(f"strength must be one of {sorted(STRENGTHS)}")

    refs = claim.get("refs")
    if not isinstance(refs, list) or not refs:
        errors.append("at least one ref is required")
        refs = []
    parsed_refs = []
    for reference in refs:
        parsed = parse_ref(reference)
        if parsed is None:
            errors.append(f"ref {reference!r} is not evidence_id or path:line")
            continue
        if parsed[0] == "evidence":
            if parsed[1] not in evidence_ids:
                errors.append(f"ref {parsed[1]!r} is not present in the pack")
            parsed_refs.append(parsed[1])
        else:
            path, start, end = parsed[1], parsed[2], parsed[3]
            target = (root / path).resolve()
            if not str(target).startswith(str(root.resolve())):
                errors.append(f"ref {reference!r} escapes the target root")
                continue
            if not target.is_file():
                errors.append(f"ref {reference!r} points to a missing file")
                continue
            lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
            if end > len(lines):
                errors.append(f"ref {reference!r} exceeds file length {len(lines)}")
                continue
            parsed_refs.append(f"{path}:{start}")

    assertion = claim.get("assertion")
    assertion_ok = False
    if assertion is not None:
        if not isinstance(assertion, dict):
            errors.append("assertion must be an object")
        else:
            path = str(assertion.get("path") or "")
            line = assertion.get("line")
            quote = normalize(assertion.get("quote"))
            if not path or not isinstance(line, int) or line < 1 or not quote:
                errors.append("assertion requires path, positive line, and quote")
            else:
                target = (root / path).resolve()
                if not str(target).startswith(str(root.resolve())):
                    errors.append("assertion path escapes the target root")
                elif not target.is_file():
                    errors.append(f"assertion path {path!r} does not exist")
                else:
                    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
                    if line > len(lines):
                        errors.append(f"assertion line {line} exceeds file length {len(lines)}")
                    elif quote not in normalize(lines[line - 1]):
                        errors.append(f"assertion quote is not on {path}:{line}")
                    else:
                        assertion_ok = True

    lowered = text.lower()
    hits = [word for word in absolute_words if word in lowered]
    if hits and (strength not in {"measured", "demonstrated"} or not assertion_ok):
        errors.append(
            f"absolute claim words {hits} require measured/demonstrated strength and a verified assertion"
        )

    return {
        "claim_id": claim_id,
        "ok": not errors,
        "errors": errors,
        "strength": strength,
        "refs": parsed_refs,
        "assertion_verified": assertion_ok,
    }


def validate_tool_calls(tool_calls) -> tuple:
    """Return (normalized_calls, errors). Arguments are hashed, not echoed."""
    errors = []
    if tool_calls is None:
        return [], errors
    calls = tool_calls.get("calls") if isinstance(tool_calls, dict) else tool_calls
    if not isinstance(calls, list):
        return [], ["tool calls must be a list or an object with a calls list"]
    normalized = []
    for index, call in enumerate(calls):
        if not isinstance(call, dict):
            errors.append(f"tool call {index} must be an object")
            continue
        tool = str(call.get("tool") or "").strip()
        if not tool:
            errors.append(f"tool call {index} requires a tool name")
        status = str(call.get("status") or "ok").lower()
        if status not in TOOL_STATUSES:
            errors.append(f"tool call {index} status must be one of {sorted(TOOL_STATUSES)}")
        result_hash = str(call.get("result_sha256") or "")
        if result_hash and not HEX64.match(result_hash):
            errors.append(f"tool call {index} result_sha256 must be 64 lowercase hex characters")
        arguments = call.get("arguments")
        try:
            arguments_sha256 = sha256_text(canonical_json(arguments))
        except (TypeError, ValueError):
            errors.append(f"tool call {index} arguments are not JSON-serializable")
            arguments_sha256 = None
        normalized.append({
            "tool": tool,
            "status": status,
            "arguments_sha256": arguments_sha256,
            "result_sha256": result_hash or None,
        })
    return normalized, errors


def validate_decision(document: dict, results) -> tuple:
    """Return (decision, errors). Decision is normalized and bound to claims."""
    raw = document.get("decision")
    if raw is None:
        decision = {"status": "accept", "reason": "legacy claims list", "repairs": []}
    elif not isinstance(raw, dict):
        return {"status": "invalid", "reason": "", "repairs": []}, ["decision must be an object"]
    else:
        status = str(raw.get("status") or "").lower()
        decision = {
            "status": status,
            "reason": str(raw.get("reason") or ""),
            "repairs": raw.get("repairs") or [],
        }

    errors = []
    if decision["status"] not in DECISIONS:
        errors.append(f"decision status must be one of {sorted(DECISIONS)}")
        return decision, errors

    claims = document.get("claims") or []
    by_id = {str(claim.get("claim_id") or ""): claim for claim in claims if isinstance(claim, dict)}
    if decision["status"] == "accept":
        if not claims:
            errors.append("accept requires at least one claim")
        if any(not result["ok"] for result in results):
            errors.append("accept requires every claim to pass")
        if decision["repairs"]:
            errors.append("accept must not carry a repair log")
    elif decision["status"] == "abstain":
        if claims:
            errors.append("abstain must not assert claims")
        if not decision["reason"].strip():
            errors.append("abstain requires a reason")
    else:
        if not claims:
            errors.append("repair requires at least one final claim")
        if any(not result["ok"] for result in results):
            errors.append("repair requires every final claim to pass")
        repairs = decision["repairs"]
        if not isinstance(repairs, list) or not repairs:
            errors.append("repair requires a non-empty repairs list")
            repairs = []
        for index, repair in enumerate(repairs):
            if not isinstance(repair, dict):
                errors.append(f"repair {index} must be an object")
                continue
            claim_id = str(repair.get("claim_id") or "")
            action = str(repair.get("action") or "")
            after = str(repair.get("after_sha256") or "")
            before = str(repair.get("before_sha256") or "")
            if claim_id not in by_id:
                errors.append(f"repair {index} references unknown claim {claim_id!r}")
            if action not in REPAIR_ACTIONS:
                errors.append(f"repair {index} action must be one of {sorted(REPAIR_ACTIONS)}")
            if not HEX64.match(after):
                errors.append(f"repair {index} after_sha256 must be 64 lowercase hex characters")
            elif claim_id in by_id:
                expected = sha256_text(canonical_json(by_id[claim_id]))
                if after != expected:
                    errors.append(f"repair {index} after_sha256 does not match claim {claim_id!r}")
            if before and not HEX64.match(before):
                errors.append(f"repair {index} before_sha256 must be 64 lowercase hex characters")
    return decision, errors


def check_document(pack: dict, document, root: Path, tool_calls=None) -> dict:
    """Validate a claims document against an already-loaded pack."""
    absolute_words = json.loads(ENVSPEC.read_text(encoding="utf-8"))["output_contract"][
        "absolute_claim_words"
    ]
    absolute_words = [word.lower() for word in absolute_words]
    evidence_ids = {item["evidence_id"] for item in pack.get("evidence", [])}

    if isinstance(document, list):
        document = {"schema": "envclaims/1", "claims": document}
    if not isinstance(document, dict):
        raise ClaimError("claims document must be a list or an object")
    claims = document.get("claims")
    if claims is None:
        claims = []
    if not isinstance(claims, list):
        raise ClaimError("claims must be a list")

    results = [check_claim(claim, evidence_ids, root, absolute_words) for claim in claims]
    decision, decision_errors = validate_decision(document, results)
    normalized_tools, tool_errors = validate_tool_calls(tool_calls)

    claims_ok = all(result["ok"] for result in results)
    if decision["status"] == "abstain":
        decision_ok = not claims and not decision_errors
    else:
        decision_ok = bool(claims) and claims_ok and not decision_errors
    ok = decision_ok and not tool_errors

    errors = list(decision_errors) + list(tool_errors)
    if decision["status"] != "abstain" and not claims_ok:
        errors.extend(
            f"{result['claim_id'] or '<missing>'}: {error}"
            for result in results
            for error in result["errors"]
        )

    tool_calls_payload = normalized_tools if tool_calls is not None else None
    output_bytes = canonical_json(document)
    receipt_payload = {
        "schema": SCHEMA,
        "pack_sha256": pack["pack_sha256"],
        "claims_sha256": sha256_text(canonical_json(document)),
        "tool_calls_sha256": (
            sha256_text(canonical_json(tool_calls_payload)) if tool_calls_payload is not None else None
        ),
        "decision": decision,
        "results": results,
        "ok": ok,
    }
    return {
        "schema": SCHEMA,
        "ok": ok,
        "decision": decision,
        "pack_sha256": pack["pack_sha256"],
        "claims_sha256": receipt_payload["claims_sha256"],
        "output_sha256": sha256_text(output_bytes),
        "tool_calls": tool_calls_payload,
        "tool_calls_sha256": receipt_payload["tool_calls_sha256"],
        "evidence_available": sorted(evidence_ids),
        "accepted_claims": sum(1 for result in results if result["ok"]),
        "rejected_claims": sum(1 for result in results if not result["ok"]),
        "claims": results,
        "errors": errors,
        "receipt": sha256_text(canonical_json(receipt_payload)),
        "receipt_payload": receipt_payload,
        "receipt_note": (
            "The receipt binds pack, claims, decision, tool calls, and check results; "
            "it does not prove the finding."
        ),
    }


def run_check(pack_path: Path, claims_path: Path, root: Path, tool_calls_path: Path = None) -> dict:
    pack = load_pack(pack_path)
    document = json.loads(claims_path.read_text(encoding="utf-8"))
    tool_calls = None
    if tool_calls_path is not None:
        tool_calls = json.loads(tool_calls_path.read_text(encoding="utf-8"))
    return check_document(pack, document, root, tool_calls=tool_calls)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check audit claims against an evidence pack")
    parser.add_argument("--pack", required=True)
    parser.add_argument("--claims", required=True)
    parser.add_argument("--root", default=".", help="Target source root for path:line refs")
    parser.add_argument("--tool-calls", help="JSON ledger of tool calls to bind into the receipt")
    parser.add_argument("--out")
    args = parser.parse_args(argv)

    try:
        result = run_check(
            Path(args.pack), Path(args.claims), Path(args.root),
            Path(args.tool_calls) if args.tool_calls else None,
        )
    except (ClaimError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
