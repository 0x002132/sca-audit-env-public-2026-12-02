#!/usr/bin/env python3
"""Generate the High/Critical skill from the corpus, not from opinion.

Every signal below is measured against solodit.db: how many findings match the phrase, and
what share of them are HIGH or CRITICAL. A signal is promoted into the skill only if it
beats the corpus baseline by a margin and carries at least one HIGH/CRITICAL receipt. A
rule without a receipt is a guess, and this script refuses to emit it.

    python scripts/skillgen.py --check     # validate the committed skill (exit 1 on a bare rule)
    python scripts/skillgen.py --write     # regenerate .dsh/skills/high-critical/SKILL.md
    python scripts/skillgen.py --table     # print the measured ranking only

Re-run after the corpus grows: signals that lose their yield fall out, new ones enter.
"""

import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAIN = os.path.join(ROOT, "scripts", "audit_brain.py")
SKILL = os.path.join(ROOT, ".dsh", "skills", "high-critical", "SKILL.md")
MIN_MATCHES = 40
MARGIN = 1.15  # a signal must beat the corpus HIGH+CRIT share by this factor

# phrase -> (family, invariant the code relies on, negation to execute, what harm proves it)
SIGNALS = {
    "stale price": (
        "FRESHNESS", "the price used to size the action is the price at action time",
        "move the market, then act in the same block", "value leaves at a price nobody would accept"),
    "stale accounting": (
        "FRESHNESS", "totals are updated before the next read of those totals",
        "change the total between two reads in one call", "a user is paid from a total that no longer exists"),
    "share inflation": (
        "ARITHMETIC", "one share is never worth less than the assets deposited to mint it",
        "mint the first share, donate, then let the next depositor mint", "the second depositor's assets buy fewer shares than they paid for"),
    "first depositor": (
        "ARITHMETIC", "the first depositor cannot set the exchange rate alone",
        "deposit 1 wei, donate, deposit again", "the attacker captures a later depositor's principal"),
    "rounding down": (
        "ARITHMETIC", "rounding always favours the protocol, never the caller",
        "choose amounts where the remainder exceeds the value moved", "a repeated rounding leaves a third party short"),
    "fee on transfer": (
        "CONSERVATION", "the amount received equals the amount recorded",
        "use a token that burns a fee on transfer", "the protocol credits more than it holds"),
    "rebasing": (
        "CONSERVATION", "recorded balances are independent of token supply changes",
        "rebase the token while a position is open", "the protocol's books no longer match the balance"),
    "unchecked return": (
        "EXTERNAL_CALL", "every external call's result is checked",
        "return false instead of reverting", "the state advances although the transfer failed"),
    "return value ignored": (
        "EXTERNAL_CALL", "every transfer result is checked",
        "make the token return false", "credit is written for a payment that never happened"),
    "read only reentrancy": (
        "ORDERING", "no value is priced from a state that a callback can move",
        "re-enter during the callback and read the mid-state", "the second reader is paid from a temporary price"),
    "reentrancy": (
        "ORDERING", "state is final before value leaves",
        "re-enter before the write completes", "the same balance is spent twice"),
    "cross function": (
        "ORDERING", "two entry points cannot interleave on one balance",
        "open one call and finish through the other", "the invariant holds in both flows but not between them"),
    "liquidation": (
        "CUSTODY_EXIT", "an unhealthy position can always be closed by a stranger",
        "make the close path revert or consume the trigger", "bad debt lands on lenders while the position stays open"),
    "bad debt": (
        "CUSTODY_EXIT", "loss is socialised once, not charged twice",
        "close the position through two paths", "the same loss is counted as proceeds"),
    "locked funds": (
        "CUSTODY_EXIT", "every deposit has a reachable exit",
        "make the exit depend on a value someone else controls", "a third party cannot withdraw at all"),
    "frozen": (
        "CUSTODY_EXIT", "no flag change can strand an existing balance",
        "clear or flip the flag after the deposit", "the balance is unreachable without the lost permission"),
    "signature replay": (
        "SIGNATURE", "a signed message is valid once, for one chain and one purpose",
        "replay the same signature in a second context", "a second action is authorised by one signature"),
    "permit": (
        "SIGNATURE", "the permit is bound to the spender and the amount",
        "reuse the permit with another spender", "an allowance moves that the owner never granted"),
    "access control": (
        "AUTHORIZATION", "the guard names the actor the comment claims",
        "call the privileged path from a fresh address", "a stranger moves another user's value"),
    "onlyowner": (
        "AUTHORIZATION", "ownership is checked on the value, not on a proxy for it",
        "pass a token id or vault that is not the caller's", "the action runs on someone else's position"),
    "proxy": (
        "AUTHORIZATION", "storage layout is fixed before an upgrade",
        "write through the implementation, read through the proxy", "an owner slot is clobbered"),
    "oracle": (
        "FRESHNESS", "the value used is the value the protocol thinks it used",
        "feed a value that passes the check but is not the traded price", "collateral is sized from a manipulated value"),
    "slippage": (
        "ARITHMETIC", "the caller's bound covers the whole path, both directions",
        "route through a second hop with no bound", "the caller receives less than their minimum"),
    "deadline": (
        "ORDERING", "a transaction cannot execute after its intent expired",
        "hold it and execute later", "an old intent executes at a new price"),
    "sweep": (
        "CONSERVATION", "the sweep only moves what belongs to the caller",
        "pre-fund the contract with someone else's tokens", "a stranger's balance is swept"),
    "initialize": (
        "AUTHORIZATION", "initialisation happens once, in the same transaction as deployment",
        "front-run the initialise call", "the attacker owns the contract"),
    "upgrade": (
        "AUTHORIZATION", "only the intended admin can change code",
        "reach the upgrade path from a non-admin role", "the attacker replaces the logic"),
    "delegatecall": (
        "EXTERNAL_CALL", "the callee cannot write the caller's storage unexpectedly",
        "point the target at attacker code", "the caller's balances are rewritten"),
    "flash loan": (
        "CONSERVATION", "the loan is repaid before the transaction ends",
        "use the borrowed value as collateral in the same call", "the protocol lends against value that vanishes"),
    "donation": (
        "CONSERVATION", "donations cannot change anyone's claim",
        "send tokens directly, then act", "a later user's payout is diluted or inflated"),
}


