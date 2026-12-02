#!/usr/bin/env python3
"""move_scan.py - standalone Move map (thin wrapper over repo_scan.py).

Reproduces the Move-only view of the canonical scan: modules, structs
(object state), functions, entry points, capability requirements, call edges,
flows, events, and invariant candidates. repo_scan.py remains the single
source of truth; this wrapper exists for quick Move-focused inspection.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from repo_scan import build_scan  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    scan = build_scan(Path(args.source).resolve(), include_vendor=False, max_flows=2000)
    move = scan["move"]
    payload = {
        "schema": "move-scan/2",
        "source_root": scan["source_root"],
        "commit": scan["commit"],
        "totals": scan["totals"],
        "coverage": {k: v for k, v in scan["coverage"].items() if k.startswith("move_") or k in {"files_scanned", "flow_truncated"}},
        "layers": scan["layers"],
        "entry_points": move["entry_points"],
        "capabilities": move["capabilities"],
        "math_sites": move["math_sites"],
        "oracle_sites": move["oracle_sites"],
        "friend_declarations": move["friend_declarations"],
        "flows": scan["flows"],
        "call_edges": scan["call_edges"],
        "invariant_candidates": scan["invariant_candidates"],
        "scan_sha256": scan["sha256"],
        "limitations": scan["limitations"],
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
    print(json.dumps({k: payload["totals"][k] for k in
                      ("files", "modules", "functions", "entry_functions", "flows", "events", "invariant_candidates")}, indent=1))


if __name__ == "__main__":
    main()