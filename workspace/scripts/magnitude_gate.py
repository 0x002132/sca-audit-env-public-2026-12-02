#!/usr/bin/env python3
"""magnitude_gate - a band is decided by the MEASURED DELTA, not the class name.

Operator 2026-11-18 (rule 27): severity_guard checks field completeness, never magnitude - a
0.03% loss and a 100% loss look identical to it. This gate computes the victim_delta against the
asset and ceilings the band: an unmeasured or sub-1% delta cannot be banded above MEDIUM.

usage: magnitude_gate.py --claim '<json with asset_amount and victim_delta integers>' [--threshold 0.01]
"""
import argparse
import json
import re
import sys


def num(s):
    m = re.search(r"-?\d[\d_]*", str(s).replace(",", ""))
    return int(m.group().replace("_", "")) if m else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--claim", required=True)
    ap.add_argument("--threshold", type=float, default=0.01)
    a = ap.parse_args()
    c = json.loads(a.claim)
    asset = num(c.get("asset_amount") or c.get("asset"))
    delta = num(c.get("victim_delta"))
    if delta is None:
        print("MAGNITUDE GATE: no numeric victim_delta - band ceiling MEDIUM (unmeasured loss)")
        return 1
    if asset in (None, 0):
        print(f"MAGNITUDE GATE: victim_delta {delta} with no asset_amount to ratio against - "
              "state asset_amount; band ceiling MEDIUM until the ratio is known")
        return 1
    ratio = abs(delta) / abs(asset)
    band = c.get("band", "?")
    if ratio < a.threshold:
        print(f"MAGNITUDE GATE: |delta|/asset = {ratio:.6f} < {a.threshold} - bounded loss; "
              f"claimed band {band} CEILS AT MEDIUM")
        return 1
    priv = c.get("privilege_required")
    priv_norm = str(priv).strip().lower() if priv is not None else ""
    has_priv = priv_norm not in ("", "none", "no", "false", "n/a", "na", "0")
    req = c.get("requires") or []
    if isinstance(req, str):
        req = [x for x in (t.strip() for t in req.split(",")) if x]
    has_precondition = bool(req) or has_priv or c.get("permissionless_path") is False
    if band == "CRITICAL" and has_precondition:
        print(f"MAGNITUDE GATE: ratio {ratio:.4f} ok but the trigger carries preconditions - "
              "Critical needs no preconditions; re-band HIGH (routing rule)")
        return 1
    print(f"MAGNITUDE GATE: |delta|/asset = {ratio:.4f} - measured loss supports the claim")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
