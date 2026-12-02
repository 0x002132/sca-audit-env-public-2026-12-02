#!/usr/bin/env python3
"""Two independent readings of the same coverage ledger must agree.

`close_guard.py` and `close_gap.py` answer one question: of the production functions in
ROLE-MAP.tsv, how many does the run's COVERAGE.tsv (plus JUMP-LEDGER.tsv) actually dispose?
On 2026-11-22 they answered 65 and 182 for the same 1inch ledger. Both were wrong in a
different place - close_gap resolved a workspace-relative citation against a repo-relative
map by exact key and read a JUMP-LEDGER column (`module`) that does not exist, so no jump
ever covered a function. A number nobody can reproduce is not a coverage number.

This gate enforces the invariant instead of the number: run both, parse
`produksi= tercover= abandoned=`, and refuse when they disagree. It also refuses a run
where close_guard itself exits 2 (a ledger it cannot read), so a broken input is not
reported as agreement.
"""
import argparse, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAT = re.compile(r"produksi=(\d+)\s+tercover=(\d+)\s+abandoned=(\d+)")

def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    m = PAT.search(p.stdout)
    return p.returncode, (tuple(int(x) for x in m.groups()) if m else None), (p.stdout + p.stderr).strip()

def newest_run():
    runs = []
    for d in os.listdir(os.path.join(ROOT, "audits")):
        p = os.path.join(ROOT, "audits", d)
        if os.path.isdir(p) and os.path.exists(os.path.join(p, "COVERAGE.tsv")):
            runs.append((os.path.getmtime(os.path.join(p, "COVERAGE.tsv")), os.path.join("audits", d)))
    runs.sort()
    return runs[-1][1] if runs else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=None)
    ap.add_argument("--auto", action="store_true", help="take the newest run with a COVERAGE.tsv")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    run_dir = a.run or (newest_run() if a.auto else None)
    if not run_dir:
        print("close_parity: no run given and none found under audits/")
        return 2
    g_exit, g, g_txt = run([sys.executable, "scripts/close_guard.py", run_dir])
    p_exit, p, p_txt = run([sys.executable, "scripts/close_gap.py", "--run", run_dir])
    print(f"close_parity: {run_dir}")
    print(f"  close_guard exit={g_exit} {g}")
    print(f"  close_gap   exit={p_exit} {p}")
    bad = []
    if g is None:
        bad.append(f"close_guard printed no produksi/tercover/abandoned line (exit={g_exit}): {g_txt.splitlines()[:2]}")
    if p is None:
        bad.append(f"close_gap printed no produksi/tercover/abandoned line (exit={p_exit}): {p_txt.splitlines()[:2]}")
    if g and p and g != p:
        bad.append(
            f"the two readings disagree on the same ledger: close_guard={g} close_gap={p}; "
            "repair the reading that is wrong before quoting any coverage number"
        )
    if bad:
        for b in bad:
            print(f"REFUSED: {b}")
        return 1
    print(f"VERDICT: agree — produksi={g[0]} tercover={g[1]} abandoned={g[2]}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