def corpus_baseline():
    out = subprocess.run(["python", BRAIN, "stats"], capture_output=True, text=True, cwd=ROOT).stdout
    d = json.loads(out)["solodit"]
    counts = {b["impact"]: b["findings"] for b in d["impact_coverage"]}
    real = sum(counts.get(k, 0) for k in ("CRITICAL", "HIGH", "MEDIUM", "LOW"))
    return counts, (counts.get("CRITICAL", 0) + counts.get("HIGH", 0)) / real, d["findings"]


def measure(phrase):
    p = subprocess.run(
        ["python", BRAIN, "prior-art", "--query", phrase, "--runtime", "evm", "--mode", "all", "--limit", "5"],
        capture_output=True, text=True, cwd=ROOT)
    try:
        d = json.loads(p.stdout)
    except Exception:
        return None
    ic = d.get("impact_counts", {})
    real = sum(ic.get(k, 0) for k in ("CRITICAL", "HIGH", "MEDIUM", "LOW"))
    if not real:
        return None
    hi = ic.get("CRITICAL", 0) + ic.get("HIGH", 0)
    receipts = [f for f in d.get("top_findings", []) if f.get("impact") in ("CRITICAL", "HIGH")]
    return {"phrase": phrase, "n": d.get("match_count", 0), "real": real, "hi": hi,
            "yield": hi / real, "receipts": receipts[:2]}


def build():
    counts, base, total = corpus_baseline()
    rows = []
    for phrase in SIGNALS:
        m = measure(phrase)
        if m:
            rows.append(m)
    keep = [r for r in rows if r["n"] >= MIN_MATCHES and r["yield"] >= base * MARGIN and r["receipts"]]
    keep.sort(key=lambda r: -r["yield"])
    print(json.dumps({"corpus": total, "baseline_high_crit": round(base, 4),
                      "measured": len(rows), "promoted": len(keep),
                      "top": [{"signal": r["phrase"], "yield": round(r["yield"], 3), "n": r["n"],
                               "receipt": r["receipts"][0]["finding_id"],
                               "impact": r["receipts"][0]["impact"]} for r in keep[:12]]}, indent=1))
    return base, keep


