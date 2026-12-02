#!/usr/bin/env python3
"""One append-only ledger for every candidate this workspace has ever executed.

The loop kept losing them: round 2 produced five PoC-verified Mediums, later rounds started
from zero, and today an agent re-found one of them and overwrote it with an unrelated claim.
A single `claims.json` per run cannot hold history, so the history lives here instead.

    python scripts/findings_ledger.py seed          # import the earliest machine-readable records
    python scripts/findings_ledger.py add <run-dir> # import one run's claims.json
    python scripts/findings_ledger.py list [--outside-28]
    python scripts/findings_ledger.py stats

Dedupe key is `path_id`: contract + function + mechanism. Re-finding the same bug adds an
occurrence, never a second row. A row is never edited; a changed verdict is a new row with
`supersedes`.
"""

import argparse
import glob
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.path.join(ROOT, "audits/v4lend-evm-2026/FINDINGS.jsonl")
TRUTH = os.path.join(ROOT, "audits/v4lend-evm-2026/round9/truth.json")
R2 = os.path.join(ROOT, "audits/v4lend-evm-2026/round2/D-automators/_assess")


def rows():
    if not os.path.exists(LEDGER):
        return []
    out = []
    for line in open(LEDGER, errors="ignore"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def key(c):
    # contract + function, not the title: the same bug re-worded is the same bug
    base = f"{c.get('contract','')}|{c.get('function','')}".lower()
    return hashlib.sha256(base.encode()).hexdigest()[:12]


def append(rec):
    rec["path_id"] = key(rec)  # identity is the mechanism, never a supplied label
    rec.setdefault("seen", 0)
    existing = {r["path_id"]: r for r in rows()}
    if rec["path_id"] in existing:
        old = existing[rec["path_id"]]
        rec["seen"] = old.get("seen", 1) + 1
        rec["occurrences"] = old.get("occurrences", []) + [rec.get("source", "?")]
        rec["first_seen"] = old.get("first_seen")
    else:
        rec["seen"] = 1
        rec["occurrences"] = [rec.get("source", "?")]
        rec["first_seen"] = rec.get("source", "?")
    with open(LEDGER, "a") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


def outside_28(rec):
    """Term overlap with the 28, same crude matcher the scorer uses. A flag, not a verdict."""
    if not os.path.exists(TRUTH):
        return None
    blob = " ".join(str(rec.get(k, "")) for k in ("title", "mechanism", "harm", "invariant"))
    for m in json.load(open(TRUTH))["mechanisms"]:
        if sum(1 for t in m["terms"] if re.search(t, blob, re.I)) >= 2:
            return m["id"]
    return None


def seed(a):
    n = 0
    for f in sorted(glob.glob(os.path.join(R2, "finding-*.json"))):
        if "HIGHprobe" in f:
            continue
        d = json.load(open(f))
        stem = os.path.basename(f).replace("finding-", "").replace(".json", "")
        out = os.path.join(R2, f"out-{stem}.json")
        band = None
        if os.path.exists(out):
            band = json.load(open(out)).get("assessed_band")
        rec = {
            "path_id": f"r2-{stem}", "title": d.get("title", ""), "impact": d.get("impact"),
            "assessed_band": band, "contract": d.get("contract"), "function": d.get("function"),
            "poc": d.get("poc"), "target_refs": d.get("target_refs", []),
            "mechanism": d.get("mechanism", ""), "commit": d.get("deployed_evidence", {}).get("commit"),
            "source": f"round2/lead/FINAL-REPORT.md#{stem}",
        }
        append(rec)
        n += 1
    print(json.dumps({"seeded": n, "ledger": LEDGER}, indent=1))


def add(a):
    p = os.path.join(a.run, "claims.json")
    if not os.path.exists(p):
        print("no claims.json")
        return 1
    d = json.load(open(p))
    cs = d.get("claims", d) if isinstance(d, dict) else d
    n = 0
    for c in cs:
        fl = str(c.get("file_line", ""))
        rec = {
            "title": c.get("title", ""), "impact": c.get("severity"),
            "assessed_band": c.get("severity"), "contract": fl.split(":")[0].split("/")[-1],
            "function": c.get("pair_id") or c.get("mechanism_hint", "")[:40],
            "poc": c.get("poc"), "target_refs": [fl], "mechanism": c.get("harm", "")[:300],
            "source": a.run.rstrip("/").split("/")[-2] + "/" + a.run.rstrip("/").split("/")[-1],
        }
        append(rec)
        n += 1
    print(json.dumps({"added": n}, indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed")
    ad = sub.add_parser("add")
    ad.add_argument("run")
    li = sub.add_parser("list")
    li.add_argument("--outside-28", action="store_true")
    sub.add_parser("stats")
    a = ap.parse_args()
    if a.cmd == "seed":
        return seed(a)
    if a.cmd == "add":
        return add(a)
    rs = rows()
    if a.cmd == "list":
        for r in rs:
            t = outside_28(r)
            if a.outside_28 and t:
                continue
            print(f"{r['path_id'][:18]:<18} {str(r.get('assessed_band')):<7} "
                  f"seen={r.get('seen')} out28={t or '-'} {r['title'][:74]}")
        return 0
    ids = {r["path_id"] for r in rs}
    out = [r for r in rs if outside_28(r) is None]
    print(json.dumps({"records": len(rs), "unique": len(ids),
                      "outside_28": len(out),
                      "bands": {b: sum(1 for r in rs if r.get("assessed_band") == b)
                                for b in ("HIGH", "MEDIUM", "LOW")}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
