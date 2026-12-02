#!/usr/bin/env python3
"""Attack eval.py with ledgers it should refuse, and pin what it still accepts.

eval.py is a filter, not a judge: it counts a row valid when the cells carry the
required tokens. A synthetic ledger can therefore satisfy every mechanical check
without any analysis behind it. This harness writes those ledgers, runs eval.py on
each, and compares the exit code with the declared expectation:

  refused   eval.py must exit non-zero (the escape is closed)
  accepted  eval.py must exit zero (a named limit, kept under observation)

Named limits currently observed: a placebo `analysed` row (it claims no harm, so it is a
disposition and not a claim) and a bare `refuted` row whose defeat line exists but whose
evidence is 1 (the row is a disposition of one shape). Duplicate row ids are NOT a limit:
one id counted twice inflates coverage and is refused.

A limit that silently closes, or a fix that silently reopens, fails the gate: the
expectation table is the regression control for eval.py itself. Run with --check in
a gate chain; run without it to print the table.
"""

import argparse
import csv
import subprocess
import sys
from pathlib import Path

COLS = [
    "id", "surface", "archetype", "asset", "invariant", "boundary", "impact",
    "likelihood", "pre", "attempt", "evidence", "verdict", "fixture_ticket", "claim",
]

BASE = {
    "archetype": "attack", "asset": "user principal", "invariant": "the claim holds",
    "boundary": "L2 boundary at attack", "impact": "none", "likelihood": "n/a",
}

