#!/usr/bin/env python3
"""Build a blind benchmark list from the corpus: the GitHub repo behind each HIGH/CRITICAL
finding, so a sub-auditor can be pointed at real code without being told anything.

    python scripts/corpus_repos.py --out .dsh/audit-data/REPO-BENCH.tsv

Every row is (repo, protocol, high_crit_findings, sample ids). The scoring key is the corpus
entries for that repo: a run is scored on whether it finds any of them, never told they exist.
"""

import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAIN = os.path.join(ROOT, "scripts", "audit_brain.py")
SIGNALS = [  # the promoted triggers from skillgen; each is a wide net over real reports
    "share inflation", "stale accounting", "return value ignored", "flash loan", "locked funds",
    "read only reentrancy", "cross function", "donation", "access control", "signature replay",
    "sweep", "rounding down", "liquidation", "bad debt", "unchecked return", "oracle",
]
LINK = re.compile(r"https?://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)")
SKIP = {"ethereum", "solidity", "openzeppelin", "foundry-rs", "transmissions11", "smartcontractkit"}


def run(args):
    p = subprocess.run(["python", BRAIN] + args, capture_output=True, text=True, cwd=ROOT)
    try:
        return json.loads(p.stdout)
    except Exception:
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    seen, repos = set(), {}
    for sig in SIGNALS:
        d = run(["prior-art", "--query", sig, "--runtime", "evm", "--mode", "all", "--limit", "10"])
        for f in d.get("top_findings", []):
            fid = str(f.get("finding_id"))
            if f.get("impact") not in ("HIGH", "CRITICAL") or fid in seen:
                continue
            seen.add(fid)
            body = run(["finding", "--id", fid, "--max-chars", "4000"]).get("content", "")
            for org, repo in LINK.findall(body):
                if org.lower() in SKIP or repo.lower().endswith((".git",)):
                    continue
                key = f"{org}/{repo}"
                r = repos.setdefault(key, {"protocols": set(), "ids": [], "impacts": set()})
                r["protocols"].add(str(f.get("protocol", ""))[:60])
                r["ids"].append(fid)
                r["impacts"].add(f["impact"])
    rows = sorted(repos.items(), key=lambda kv: -len(kv[1]["ids"]))
    with open(os.path.join(ROOT, a.out), "w") as fh:
        fh.write("repo\tprotocol\thigh_crit\tsample_ids\n")
        for key, r in rows:
            fh.write(f"{key}\t{'; '.join(sorted(r['protocols']))}\t{len(r['ids'])}\t{','.join(r['ids'][:5])}\n")
    print(json.dumps({"findings_scanned": len(seen), "repos": len(rows),
                      "out": a.out, "top": [k for k, _ in rows[:8]]}, indent=1))


if __name__ == "__main__":
    sys.exit(main())