def render(base, keep, total):
    lines = [
        "---",
        "name: high-critical",
        "description: Use when auditing a Solidity/EVM target for HIGH or CRITICAL findings, or when a run keeps producing Mediums. Rules are generated from solodit.db and every rule carries a receipt; a rule without one is dropped.",
        "language: solidity",
        "area: any",
        "status: generated",
        "source: scripts/skillgen.py",
        "---",
        "",
        "# High / Critical audit skill (generated)",
        "",
        f"Generated by `scripts/skillgen.py` from `solodit.db`: {total} findings, "
        f"HIGH+CRITICAL share {base:.1%}. Signals below beat that baseline by >= {MARGIN}x "
        f"and carry at least one HIGH/CRITICAL receipt.",
        "",
        "## Why severity is where it is",
        "",
        "Severity is the venue matrix cell, not a formula:",
        "",
        "| | permissionless | ordinary user | privileged |",
        "|---|---|---|---|",
        "| funds lost or locked | HIGH | HIGH | MEDIUM |",
        "| bad debt / protection lost | HIGH | MEDIUM | MEDIUM |",
        "| value diverted once | MEDIUM | MEDIUM | LOW |",
        "| self only | not a finding | not a finding | not a finding |",
        "",
        "## Measured signals",
        "",
        "| signal | HIGH+CRIT share | matches | receipt |",
        "|---|---|---|---|",
    ]
    for r in keep:
        lines.append(f"| {r['phrase']} | {r['yield']:.1%} | {r['n']} | "
                     f"#{r['receipts'][0]['finding_id']} ({r['receipts'][0]['impact']}) |")
    lines += ["", "## Rules", ""]
    for i, r in enumerate(keep, 1):
        fam, inv, neg, harm = SIGNALS[r["phrase"]]
        rc = ", ".join(f"#{x['finding_id']} ({x['impact']})" for x in r["receipts"])
        lines += [
            f"### R{i:02d} {fam} - trigger `{r['phrase']}`",
            "",
            f"- invariant: {inv}",
            f"- negate: {neg}",
            f"- prove: {harm}",
            f"- band: HIGH if a stranger can trigger it or a third party is permanently stuck, "
            f"MEDIUM if one participant loses once, otherwise not a finding",
            f"- receipt: {rc}",
            "",
        ]
    lines += [
        "## How to run it",
        "",
        "1. Grep the target for each trigger. A trigger with no hit is closed, not skipped.",
        "2. For each hit, state the invariant in one sentence and write down the exact negation.",
        "3. Execute the negation. A rule is satisfied only by an executed test that asserts the harm.",
        "4. If it cannot be executed, the row is `blocked: fixture_ticket=<the double that is missing>`.",
        "5. A signal that produces no executed harm on this target is reported as closed with the guard that killed it.",
        "",
        "## Disqualifiers (what makes a claim invalid, whatever its size)",
        "",
        "- the caller loses only their own funds by their own action",
        "- the path needs a privileged actor who is trusted by the design",
        "- the harm needs a value the code never reads (a comment, an event, an unused flag)",
        "- the test asserts a revert, not a loss",
        "",
        "## Prompt",
        "",
        "> You are auditing <target>. You are not told what, if anything, is wrong. Apply the",
        "> signals above in order of measured yield. For each: grep, state the invariant,",
        "> negate it, execute the negation, and report only executed harm with the actor who",
        "> captures it. Close every signal you tried with `file:line` and the guard that killed",
        "> it. A signal you did not try is a gap, not a pass.",
    ]
    os.makedirs(os.path.dirname(SKILL), exist_ok=True)
    open(SKILL, "w").write("\n".join(lines) + "\n")
    print(f"wrote {SKILL}")


def check():
    """Fail closed: every rule must cite a receipt that exists and is HIGH/CRITICAL."""
    if not os.path.exists(SKILL):
        print("FAIL: skill not generated")
        return 1
    txt = open(SKILL).read()
    rules = [b for b in txt.split("### R")[1:]]
    bad = []
    for b in rules:
        rid = b.split("- receipt:")[1].split("\n")[0] if "- receipt:" in b else ""
        ids = [x.strip().lstrip("#").split(" ")[0] for x in rid.split(",") if x.strip()]
        ok = len(ids) >= 1
        for i in ids:
            p = subprocess.run(["python", BRAIN, "finding", "--id", i, "--max-chars", "300"],
                               capture_output=True, text=True, cwd=ROOT)
            try:
                if json.loads(p.stdout).get("impact") not in ("HIGH", "CRITICAL"):
                    ok = False
            except Exception:
                ok = False
        if not ok:
            bad.append(b.split("\n")[0][:80])
    print(json.dumps({"rules": len(rules), "bare_rules": bad}, indent=1))
    return 1 if bad or not rules else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    if a.check:
        return check()
    base, keep = build()
    if a.write:
        _, _, total = corpus_baseline()
        render(base, keep, total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