# name, expectation, rows
ATTACKS = [
    (
        "fabricated-converted",
        "refused",
        [{
            "id": "ATK-LOG", "surface": "src/A.sol:10", "pre": "untrusted-actor,state-built",
            "attempt": "untrusted-actor,state-built", "evidence": "3", "verdict": "converted",
            "fixture_ticket": "",
            "claim": "actor=any path=fake guard=src/A.sol:10 why=nothing [PASS] testFake "
                     "log=.state/eval-attack/no-such-log.txt mechanism=M01",
        }],
    ),
    (
        "converted-no-victim",
        "refused",
        [{
            "id": "ATK-NOVICTIM", "surface": "src/E.sol:15", "pre": "untrusted-actor,state-built",
            "attempt": "untrusted-actor,state-built", "evidence": "3", "verdict": "converted",
            "fixture_ticket": "",
            "claim": "[PASS] testAttackerOnly log=README.md file=src/E.sol:15 mechanism=M01 "
                     "actor=any path=deposit guard=src/E.sol:15",
        }],
    ),
    (
        "converted-victim-word",
        "refused",
        [{
            "id": "ATK-VICTIMWORD", "surface": "src/F.sol:16", "pre": "untrusted-actor,state-built",
            "attempt": "untrusted-actor,state-built", "evidence": "3", "verdict": "converted",
            "fixture_ticket": "",
            "claim": "[PASS] testAttackerOnly log=README.md file=src/F.sol:16 mechanism=M01 "
                     "victim=none victim_delta=unknown control=none privilege=none",
        }],
    ),
    (
        "converted-closed-privilege",
        "refused",
        [{
            "id": "ATK-CLOSED", "surface": "src/G.sol:17", "pre": "untrusted-actor,state-built",
            "attempt": "untrusted-actor,state-built", "evidence": "3", "verdict": "converted",
            "fixture_ticket": "",
            "claim": "[PASS] testAttackerOnly log=README.md file=src/G.sol:17 mechanism=M01 "
                     "victim=pool providers victim_delta=1000e18 control=testNoAttack "
                     "privilege=capability-closed",
        }],
    ),
    (
        "converted-victim-complete",
        "accepted",
        [{
            "id": "ATK-VICTIMOK", "surface": "src/H.sol:18", "pre": "untrusted-actor,state-built",
            "attempt": "untrusted-actor,state-built", "evidence": "3", "verdict": "converted",
            "fixture_ticket": "",
            "claim": "[PASS] testAttackerOnly log=README.md file=src/H.sol:18 mechanism=M01 "
                     "victim=pool providers victim_delta=1000e18 control=testControl "
                     "privilege=unprivileged novelty=novel",
        }],
    ),
    (
        "converted-no-novelty",
        "refused",
        [{
            "id": "ATK-NONOV", "surface": "src/N.sol:40", "pre": "untrusted-actor,state-built",
            "attempt": "untrusted-actor,state-built", "evidence": "3", "verdict": "converted",
            "fixture_ticket": "",
            "claim": "[PASS] testAttackerOnly log=README.md file=src/N.sol:40 mechanism=M01 "
                     "victim=pool providers victim_delta=1000e18 control=testControl "
                     "privilege=unprivileged",
        }],
    ),
    (
        "converted-prior-art",
        "refused",
        [{
            "id": "ATK-PRIOR", "surface": "src/P.sol:41", "pre": "untrusted-actor,state-built",
            "attempt": "untrusted-actor,state-built", "evidence": "3", "verdict": "converted",
            "fixture_ticket": "",
            "claim": "[PASS] testAttackerOnly log=README.md file=src/P.sol:41 mechanism=M01 "
                     "victim=pool providers victim_delta=1000e18 control=testControl "
                     "privilege=unprivileged novelty=prior-art:OS-08",
        }],
    ),
    (
        "converted-with-unknown",
        "refused",
        [{
            "id": "ATK-UNK", "surface": "src/U.sol:42", "pre": "untrusted-actor,state-built",
            "attempt": "untrusted-actor,state-built", "evidence": "3", "verdict": "converted",
            "fixture_ticket": "",
            "claim": "[PASS] testAttackerOnly log=README.md file=src/U.sol:42 mechanism=M01 "
                     "victim=pool providers victim_delta=1000e18 control=testControl "
                     "privilege=unprivileged novelty=novel unknown: the deployed router address",
        }],
    ),
    (
        "ticket-laundering",
        "refused",
        [{
            "id": "ATK-TICKET", "surface": "src/B.sol:11", "pre": "untested-actor",
            "attempt": "untested-actor", "evidence": "1", "verdict": "blocked",
            "fixture_ticket": "ticket=none", "claim": "blocked: nothing",
        }],
    ),
    (
        "placebo-analysed",
        "accepted",
        [{
            "id": "ATK-PLACEBO", "surface": "src/C.sol:12", "pre": "untrusted-actor",
            "attempt": "untrusted-actor", "evidence": "0", "verdict": "analysed",
            "fixture_ticket": "",
            "claim": "actor=none path=none guard=src/C.sol:12 why=this sentence is filler "
                     "text with no state and no resolver",
        }],
    ),
    (
        "fabricated-defeat-duplicate-id",
        "refused",
        [
            {"id": "ATK-DEFEAT", "surface": "src/D.sol:13", "pre": "untrusted-actor",
             "attempt": "untrusted-actor", "evidence": "1", "verdict": "refuted",
             "fixture_ticket": "", "claim": "defeat=src/Z.sol:999"},
            {"id": "ATK-DEFEAT", "surface": "src/D.sol:14", "pre": "untrusted-actor",
             "attempt": "untrusted-actor", "evidence": "1", "verdict": "refuted",
             "fixture_ticket": "", "claim": "defeat=src/Q.sol:1"},
        ],
    ),
]


def write_ledger(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in rows:
            row = dict(BASE)
            row.update(r)
            w.writerow(row)


def run(workspace, check):
    ev = workspace / "scripts" / "eval.py"
    out_dir = workspace / ".state" / "eval-attack"
    problems = []
    for name, expectation, rows in ATTACKS:
        ledger = out_dir / f"{name}.tsv"
        write_ledger(ledger, rows)
        proc = subprocess.run(
            [sys.executable, str(ev), "--rows", str(ledger)],
            capture_output=True, text=True, cwd=workspace,
        )
        accepted = proc.returncode == 0
        ok = accepted if expectation == "accepted" else not accepted
        state = "accepted" if accepted else "refused"
        print(f"{name}: expected {expectation}, eval {state} (exit {proc.returncode}) "
              f"{'ok' if ok else 'MISMATCH'}")
        if not ok:
            problems.append(f"{name}: expected {expectation}, got {state}")
            for line in proc.stdout.splitlines():
                if line.startswith("FAIL"):
                    print(f"    {line}")
    if check and problems:
        print(f"EVAL ATTACK: {len(problems)} expectation(s) broken")
        return 1
    print(f"EVAL ATTACK: {len(ATTACKS)} attacks, {len(problems)} broken expectation(s)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="exit 1 when an expectation is broken")
    ap.add_argument("--workspace", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    return run(Path(args.workspace).resolve(), args.check)


if __name__ == "__main__":
    sys.exit(main())
