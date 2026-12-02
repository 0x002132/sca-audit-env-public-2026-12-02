#!/usr/bin/env python3
"""design_gate - a claim must answer the venue's design questions before it is accepted
(operator 2026-11-18, from the triage reasoning that closed the rate-window family):
dampers enabled?, model-consequence or code-defect?, structural or race?, pair in-bounds?,
trigger inside the design's beneficiary set? Refuses a package without design.md answers.

usage: design_gate.py --package .dsh/findings/<program>/<finding>
"""
import argparse
import os
import re
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", required=True)
    a = ap.parse_args()
    p = os.path.join(a.package, "design.md")
    if not os.path.exists(p):
        print("DESIGN GATE: missing design.md - answer five questions: dampers+enabled?, "
              "model-consequence or code-defect?, structural-or-race?, pair-in-bounds?, beneficiary-set?")
        return 1
    t = open(p, errors="ignore").read().lower()
    need = {"dampers": r"damper", "enabled-state": r"enabled|disabled|not enabled",
            "model-vs-defect": r"model|by.design|code defect|implementation",
            "structural-or-race": r"structural|race|front.run",
            "pair-in-bounds": r"bound|limit|inside",
            "beneficiary": r"beneficiar|holder|recipient",
            "ontology-owned-or-never-owed": r"never enrolled|never owed|never owned|opportunity|owned|owed",
            "agency-over-ordering": r"imposed|self.controlled|their own|third party|ordering",
            "flow-binding-and-recovery": r"event|bind|delegate|explicit|recovery|re.delegate|documented"}
    missing = [k for k, rx in need.items() if not re.search(rx, t)]
    if missing:
        print("DESIGN GATE: design.md missing answers for: " + ", ".join(missing))
        return 1
    print("DESIGN GATE: all five design questions answered")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
