#!/usr/bin/env python3
"""severity_guard — the reference implementation of the band 4-5 claim check.

One implementation: the dsh plugin and the MCP server both run this script, so a
rule change lands in one place. The rule is AGENTS.md's severity discipline: a
CRITICAL/HIGH claim needs an asset at risk and its owner, an actor, a permissionless
path in one transaction, a harm that is a value or authority delta (not a revert or
a blocked sequence), file:line or an executed command as evidence, mechanism=M<n>
from config/defi-mechanisms.tsv, and a negative control.

usage: severity_guard.py --claim '<json>' | --file claim.json
"""
import argparse
import json
import re
import sys

PRIV = re.compile(r"\b(owner|admin|administrator|operator|guardian|governance|timelock|multisig|keeper|relayer|manager|curator|strategist|privileged)\b", re.I)
REVERT = re.compile(r"^(revert|reverts|reverting|fails?|failing|blocked|cannot (call|execute)|gas|dos)\b", re.I)
THIRD = re.compile(r"third[- ]?party|other users?|other lps?|other holders?|integrator|downstream|referrer|treasury", re.I)
SELFISH = re.compile(r"^(attacker|self|the caller)$", re.I)
EV = re.compile(r"[A-Za-z0-9_./-]+\.(sol|move|rs|go|ts|js|py|cairo)\s*:\s*\d+")
MECH = re.compile(r"^M\d{2}$")


def check(c: dict) -> list:
    r = []
    band = str(c.get("band") or "").upper()
    if band not in ("CRITICAL", "HIGH"):
        return [f"band {band or '(none)'} — guard does not apply"]
    asset, actor = str(c.get("asset") or ""), str(c.get("actor") or "")
    path, harm = str(c.get("path") or ""), str(c.get("harm") or "")
    ev, mech, ctl = str(c.get("evidence") or ""), str(c.get("mechanism") or ""), str(c.get("control") or "")
    if not asset:
        r.append("no asset")
    if not actor:
        r.append("no actor")
    if not path:
        r.append("no permissionless path")
    if not harm:
        r.append("no harm")
    elif REVERT.match(harm):
        r.append("harm is a revert/precondition (rule 23)")
    if not ev:
        r.append("no evidence")
    elif not EV.search(ev) and "exit=" not in ev:
        r.append("evidence is not file:line or exit=")
    if not mech:
        r.append("no mechanism=M<n>")
    elif not MECH.match(mech):
        r.append(f"mechanism {mech!r} is not an id from config/defi-mechanisms.tsv")
    if not ctl:
        r.append("no negative control")
    hit = PRIV.search(f"{actor} {path}")
    if hit and c.get("privilege_required") is not True:
        r.append(f'privileged role "{hit.group(0)}": needs privilege_required + role path')
    victim = str(c.get("victim") or "")
    if not victim:
        r.append("no victim")
    elif SELFISH.match(victim):
        r.append("victim is the actor")
    elif THIRD.search(victim) and not str(c.get("victim_delta") or "").strip():
        r.append("third-party victim without victim_delta")
    return r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--claim")
    ap.add_argument("--file")
    a = ap.parse_args()
    raw = a.claim
    if a.file:
        with open(a.file, encoding="utf-8") as fh:
            raw = fh.read()
    if not raw:
        print("severity_guard: give --claim '<json>' or --file <path>", file=sys.stderr)
        return 2
    c = json.loads(raw) if isinstance(raw, str) else raw
    reasons = check(c)
    band = str(c.get("band") or "").upper()
    if reasons:
        print(f"REFUSE {band}\n- " + "\n- ".join(reasons))
        return 1
    print(f"ALLOW {band}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
