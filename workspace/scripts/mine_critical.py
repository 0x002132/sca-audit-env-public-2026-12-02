#!/usr/bin/env python3
"""mine_critical — turn the critical slice of the corpus into skill candidates.

Reads only through `audit_brain.py prior-art` (never raw SQL). For each mechanism
term it records total matches and CRITICAL matches, then marks whether a skill
already covers that mechanism.

Usage:
  mine_critical.py            # table to stdout
  mine_critical.py --write    # also write docs/data/critical-terms.tsv
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRAIN = ROOT / "scripts" / "audit_brain.py"
COVERED_BY = {
    "reentrancy": None,
    "access control": None,
    "signature": None,
    "replay": None,
    "oracle": "M01",
    "liquidation": "M11",
    "first depositor": "M05",
    "share inflation": "M04",
    "fee-on-transfer": "M15",
    "donation": "M05",
    "precision": "M07",
    "rounding": "M07",
    "decimal": "M07",
    "pause": "M12",
    "upgrade": "M22",
    "delegatecall": None,
    "initialization": None,
    "front-run": "M02",
    "sandwich": "M02",
    "slippage": "M03",
    "deadline": "M02",
    "mint": "M26",
    "burn": "M26",
    "collateral": "M09",
    "bad debt": "M10",
    "accrual": "M14",
    "interest": "M14",
    "chain id": "M19",
    "nonce": "M19",
    "permit": "M18",
    "erc20": "M15",
    "allowance": "M18",
    "transfer hook": None,
    "callback": "M17",
    "gas": "M20",
    "loop": "M20",
    "denial": "M20",
}
EXTRA = ["reentrancy", "access control", "signature", "replay", "delegatecall",
         "initialization", "transfer hook", "erc777", "permit"]


def query(term: str) -> dict | None:
    proc = subprocess.run(
        [sys.executable, str(BRAIN), "prior-art", "--query", term,
         "--runtime", "evm", "--mode", "all", "--limit", "1"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None


def main() -> int:
    terms: list[str] = []
    man = ROOT / "config" / "defi-mechanisms.tsv"
    for line in man.read_text().splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) > 8 and cols[8].strip():
            terms.append(cols[8].strip())
    for t in EXTRA:
        if t not in terms:
            terms.append(t)

    rows = []
    for term in terms:
        data = query(term)
        if not data:
            rows.append((term, 0, 0, "", "query-failed"))
            continue
        crit = int((data.get("impact_counts") or {}).get("CRITICAL", 0))
        rows.append((term, int(data.get("match_count", 0)), crit,
                     COVERED_BY.get(term) or "", "covered" if COVERED_BY.get(term) else "gap"))
    rows.sort(key=lambda r: (-r[2], -r[1]))

    if "--write" in sys.argv:
        out = ROOT / "docs" / "data" / "critical-terms.tsv"
        out.parent.mkdir(parents=True, exist_ok=True)
        body = ["term\ttotal\tcritical\tmechanism\tstate"]
        body += [f"{t}\t{n}\t{c}\t{m}\t{s}" for t, n, c, m, s in rows]
        out.write_text("\n".join(body) + "\n")
        print(f"wrote {out} rows={len(rows)}")

    print(f"{'term':28} {'total':>7} {'critical':>9} {'mech':>6} state")
    for t, n, c, m, s in rows:
        print(f"{t:28} {n:7d} {c:9d} {m:>6} {s}")
    gaps = [r for r in rows if r[4] == "gap" and r[2] >= 20]
    print(f"\nterms={len(rows)} gaps_with_>=20_critical={len(gaps)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
