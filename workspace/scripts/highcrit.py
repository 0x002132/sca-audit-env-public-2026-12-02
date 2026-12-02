#!/usr/bin/env python3
"""Rank the functions that can turn into a High/Critical.

One rule, from the only High in our corpus (#2808, "a payout callback pins a hook pool by
leaving a PoolManager credit open"): a payout is sized from the contract's OWN BALANCE
instead of from an accounted liability. The contract's balance is shared state. Anything
that transiently sits there — another user's pending settlement, an open PoolManager
delta, a donation, an unclaimed fee — is claimable by whoever triggers the payout.

That is the difference between a Medium and a High: a Medium moves a value the protocol
already counted; a High mints a claim on a value nobody counted.

    python highcrit.py --scan targets/v4lend/src
    python highcrit.py --scan targets/v4lend/src --top 15

Signals per function:
  shared_balance  amount derives from balanceOf(address(this)) / address(this).balance /
                  selfbalance() / a `_sweep`|`leftover`|`excess` helper
  payout          the value leaves: transfer / safeTransfer / call{value} / take()
  reachable       external|public, or an internal helper with >=1 caller in src
  unbounded       the amount is the whole balance, not a min()/cap of it
  open_window     the file opens an external accounting window (unlock / NonzeroDeltaCount /
                  settle / sync) or a callback entry

Score = shared_balance(3) + payout(2) + reachable(1) + unbounded(2) + open_window(2).
A score >= 5 is a High candidate that must be refuted by naming the liability that bounds
the payout. Score 3-4 is a lead. Below that the function does not create claims on value.
"""

import argparse
import json
import os
import re
import sys

SINK = re.compile(r"\.transfer\s*\(|\.transferFrom\s*\(|safeTransfer\s*\(|safeTransferETH\s*\(|\.call\{|\.take\s*\(")
SHARED = re.compile(r"balanceOf\s*\(\s*address\s*\(\s*this\s*\)\s*\)|address\s*\(\s*this\s*\)\s*\.balance|selfbalance\s*\(\s*\)|_sweep\w*|sweepable|leftover|excess", re.I)
OPEN = re.compile(r"\.unlock\s*\(|NonzeroDeltaCount|CurrencyNotSettled|\.settle\s*\(|\.sync\s*\(")
CAP = re.compile(r"\bmin\s*\(|Math\.min|>=|<=|\bcap\b|limit", re.I)
FUNC = re.compile(r"\bfunction\s+(\w+)\s*\(")
ENTRY = re.compile(r"\b(receive|fallback)\s*\(")



ASSIGN = re.compile(r"(?:uint\d*|int\d*|address|bool)?\s*(\w+)\s*=\s*([^;]+);")
ARG = re.compile(r"\.transfer\s*\(([^)]*)\)|safeTransfer\s*\(([^)]*)\)|safeTransferETH\s*\(([^)]*)\)|\.take\s*\(([^)]*)\)|\.call\{value:\s*([^}]+)\}")
SELF = re.compile(r"balanceOf\s*\(\s*address\s*\(\s*this\s*\)\s*\)|address\s*\(\s*this\s*\)\s*\.balance|selfbalance\s*\(\s*\)|_sweep\w*|sweepable|leftover|excess", re.I)


def payout_amounts(body):
    """The amount argument of every outgoing call, with local assignments resolved once.
    This is the difference between 'a function that happens to read balanceOf' and 'a
    function that hands the shared balance to the caller'."""
    env = {m.group(1): m.group(2) for m in ASSIGN.finditer(body)}
    out = []
    for m in ARG.finditer(body):
        args = next(g for g in m.groups() if g is not None)
        parts = [x.strip() for x in args.split(",")]
        expr = parts[-1] if parts else ""
        seen = 0
        while expr in env and seen < 3:
            expr = env[expr]
            seen += 1
        if SELF.search(expr):
            out.append(expr[:60])
    return out


def functions(path):
    """Yield (name, start_line, body, header) using brace matching. Good enough for Solidity
    that keeps one contract per file and does not put braces inside strings we care about."""
    src = open(path, errors="ignore").read()
    lines = src.split("\n")
    out = []
    for m in FUNC.finditer(src):
        name = m.group(1)
        ob = src.find("{", m.end())
        if ob < 0:
            continue
        depth, i = 0, ob
        while i < len(src):
            if src[i] == "{":
                depth += 1
            elif src[i] == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        header = src[m.start():ob]
        body = src[ob:i + 1]
        out.append((name, src[:m.start()].count("\n") + 1, body, header))
    for m in ENTRY.finditer(src):
        ob = src.find("{", m.end())
        if ob < 0:
            continue
        depth, i = 0, ob
        while i < len(src):
            if src[i] == "{":
                depth += 1
            elif src[i] == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        out.append((m.group(1), src[:m.start()].count("\n") + 1, src[ob:i + 1], src[m.start():ob]))
    return out, lines


def callers_index(root):
    """name -> number of files that mention name( outside its own definition."""
    idx = {}
    for dirpath, _, files in os.walk(root):
        for f in files:
            if not f.endswith(".sol"):
                continue
            p = os.path.join(dirpath, f)
            txt = open(p, errors="ignore").read()
            for m in re.finditer(r"\b(\w+)\s*\(", txt):
                idx[m.group(1)] = idx.get(m.group(1), 0) + 1
    return idx


def scan(root, top):
    idx = callers_index(root)
    rows = []
    for dirpath, _, files in os.walk(root):
        for f in sorted(files):
            if not f.endswith(".sol"):
                continue
            p = os.path.join(dirpath, f)
            fs, lines = functions(p)
            file_open = bool(OPEN.search("\n".join(lines)))
            for name, ln, body, header in fs:
                sink = bool(SINK.search(body))
                if not sink:
                    continue
                amts = payout_amounts(body)
                shared = bool(amts)
                reach = bool(re.search(r"\b(external|public)\b", header)) or idx.get(name, 0) > 1 or name in ("receive", "fallback")
                unbounded = shared and not CAP.search(" ".join(amts))
                score = 0
                why = []
                if shared:
                    score += 5
                    why.append("pays_shared_balance")
                score += 2
                why.append("payout")
                if reach:
                    score += 1
                    why.append("reachable")
                if unbounded:
                    score += 2
                    why.append("unbounded")
                if file_open:
                    score += 2
                    why.append("open_window")
                rows.append({
                    "score": score,
                    "function": name,
                    "file_line": f"{os.path.relpath(p, root)}:{ln}",
                    "why": why,
                    "amount": (amts[0] if amts else ""),
                    "callers": idx.get(name, 0),
                })
    rows.sort(key=lambda r: (-r["score"], r["file_line"]))
    print(json.dumps({"root": root, "candidates": rows[:top], "total": len(rows)}, indent=1))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", required=True)
    ap.add_argument("--top", type=int, default=12)
    a = ap.parse_args()
    if not os.path.isdir(a.scan):
        print(f"not a directory: {a.scan}", file=sys.stderr)
        return 1
    scan(a.scan, a.top)
    return 0


if __name__ == "__main__":
    sys.exit(main())
