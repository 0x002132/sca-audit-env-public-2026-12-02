#!/usr/bin/env python3
"""Is this ledger written under the CURRENT row contract, or an older one?

A claim produced before the converted-row contract gained the victim half and the
novelty marker was never gate-checked by today's rules.  Re-reading it as a
current claim measures the old contract, not the target.  This script asks the
gate itself (`scripts/eval.py`) which rows it refuses today, so the answer cannot
drift from the contract the way a second copy of the rules would.

Usage:
    python3 scripts/ledger_currency.py --run audits/<run>
    python3 scripts/ledger_currency.py --sweep-root audits
    python3 scripts/ledger_currency.py --run audits/<run> --check
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from glob import glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import eval as E  # noqa: E402

ROW_ID = re.compile(r"row \d+ \[([^\]]+)\]")


def run_report(run: str) -> dict:
    path = os.path.join(run, "COVERAGE.tsv")
    if not os.path.isfile(path):
        return {"run": run, "ok": False, "error": "no COVERAGE.tsv"}
    rows, head = E.load(path)
    if rows is None:
        return {"run": run, "ok": False, "error": f"header missing a contract column: {head}"}
    st, bad, closed, _cov, _nov = E.check(rows)
    refused = {m.group(1) for m in (ROW_ID.match(b) for b in bad) if m}
    verdicts = {r["id"]: (r.get("verdict") or "").strip().lower() for _n, r in rows}
    converted = [rid for rid, v in verdicts.items() if v == "converted"]
    converted_refused = [rid for rid in converted if rid in refused]
    return {
        "run": run,
        "rows": len(rows),
        "valid": closed,
        "refused": len(refused),
        "converted": len(converted),
        "converted_refused": len(converted_refused),
        "converted_refused_ids": converted_refused[:8],
        "samples": bad[:5],
        "ok": not converted_refused,
    }


def runs_under(root: str) -> list[str]:
    return sorted({os.path.dirname(p) for p in glob(os.path.join(root, "*", "COVERAGE.tsv"))})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", help="run directory with COVERAGE.tsv")
    ap.add_argument("--sweep-root", help="directory holding run subdirectories, e.g. audits")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 when a converted row is refused by today's gate")
    a = ap.parse_args()
    if not a.run and not a.sweep_root:
        ap.error("give --run or --sweep-root")
    targets = [a.run] if a.run else runs_under(a.sweep_root)
    bad = 0
    for run in targets:
        rep = run_report(run)
        if "error" in rep:
            print(f"{run}: {rep['error']}")
            if a.check:
                bad += 1
            continue
        if rep["converted_refused"]:
            flag = "LEGACY-CLAIM"
        elif rep["refused"]:
            flag = "PARTIAL"
        else:
            flag = "CURRENT"
        print(f"{run}: {flag} rows={rep['rows']} valid={rep['valid']} refused={rep['refused']} "
              f"converted={rep['converted']} converted_refused={rep['converted_refused']}")
        for rid in rep["converted_refused_ids"]:
            print(f"  converted row refused by today's gate: {rid}")
        for s in rep["samples"]:
            print(f"  {s}")
        if a.check and not rep["ok"]:
            bad += 1
    if a.check:
        print("ledger_currency: OK" if not bad
              else f"REFUSED: {bad} run(s) carry a converted claim the current contract never checked")
        return 0 if not bad else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
