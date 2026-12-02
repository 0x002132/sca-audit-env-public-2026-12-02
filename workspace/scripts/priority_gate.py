#!/usr/bin/env python3
"""priority_gate — critical and high only; medium, low and info are parked.

  priority_gate.py --claims audits/<run>/CLAIMS.tsv [--min 4] [--json]
  priority_gate.py --run audits/<run> [--min 4] [--park]

CLAIMS.tsv columns: file, line, score, claim (score 5..1 = critical..info).
Exit 1 when an active row scores below --min. `--park` writes
`CLAIMS.parked.tsv` with the rows below the floor and rewrites CLAIMS.tsv with
the rest; without --park the file is never modified.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BANDS = {5: "critical", 4: "high", 3: "medium", 2: "low", 1: "info"}


def load(p: Path) -> tuple[list[str], list[list[str]]]:
    rows = [l for l in p.read_text(errors="replace").splitlines() if l.strip()]
    if not rows:
        return ["file", "line", "score", "claim"], []
    head = rows[0].split("\t")
    return head, [r.split("\t") for r in rows[1:]]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--claims")
    ap.add_argument("--run")
    ap.add_argument("--min", type=int, default=4)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--park", action="store_true")
    a = ap.parse_args()
    if not a.claims and not a.run:
        print("need --claims or --run", file=sys.stderr)
        return 2
    p = Path(a.claims) if a.claims else Path(a.run) / "CLAIMS.tsv"
    if not p.is_file():
        print(f"FAIL no claims file {p}", file=sys.stderr)
        return 1
    head, rows = load(p)
    if "score" not in head:
        print(f"FAIL {p} has no score column", file=sys.stderr)
        return 1
    si = head.index("score")
    counts = {b: 0 for b in BANDS.values()}
    low, bad = [], []
    for r in rows:
        if len(r) <= si:
            bad.append(r)
            continue
        try:
            s = int(float(r[si]))
        except ValueError:
            bad.append(r)
            continue
        counts[BANDS.get(s, "info")] = counts.get(BANDS.get(s, "info"), 0) + 1
        if s < a.min:
            low.append((s, r))
    facts = {"claims": str(p), "rows": len(rows), "floor": a.min,
             "bands": counts, "below_floor": len(low), "malformed": len(bad)}
    if a.park and low:
        kept = [r for s, r in zip([int(float(x[si])) for x in rows if len(x) > si], rows) if s >= a.min]
        (p.parent / "CLAIMS.parked.tsv").write_text(
            "\t".join(head) + "\n" + "\n".join("\t".join(r) for _, r in low) + "\n")
        p.write_text("\t".join(head) + "\n" + "\n".join("\t".join(r) for r in kept) + "\n")
        facts["parked"] = len(low)
        low = []
    ok = not low and not bad
    if a.json:
        print(json.dumps(facts | {"fail": [
            {"score": s, "file": r[0], "line": r[1] if len(r) > 1 else "?",
             "claim": (r[3][:80] if len(r) > 3 else "")} for s, r in low] + [
            {"malformed": r[:3]} for r in bad]}, indent=2))
    else:
        print(f"claims={p} rows={len(rows)} floor={a.min} "
              f"critical={counts['critical']} high={counts['high']} "
              f"medium={counts['medium']} low={counts['low']} info={counts['info']} "
              f"below_floor={len(low)} malformed={len(bad)} "
              f"parked={facts.get('parked', 0)}")
        for s, r in low[:10]:
            print(f"  PARK {BANDS.get(s, 'info')} {r[0]}:{r[1] if len(r) > 1 else '?'} — below floor {a.min}")
        for r in bad[:5]:
            print(f"  FAIL malformed row {r[:3]}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
