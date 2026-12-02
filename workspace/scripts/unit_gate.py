#!/usr/bin/env python3
"""unit_gate - a unit's artifacts pass the battery BEFORE the unit is accepted (operator
2026-11-18, agent-experience + rule 27): the door-runner protects the Lead's rounds; this gate
protects the SUB-AGENTS' output. Run on a findings package (or any report+trace pair).

usage: unit_gate.py --package <dir with report.md + output.txt|trace.txt>  OR  --report R --trace T
Checks (in order): files present | output_verbatim_check | magnitude inputs present | hedge-free.
Exit 1 on the first failure. A unit whose package fails here is not accepted, whatever it says.
"""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(name, args):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", name)] + args,
                       capture_output=True, text=True, timeout=60)
    tail = (r.stdout or r.stderr).strip().splitlines()
    print(f"[{name} exit={r.returncode}] {tail[-1] if tail else ''}")
    return r.returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--package")
    ap.add_argument("--report")
    ap.add_argument("--trace")
    a = ap.parse_args()
    rep, trc = a.report, a.trace
    if a.package:
        rep = os.path.join(a.package, "report.md")
        trc = next((os.path.join(a.package, f) for f in ("output.txt", "trace.txt")
                    if os.path.exists(os.path.join(a.package, f))), None)
        pocs = [f for f in os.listdir(a.package) if f.startswith("poc") or f.startswith("PoC")]
        print(f"[package] report={'ok' if os.path.exists(rep) else 'MISSING'} "
              f"trace={'ok' if trc else 'MISSING'} poc={pocs or 'MISSING'}")
        if not (os.path.exists(rep) and trc and pocs):
            return 1
    if not (rep and trc and os.path.exists(rep) and os.path.exists(trc)):
        print("unit_gate: missing report or trace")
        return 1
    if run("output_verbatim_check.py", ["--report", rep, "--trace", trc]):
        return 1
    if run("hedge_lint.py", [rep]):
        return 1
    if a.package and run("novelty_gate.py", ["--package", a.package]):
        return 1
    if a.package and run("design_gate.py", ["--package", a.package]):
        return 1
    # root cause must embed the vulnerable source verbatim (a code fence), not paraphrase
    import re as _re
    _s = open(rep, errors="ignore").read()
    _rc = _re.search(r"## Root Cause\n(.*?)(\n## |\Z)", _s, _re.S)
    if _rc and "```" not in _rc.group(1):
        print("[root-cause-verbatim] FAIL: Root Cause quotes file:line but embeds no code fence - "
              "the vulnerable source verbatim is required")
        return 1
    print("UNIT GATE: package accepted (verbatim Output, hedge-free)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
