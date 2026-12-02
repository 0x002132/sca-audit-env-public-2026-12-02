#!/usr/bin/env python3
"""venue_gate — the rejection knowledge, applied to a claim before it is submitted.

Why this exists (operator rule, 2026-11-17): the workspace gates measured validity and the
venue still closed comparable findings. The venue's own invalid findings and their reasons
(config/venue-rejections.tsv) are the missing gate: a claim is checked against every past
rejection BEFORE it leaves the room, and the output names the past case it is nearest to.

Run it twice: at audit start (against the hypotheses, to aim where the venue does not kill)
and at audit finish (against each candidate, before submission).

usage: venue_gate.py --claim claim.json | --run audits/<run> [--start]
       venue_gate.py --premises --file claim.json
exit 0 = no rejection pattern matches; exit 1 = at least one pattern matches (the claim
carries the same shape as a past kill; the row must show why it survives).

--premises enforces the three premises the nado/ember/cetus triage set killed every row on
(2026-11-22): the claim JSON must answer instance (do the composed states coexist in the
deployment?), surface (who enforces the missing check, on-chain or a trusted off-chain
component?) and scope (is the site inside the program's repo/files and not a documented
accepted risk?). exit 2 = a premise is missing, exit 1 = a premise is still unproven,
exit 0 = the triad is answered.
"""
import argparse, csv, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(ROOT, "config", "venue-rejections.tsv")

# pattern -> the check on the claim text
CHECKS = {
 "maker-side-composition": lambda c: bool(re.search(r"maker|author of (the )?program|ships the", c, re.I)) and not re.search(r"victim (is|signs) (a )?(third|passive|holder)", c, re.I),
 "maker-side-configuration": lambda c: bool(re.search(r"configur|deviates from the documented|signed the (order|parameter)", c, re.I)) and not re.search(r"victim signs nothing|victim holds no role", c, re.I),
 "victim-is-the-signer": lambda c: bool(re.search(r"victim (is|signs|signed)", c, re.I)) and not re.search(r"victim signs nothing", c, re.I),
 "dos-without-fund-loss": lambda c: bool(re.search(r"denial|freeze|revert|blocked|DoS", c, re.I)) and not re.search(r"loss|delta|pays|paid|wei|USD", c, re.I),
 "needs-unusual-precondition": lambda c: bool(re.search(r"needs |requires a |only when |unmeasured", c, re.I)) and not re.search(r"normal operation|routine", c, re.I),
 "fee-works-as-designed": lambda c: bool(re.search(r"fee.*(works|accumulate|as designed)|by design", c, re.I)) and not re.search(r"victim", c, re.I),
 "operator-owned-value": lambda c: bool(re.search(r"protocol-owned|operator (own|revenue)|admin-only", c, re.I)),
 "harm-is-dust": lambda c: bool(re.search(r"below one base|dust|per action exceeds", c, re.I)),
 "design-intent": lambda c: bool(re.search(r"documented (composition|pattern)|intentional|deviates from the documented", c, re.I)) and not re.search(r"contradicts the doc|the doc promises", c, re.I),
 "third-party-delta-not-established": lambda c: bool(re.search(r"the caller (itself|is the)|no third-party", c, re.I)),
}

def load_catalog():
    return list(csv.DictReader(open(CATALOG, newline="", encoding="utf-8"), delimiter="\t"))

PREMISE_KEYS = ("instance", "surface", "scope", "novelty")
PREMISE_QUESTIONS = {
    "instance": "do the two states the claim composes coexist in the deployed architecture (same chain, same instance, same time)?",
    "surface": "is the missing check enforced on-chain, or by a trusted off-chain component the program keeps out of scope?",
    "scope": "is the site inside the program's listed repo and files, and not covered by a documented accepted risk?",
    "novelty": "does the claim name the nearest known or closed family and state the root difference, with the sources checked?",
}
UNPROVEN = re.compile(r"unproven|unchecked|unknown|not (checked|verified|deployed|confirmed)|assume|tbd|n/?a", re.I)

def check_premises(path):
    if not path or not os.path.exists(path):
        print("venue_gate: --premises needs --file <claim.json>"); return 2
    try:
        claim = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        print(f"venue_gate: unreadable claim: {e}"); return 2
    missing = [k for k in PREMISE_KEYS if not isinstance(claim.get(k), str) or not claim.get(k).strip()]
    if missing:
        print("venue_gate: REFUSED — premise missing: " + ", ".join(missing))
        for k in PREMISE_KEYS:
            print(f"  {k}: {PREMISE_QUESTIONS[k]}")
        return 2
    unproven = [k for k in PREMISE_KEYS if UNPROVEN.search(claim[k])]
    if unproven:
        print("venue_gate: REFUSED — premise still unproven: " + ", ".join(unproven))
        for k in unproven:
            print(f"  {k}: {PREMISE_QUESTIONS[k]}")
        return 1
    print("venue_gate: premise quad answered (instance, surface, scope, novelty)"); return 0

def check_claim(text, catalog):
    hits = []
    for row in catalog:
        fn = CHECKS.get(row["reason_class"])
        if fn and fn(text):
            hits.append(row)
    return hits

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--claim")
    ap.add_argument("--file")
    ap.add_argument("--run")
    ap.add_argument("--start", action="store_true")
    ap.add_argument("--premises", action="store_true")
    a = ap.parse_args()
    catalog = load_catalog()
    if a.premises:
        return check_premises(a.file)
    if a.run:
        cov = os.path.join(ROOT, a.run, "COVERAGE.tsv")
        tri = os.path.join(ROOT, a.run, "TRIAGE.tsv")
        targets = []
        for p in (cov, tri):
            if os.path.exists(p):
                for r in csv.DictReader(open(p, newline="", encoding="utf-8"), delimiter="\t"):
                    blob = " ".join(str(v) for v in r.values())
                    if any(k in blob for k in ("converted", "candidate")):
                        targets.append((r.get("id", "?"), blob))
        if not targets:
            print(f"venue_gate: no converted/candidate rows in {a.run}")
            return 0
    else:
        raw = a.claim or (open(a.file, encoding="utf-8").read() if a.file else "")
        if not raw:
            print(__doc__); return 0
        targets = [("claim", raw)]
    worst = 0
    for cid, text in targets:
        hits = check_claim(text, catalog)
        if hits:
            worst = 1
            print(f"{cid}: NEAR-REJECT ({len(hits)} pattern) — the row must show why it survives:")
            for r in hits:
                print(f"  {r['id']} [{r['verdict']}] {r['reason_class']}: {r['reason'][:110]}")
        else:
            print(f"{cid}: clear of all {len(catalog)} past rejection patterns")
    return worst

if __name__ == "__main__":
    raise SystemExit(main())
