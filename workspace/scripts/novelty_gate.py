#!/usr/bin/env python3
"""novelty_gate - a finding without a novelty receipt is refused (operator 2026-11-18, rule 27).

Enforces cross-session root-cause non-duplication:
- Requires novelty.md naming a verdict (NOVEL / KNOWN / FIX-RESIDUAL / DUP) and checked sources.
- Detects collisions with operator-submissions.tsv, known-issues-*.md, and ALL sibling packages
  under .dsh/findings/ via:
    (1) explicit root_cause_fingerprint equality,
    (2) same-program root-cause source file + distinctive code symbol overlap,
    (3) Root Cause section prose overlap (>= 0.48), and
    (4) pre-Impact word overlap (> 0.55).
- Blocks (exit 1) on ANY unresolved sibling or prior-art collision unless novelty.md states
  'root difference' and explicitly differentiates the colliding sibling/source; blocks hard
  duplicates (identical fingerprint or >= 0.80 same-file root-cause overlap) unless proven as
  FIX-RESIDUAL against a newer upstream commit/patch diff.

usage: novelty_gate.py --package .dsh/findings/<program>/<finding>
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

GENERIC_BASENAMES = {
    "index.ts", "index.js", "index.mjs", "lib.rs", "mod.rs", "main.rs",
    "utils.sol", "utils.ts", "types.ts", "errors.sol", "storage.sol",
}

SYMBOL_STOP = {
    "function", "return", "returns", "require", "revert", "calldata", "memory",
    "storage", "string", "uint256", "uint64", "uint32", "bytes32", "address",
    "boolean", "number", "public", "private", "internal", "external", "override",
    "virtual", "export", "import", "default", "const", "async", "await", "promise",
    "throws", "error", "undefined", "protocol", "contract", "mainnet", "balance",
    "amount", "sender", "receiver", "caller", "transaction", "message", "payload",
    "signature", "timestamp", "orderid", "depositid", "chainid", "solver",
    "depositor", "depository", "without", "within", "always", "before", "because",
    "transfer", "withdraw", "deposit", "request", "response", "result", "status",
    "params", "config", "verify", "check", "value", "length", "bytes", "bytes4",
    "bigint", "tolowercase", "touppercase", "tostring", "parseint", "startswith",
    "endswith", "includes", "foreach", "indexof", "replace", "uint8array",
    "keccak256", "abiencode", "zerohash", "createdat", "externalerror",
    "throw_unless", "throw_if",
}

SLUG_STOP = {
    "omits", "missing", "without", "check", "checks", "letting", "allowing",
    "enabling", "causing", "broken", "invalid", "untrusted", "wrong", "error",
    "funds", "users", "order", "token", "chain", "cross", "before", "after",
    "under", "while", "using", "from", "with", "that", "this", "into", "when",
}

FILE_RX = re.compile(
    r"(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\.(?:sol|ts|js|mjs|rs|fc|func|tact|move|vy|cairo|py)",
    re.I,
)
SYMBOL_RX = re.compile(
    r"\b(?:_[A-Za-z][A-Za-z0-9_]{3,}|[A-Za-z][a-z0-9]+(?:[A-Z][A-Za-z0-9]*)+|[a-z][a-z0-9]*(?:_[a-z0-9]+)+)\b"
)


def words(text):
    return set(re.findall(r"[a-z]{5,}", text.lower()))


def strip_fences(text):
    return re.sub(r"```[\s\S]*?```", " ", text or "")


def extract_section(md, heading):
    m = re.search(rf"## {re.escape(heading)}\n(.*?)(?=\n## |\Z)", md or "", re.S | re.I)
    return m.group(1).strip() if m else ""


def norm_file_tail(raw_path):
    if not raw_path:
        return ""
    p = re.sub(r"^https?://[^/]+/[^/]+/[^/]+/blob/[^/]+/", "", str(raw_path), flags=re.I)
    p = re.sub(r"#L\d+.*$", "", p)
    p = re.sub(r":\d+(?:-\d+)?$", "", p)
    parts = [seg.lower() for seg in p.strip().split("/") if seg]
    if not parts:
        return ""
    base = parts[-1]
    if base in GENERIC_BASENAMES:
        if len(parts) >= 3:
            return "/".join(parts[-3:])
        return "/".join(parts[-2:]) if len(parts) == 2 else ""
    return "/".join(parts[-2:]) if len(parts) >= 2 else base


def extract_primary_file(text, target_path=""):
    t = norm_file_tail(target_path)
    if t:
        return t
    for m in FILE_RX.findall(text or ""):
        nf = norm_file_tail(m)
        if nf:
            return nf
    return ""


def extract_symbols(text):
    syms = set()
    for m in SYMBOL_RX.findall(text or ""):
        low = m.lower()
        if len(low) < 6 or low in SYMBOL_STOP:
            continue
        syms.add(low)
    return syms


def slug_tokens(slug):
    return {t for t in re.split(r"[^a-z0-9]+", slug.lower()) if len(t) >= 4 and t not in SLUG_STOP}


def load_package(pkg_dir):
    pkg_abs = os.path.abspath(pkg_dir)
    rep = os.path.join(pkg_abs, "report.md")
    md = open(rep, errors="ignore").read()
    jpath = os.path.join(pkg_abs, "report.json")
    data = {}
    if os.path.exists(jpath):
        try:
            data = json.load(open(jpath, errors="ignore"))
        except Exception:
            data = {}
    npath = os.path.join(pkg_abs, "novelty.md")
    nov = open(npath, errors="ignore").read() if os.path.exists(npath) else ""

    rc_md = extract_section(md, "Root Cause")
    rc_prose = strip_fences(data.get("root_cause", "") + "\n" + rc_md)
    rc_all = "\n".join([
        str(data.get("root_cause", "")),
        str(data.get("root_cause_source", "")),
        str(data.get("root_cause_fingerprint", "")),
        rc_md,
    ])
    target_path = data.get("target_path", "")
    if not target_path:
        tm = re.search(r"\*\*Target:\*\*\s*(\S+)", md, re.I)
        target_path = tm.group(1) if tm else ""

    fp = str(data.get("root_cause_fingerprint", "")).strip()
    if not fp and nov:
        fm = re.search(r"Root-cause fingerprint:\s*(.+)", nov, re.I)
        fp = fm.group(1).strip() if fm else ""

    return {
        "dir": pkg_abs,
        "rep": rep,
        "slug": os.path.basename(pkg_abs),
        "program": os.path.basename(os.path.dirname(pkg_abs)),
        "pre_words": words(md.split("## Impact")[0]),
        "rc_words": words(rc_prose),
        "primary_file": extract_primary_file(rc_prose, target_path),
        "rc_symbols": extract_symbols(rc_all),
        "rc_fp": re.sub(r"\s+", " ", fp.lower()).strip(),
    }


def sibling_addressed(verdict_text, me_slug, other_slug, shared_syms, shared_files):
    low = verdict_text.lower()
    if not re.search(r"root difference", low):
        return False
    if other_slug.lower()[:28] in low:
        return True
    other_distinct = slug_tokens(other_slug) - slug_tokens(me_slug)
    matched_distinct = [t for t in other_distinct if re.search(rf"\b{re.escape(t)}", low)]
    has_comparative = bool(re.search(r"\b(versus|vs\.?|sibling|separate|distinct|patch|does not fix|fixing)\b", low))
    if len(matched_distinct) >= 2:
        return True
    if len(matched_distinct) == 1 and has_comparative:
        return True
    # Also accept explicit comparative mention naming a shared symbol + sibling distinction
    if has_comparative and any(re.search(rf"\b{re.escape(sym)}\b", low) for sym in shared_syms):
        if len(other_distinct) == 0 or len(matched_distinct) >= 1:
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", required=True)
    a = ap.parse_args()
    rep = os.path.join(a.package, "report.md")
    if not os.path.exists(rep):
        print("novelty_gate: no report.md")
        return 1
    receipt = os.path.join(a.package, "novelty.md")
    if not os.path.exists(receipt):
        print("NOVELTY GATE: missing novelty.md - name the verdict (NOVEL/KNOWN/FIX-RESIDUAL/DUP) "
              "and the sources checked (operator-submissions ledger, known-issues files, sibling packages)")
        return 1

    me = load_package(a.package)
    verdict_text = open(receipt, errors="ignore").read()
    vm = re.search(r"Verdict:\s*\**\s*(NOVEL|KNOWN|FIX-RESIDUAL|DUP)\b", verdict_text, re.I) or \
         re.search(r"\b(NOVEL|KNOWN|FIX-RESIDUAL|DUP)\b", verdict_text, re.I)
    if not vm:
        print("NOVELTY GATE: novelty.md must state a verdict word (NOVEL/KNOWN/FIX-RESIDUAL/DUP)")
        return 1
    verdict_word = vm.group(1).upper()

    if verdict_word == "FIX-RESIDUAL":
        body_no_tag = re.sub(r"\bFIX-RESIDUAL\b", "", verdict_text, flags=re.I)
        if not re.search(r"\b(commit|diff|patch|v\d+\.\d+|pr\s*#?\d+|release|corrected|fix:|finding\s+\d|[0-9a-f]{7,40})\b", body_no_tag, re.I):
            print("NOVELTY GATE: FIX-RESIDUAL verdict requires citing the upstream commit/patch/fix diff that left the residual defect")
            return 1

    hits = []
    unresolved = []

    # 1. Sibling packages across all findings (and stricter same-program root-cause matching)
    for other_rep in sorted(glob.glob(os.path.join(ROOT, ".dsh", "findings", "*", "*", "report.md"))):
        if os.path.abspath(other_rep) == me["rep"]:
            continue
        other = load_package(os.path.dirname(other_rep))
        same_program = me["program"] == other["program"]
        pre_ov = len(me["pre_words"] & other["pre_words"]) / max(1, min(len(me["pre_words"]), len(other["pre_words"])))
        rc_ov = (
            len(me["rc_words"] & other["rc_words"]) / max(1, min(len(me["rc_words"]), len(other["rc_words"])))
            if len(me["rc_words"]) >= 12 and len(other["rc_words"]) >= 12 else 0.0
        )
        same_file = bool(me["primary_file"] and other["primary_file"] and me["primary_file"] == other["primary_file"])
        shared_files = [me["primary_file"]] if same_file else []
        shared_syms = sorted(me["rc_symbols"] & other["rc_symbols"])
        same_fp = bool(me["rc_fp"] and other["rc_fp"] and me["rc_fp"] == other["rc_fp"])

        reasons = []
        hard_dup = False
        if same_fp:
            reasons.append("identical root_cause_fingerprint")
            hard_dup = True
        if pre_ov > 0.55:
            reasons.append(f"pre-impact overlap {pre_ov:.2f}")
        if same_program and rc_ov >= 0.48:
            reasons.append(f"root-cause overlap {rc_ov:.2f}")
            if same_file and rc_ov >= 0.80:
                hard_dup = True
        if same_program and same_file and shared_syms:
            reasons.append(f"same file+symbol ({me['primary_file']} :: {', '.join(shared_syms[:3])})")

        if not reasons:
            continue

        rel = f"{other['program']}/{other['slug'][:60]}"
        msg = f"sibling collision [{'; '.join(reasons)}]: {rel}"
        hits.append(msg)
        if hard_dup and verdict_word != "FIX-RESIDUAL":
            unresolved.append(msg + " — hard duplicate (Patch-Collapse Test); drop/merge unless proven FIX-RESIDUAL on newer commit")
        elif not sibling_addressed(verdict_text, me["slug"], other["slug"], shared_syms, shared_files):
            unresolved.append(msg + " — state root difference and why one minimal patch does not fix both in novelty.md")

    # 2. Operator ledger + known-issues files
    known_hits = []
    for f in (os.path.join(ROOT, "config", "operator-submissions.tsv"),
              glob.glob(os.path.join(ROOT, "config", "known-issues-*.md"))):
        files = f if isinstance(f, list) else [f]
        for p in files:
            if not os.path.exists(p):
                continue
            txt = open(p, errors="ignore").read().lower()
            if len(me["pre_words"] & words(txt)) / max(1, len(me["pre_words"])) > 0.25:
                msg = f"keyword overlap with {os.path.basename(p)} - read it and state the root difference in novelty.md"
                hits.append(msg)
                known_hits.append(msg)

    for h in hits:
        print("  check:", h)

    if known_hits:
        if re.search(r"root difference", verdict_text, re.I):
            print("  resolved: novelty.md states the root difference from the overlapping prior-art source")
        else:
            unresolved.extend(known_hits)

    for u in unresolved:
        print("  BLOCKED:", u)

    print(f"NOVELTY GATE: receipt present, verdict={verdict_word}; {len(hits)} check(s), {len(unresolved)} unresolved")
    return 1 if unresolved else 0


if __name__ == "__main__":
    raise SystemExit(main())
