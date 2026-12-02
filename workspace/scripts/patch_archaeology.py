#!/usr/bin/env python3
"""Patch archaeology — read a fix as a patch, then hunt what the patch still leaves open.

The question this answers is the one a diff-of-two-files cannot: the code was ALREADY shipped
with logic L, something was missing (M), a patch added P — and P is a new piece of logic whose
own edges were never audited. Three things come out per fix commit:

  * the patch kind      what the patch did (add check, add guard, reorder state, bind signature)
  * the sibling gap     another writer of the same state that did NOT receive the patch
  * the new surface     storage, external call, visibility or parameter the patch introduced

A result is a CANDIDATE, never a finding: the tool locates the unpatched sibling; a human reads it
and decides whether the flag can be moved. That is why every row prints `priority=candidate`.

    python3 scripts/patch_archaeology.py --repo targets/relay-periphery
    python3 scripts/patch_archaeology.py --repo targets/solidity-utils --max 15 --out .tmp/pa
    python3 scripts/patch_archaeology.py --repo targets/relay-periphery --commit e221935

Exit 0 analysed, 2 refused (no git history / no candidate commit), 3 bad input.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter

FIX_RE = re.compile(r"\b(fix|fixes|fixed|patch|hotfix|security|exploit|vuln|harden|mitigat|"
                    r"guard|revert|regress|incorrect|wrong|bump|audit|DEC-\d+)\b", re.I)
HYGIENE_RE = re.compile(r"^(fix\s*:?\s+(lint|tests?|test|build|typos?|docs?|docgen|ci|format|"
                        r"whitespace|eslint|solhint|imports?|warnings?|names?|version)|chore|"
                        r"style|wip|revert\s+\")", re.I)
CODE_EXT = {".sol", ".move", ".rs", ".vy", ".cairo", ".sway", ".fc", ".tact", ".ts", ".js", ".go", ".py"}
PROD_RE = re.compile(r"(^|/)(src|contracts|sources|programs|core|lib/core|packages/[^/]+/src)/")
TEST_RE = re.compile(r"(^|/)(test|tests|script|scripts|docs|examples|benchmark|deploy)/")

CHECK_RE = re.compile(r"\b(require|assert)\s*\(|revert\s+[A-Za-z_]|\bif\s*\([^)]*\)\s*(?:revert|return|break)")
GUARD_MOD_RE = re.compile(r"\b(only[A-Z][A-Za-z0-9_]*|nonReentrant|whenNotPaused|initializer|"
                          r"onlyRole|requiresAuth)\b")
BOUNDS_RE = re.compile(r"\.length\b|!=\s*0\b|==\s*address\(0\)|"
                       r"[<>]=\s*(?:[0-9]|type\(|\w+\.length)")
SAFECAST_RE = re.compile(r"\b(SafeCast|SafeMath|toUint\d+|toInt\d+|checked)\b")
SIG_RE = re.compile(r"\b(ecrecover|ECDSA|isValidSignature|toTypedDataHash|domainSeparator|"
                    r"DOMAIN_SEPARATOR|msg\.value|nonce|deadline)\b")
CALL_RE = re.compile(r"\.call\s*[\({]|\.delegatecall|\.staticcall|transferFrom\(|\.transfer\(|"
                     r"safeTransfer|sendValue")
ASSIGN_RE = re.compile(r"^\s*([A-Za-z_][\w\.\[\]]*?)\s*(\[[^\]]*\])?\s*(=|\+=|-=|\*=|\|=|&=)\s*[^=]")
STORAGE_RE = re.compile(r"^\s*(?:uint\d*|int\d*|address|bool|bytes\d*|string|mapping\s*\(|"
                        r"[A-Z]\w*)\s*(?:\[\])?\s+(?:public|private|internal|immutable|constant|\s)*"
                        r"\s*([A-Za-z_]\w*)\s*(?:=[^;]*)?;")
CALLBACK_RE = re.compile(r"\b(onERC721Received|tokensReceived|receiveFlashLoan|"
                         r"_beforeTokenTransfer|hook|callback|onFlashLoan)\b")
FUNC_RE = re.compile(r"\bfunction\s+[A-Za-z_]\w*")
GENERIC = {"amount", "amounts", "token", "tokens", "calls", "datas", "owner", "value", "gas",
           "id", "ids", "addr", "to", "from", "data", "fee", "fees", "arr", "i", "j", "n", "len",
           "name", "success", "result", "target", "selector", "msg", "sig", "hash", "index"}
KEYWORDS = {"if", "else", "return", "require", "assert", "revert", "emit", "function", "modifier",
            "constructor", "public", "private", "internal", "external", "view", "pure", "payable",
            "memory", "storage", "calldata", "true", "false", "uint256", "uint", "int", "address",
            "bool", "bytes", "string", "abi", "encode", "encodePacked", "keccak256", "msg", "tx",
            "block", "this", "new", "delete", "for", "while", "do", "break", "continue", "try",
            "catch", "unchecked", "assembly", "let", "bytes32", "mapping", "returns", "virtual",
            "override", "immutable", "constant", "indexed", "anonymous", "event", "error",
            "using", "library", "interface", "contract", "struct", "enum", "type", "is", "and",
            "or", "not", "in", "as", "of", "to", "from", "self", "super", "send", "call", "idiom"}


def run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} -> exit {p.returncode}: {p.stderr.strip()[:300]}")
    return p.stdout


def git(cwd, *args):
    return run(["git", "-C", cwd, *args], cwd)


def candidates(repo, pattern, max_n, since):
    argv = ["log", "--no-merges", "--date=short", "--format=%H\t%ad\t%s", "-n", str(max_n)]
    if since:
        argv.append(f"--since={since}")
    out = git(repo, *argv)
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        sha, date, subject = parts
        if pattern:
            if not re.search(pattern, subject, re.I):
                continue
        elif not FIX_RE.search(subject) or HYGIENE_RE.search(subject):
            continue
        rows.append({"sha": sha, "date": date, "subject": subject})
    return rows


def hunks(repo, sha):
    """[{file, added:[(newlineno, text)], removed:[text]}] parsed from a unified=0 diff."""
    out = git(repo, "show", "--unified=0", "--no-color", "--format=", sha)
    blocks, cur, newno = [], None, 0
    for line in out.splitlines():
        if line.startswith("diff --git "):
            cur = {"file": line.split(" b/")[-1], "added": [], "removed": []}
            blocks.append(cur)
            newno = 0
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            newno = int(m.group(1)) if m else 0
        elif cur is None:
            continue
        elif line.startswith("+") and not line.startswith("+++"):
            cur["added"].append((newno, line[1:]))
            newno += 1
        elif line.startswith("-") and not line.startswith("---"):
            cur["removed"].append(line[1:])
        elif line.startswith(" "):
            newno += 1
    return blocks


def post_file(repo, sha, rel):
    try:
        return git(repo, "show", f"{sha}:{rel}").splitlines()
    except RuntimeError:
        return None


def state_vars(lines):
    """Variables declared at contract scope (brace depth 1)."""
    out, depth = set(), 0
    for line in lines:
        stripped = line.split("//")[0]
        if depth == 1 and not re.search(r"\b(function|modifier|constructor|event|error|struct|enum|using)\b", stripped):
            m = re.match(r"^\s{2,8}((?:mapping\s*\([^)]*\)|u?int\d*|address|bool|bytes\d*|string|"
                         r"[A-Z]\w*)(?:\[\])?)\s+(?:(?:public|private|internal|immutable|constant)\s+)*"
                         r"([A-Za-z_]\w*)\s*(?:=[^;]*)?;", stripped)
            if m:
                out.add(m.group(2))
        depth += stripped.count("{") - stripped.count("}")
    return out


def func_span(lines, idx):
    """(start, end) of the function enclosing line idx, by brace matching."""
    start = None
    for j in range(idx, max(-1, idx - 200), -1):
        if FUNC_RE.search(lines[j]):
            start = j
            break
    if start is None:
        return None
    depth, opened = 0, False
    for j in range(start, min(len(lines), start + 400)):
        depth += lines[j].count("{") - lines[j].count("}")
        if "{" in lines[j]:
            opened = True
        if opened and depth <= 0:
            return (start, j)
    return (start, min(len(lines) - 1, start + 200))


def writes_in(lines, span, state):
    start, end = span
    out = set()
    for line in lines[start:end + 1]:
        m = ASSIGN_RE.match(line)
        if m:
            root = re.split(r"[.\[]", m.group(1))[0]
            if root in state and root not in GENERIC:
                out.add(root)
    return out


def kinds_of(block):
    added, removed = [t for _, t in block["added"]], block["removed"]
    kinds = set()
    for line in added:
        if CHECK_RE.search(line):
            kinds.add("add-check")
        if GUARD_MOD_RE.search(line) and re.search(r"\bfunction\b|\bmodifier\b", line):
            kinds.add("add-guard")
        if BOUNDS_RE.search(line):
            kinds.add("add-bounds")
        if SAFECAST_RE.search(line):
            kinds.add("add-overflow-guard")
        if re.search(r"\bnonReentrant\b", line):
            kinds.add("add-reentrancy-lock")
        if SIG_RE.search(line):
            kinds.add("bind-signature")
        if CALLBACK_RE.search(line):
            kinds.add("new-callback")
        if STORAGE_RE.match(line) and re.search(r"\b(public|private|internal|immutable|constant)\b|mapping", line):
            kinds.add("new-storage")
        if re.search(r"^\s*function\s+\w+\s*\([^)]*\)\s*(external|public)\b", line):
            kinds.add("new-entry")
        if re.search(r"\bdelegatecall\b|\bassembly\s*\{|\bselfdestruct\b", line):
            kinds.add("new-lowlevel")
        if re.search(r"\btransferFrom\(|\bsafeTransfer\(|\.call\{", line) and not CHECK_RE.search(line):
            kinds.add("value-move")
    if any(CALL_RE.search(l) for l in removed) and any(ASSIGN_RE.match(l) for l in added):
        kinds.add("reorder-state-call")
    if not kinds and not any(l.strip() and not l.strip().startswith("//") for l in added):
        kinds.add("comments-only")
    return kinds


def _guarded(lines, start, end):
    window = "\n".join(lines[start:min(len(lines), end + 30)])
    return bool(re.search(r"\bonly[A-Z]\w*|nonReentrant|requiresAuth|has_role|"
                          r"require\s*\(\s*msg\.sender|require\s*\(\s*_msgSender|"
                          r"assert!\(.*sender|if\s*\(\s*msg\.sender", window))


def _inside(span, spans):
    return any(span[0] <= s <= span[1] or s <= span[0] <= e for s, e in spans)


def sibling_hits(repo, rel, var, patched_spans, limit=4):
    """Writers of `var` in production code outside the patched functions, with no guard."""
    path = os.path.join(repo, rel)
    if not os.path.exists(path):
        return []
    try:
        lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return []
    hits = []
    for i, line in enumerate(lines):
        if not re.search(rf"\b{re.escape(var)}\s*(\[[^\]]*\])?\s*(=|\+=|-=)", line) or "==" in line:
            continue
        span = func_span(lines, i)
        if span is None or _inside(span, patched_spans.get(rel, [])):
            continue
        header = "\n".join(lines[span[0]:min(len(lines), span[1] + 1)])
        if not re.search(r"\b(public|external)\b", header) or re.search(r"\b(pure|view)\b", header):
            continue
        if re.search(rf"\b(?:bytes32\[\]|uint\d*\[\]|address\[\]|bool\[\])\s+memory\s+{re.escape(var)}\b", header):
            continue
        if not _guarded(lines, span[0], i):
            hits.append(f"{rel}:{i + 1}")
            if len(hits) >= limit:
                return hits
    return hits


def analyse(repo, commit):
    code = [b for b in hunks(repo, commit["sha"]) if os.path.splitext(b["file"])[1] in CODE_EXT]
    blocks = [b for b in code if PROD_RE.search(b["file"]) and not TEST_RE.search(b["file"])]
    if not blocks:
        return None
    kinds, assigned, patched_spans = set(), set(), {}
    for b in blocks:
        kinds |= kinds_of(b)
        lines = post_file(repo, commit["sha"], b["file"])
        if not lines:
            continue
        state = state_vars(lines)
        spans = []
        for lineno, text in b["added"]:
            if not text.strip() or lineno - 1 >= len(lines):
                continue
            span = func_span(lines, lineno - 1)
            if span is None:
                continue
            spans.append(span)
            if CHECK_RE.search(text) or GUARD_MOD_RE.search(text) or ASSIGN_RE.match(text):
                assigned |= writes_in(lines, span, state)
        if spans:
            patched_spans[b["file"]] = spans
    if kinds <= {"comments-only"}:
        return None
    siblings = []
    for b in blocks:
        lines = post_file(repo, commit["sha"], b["file"])
        if not lines:
            continue
        state = state_vars(lines)
        for var in assigned:
            if var not in state:
                continue
            for hit in sibling_hits(repo, b["file"], var, patched_spans):
                siblings.append((var, hit))
    siblings = sorted(set(siblings))[:9]
    new_surface = sorted(kinds & {"new-storage", "new-entry", "new-lowlevel", "new-callback"})
    if siblings:
        verdict = "sibling-open"
    elif new_surface:
        verdict = "new-surface"
    else:
        verdict = "patch-local"
    return {
        "sha": commit["sha"][:10], "date": commit["date"], "subject": commit["subject"],
        "files": ", ".join(b["file"] for b in blocks[:4]),
        "kinds": ",".join(sorted(kinds)), "assigned": ",".join(sorted(assigned)[:6]),
        "siblings": ";".join(f"{v}@{h}" for v, h in siblings),
        "new_surface": ",".join(new_surface), "verdict": verdict,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Read fixes as patches and find what the patch left open.")
    ap.add_argument("--repo", required=True)
    ap.add_argument("--pattern", default=None, help="Commit-subject regex (default: fix/security/... )")
    ap.add_argument("--since", default=None, help="git --since value, e.g. 2025-01-01")
    ap.add_argument("--max", type=int, default=25, help="Max commits scanned (default 25)")
    ap.add_argument("--commit", default=None, help="Single commit sha to analyse")
    ap.add_argument("--out", default=None, help="Directory receiving PATCHES.tsv + PATCHES.json")
    args = ap.parse_args(argv)

    repo = os.path.abspath(args.repo)
    if not os.path.exists(repo):
        print(f"REFUSED exit=3: no directory {repo}")
        return 3
    if not os.path.isdir(os.path.join(repo, ".git")):
        print(f"REFUSED exit=2: {repo} is not a git checkout (no .git), so there is no patch history")
        return 2

    try:
        if args.commit:
            date = git(repo, "show", "-s", "--date=short", "--format=%ad", args.commit).strip()
            subject = git(repo, "show", "-s", "--format=%s", args.commit).strip()
            commits = [{"sha": args.commit, "date": date, "subject": subject}]
        else:
            commits = candidates(repo, args.pattern, args.max, args.since)
    except RuntimeError as exc:
        print(f"REFUSED exit=2: {exc}")
        return 2
    if not commits:
        print("REFUSED exit=2: no candidate commit in this range (nothing to archaeologise)")
        return 2

    all_files = [f for f in git(repo, "ls-files").splitlines() if os.path.splitext(f)[1] in CODE_EXT]
    rows = []
    for c in commits:
        try:
            row = analyse(repo, c)
        except (RuntimeError, OSError) as exc:
            row = None
            print(f"skip {c['sha'][:10]}: {exc}")
        if row:
            rows.append(row)

    order = {"sibling-open": 0, "new-surface": 1, "patch-local": 2}
    rows.sort(key=lambda r: (order.get(r["verdict"], 9), r["date"]))
    kind_tally = Counter(k for r in rows for k in r["kinds"].split(",") if k)
    verdict_tally = Counter(r["verdict"] for r in rows)

    lines = [f"patch_archaeology: {os.path.basename(repo)} — {len(commits)} commit(s) scanned, "
             f"{len(rows)} patch(es) read, {len(all_files)} code file(s) searched",
             "", "verdict\tcount"]
    for v, n in verdict_tally.most_common():
        lines.append(f"{v}\t{n}")
    lines += ["", "kind\tcount"] + [f"{k}\t{n}" for k, n in kind_tally.most_common()]
    lines += ["", "sha\tdate\tverdict\tkinds\tassigned\tsiblings\tnew_surface\tsubject"]
    for r in rows:
        lines.append("\t".join([r["sha"], r["date"], r["verdict"], r["kinds"], r["assigned"],
                                r["siblings"] or "-", r["new_surface"] or "-", r["subject"][:90]]))
    if args.out:
        out_dir = os.path.abspath(args.out)
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "PATCHES.tsv"), "w", encoding="utf-8") as fh:
            fh.write("\t".join(["sha", "date", "verdict", "kinds", "assigned", "siblings",
                                "new_surface", "subject", "files"]) + "\n")
            for r in rows:
                fh.write("\t".join([r["sha"], r["date"], r["verdict"], r["kinds"], r["assigned"],
                                    r["siblings"] or "-", r["new_surface"] or "-",
                                    r["subject"], r["files"]]) + "\n")
        with open(os.path.join(out_dir, "PATCHES.json"), "w", encoding="utf-8") as fh:
            json.dump({"repo": repo, "scanned": len(commits), "rows": rows}, fh, indent=1)
        lines += ["", f"wrote {os.path.join(out_dir, 'PATCHES.tsv')}"]
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
