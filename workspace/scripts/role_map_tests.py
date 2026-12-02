#!/usr/bin/env python3
"""A test helper is not an audit surface, and a coverage number that counts it is wrong.

The role map marks a Rust function `test-only` from three facts: the file path is under a
`tests/` directory, the name starts with `test_`/`new_`, or the name ends with `_for_test`.
That misses the most common layout - `#[cfg(test)] mod tests { ... }` at the bottom of an
implementation file - so every helper inside it is classified `unknown` and then counted as
an abandoned production function. Measured 2026-11-22: 24 of the 65 abandoned functions in
the 1inch run were helpers inside `validation_helpers.rs`'s `#[cfg(test)] mod tests`
(`deploy_spl_token`, `expect_success`, `validation_test_contract`, ...).

This script recomputes the fact from the source and refuses the map when it disagrees.
`--apply` rewrites `classification` to `test-only` for exactly those rows.
"""
import argparse, csv, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = re.compile(r"#\[cfg\(test\)\]")
MOD = re.compile(r"^\s*(?:pub\s+)?mod\s+\w+\s*\{", re.M)
TESTFN = re.compile(r"#\[(?:tokio::)?test\]")

def test_start(text):
    """Line (1-based) where the cfg(test) module starts, or None."""
    m = CFG.search(text)
    if not m:
        return None
    # the module header follows within a few lines; any function after it is inside
    tail = text[m.end():]
    mm = MOD.search(tail)
    if not mm:
        return None
    return text[: m.end() + mm.start()].count("\n") + 1

def test_fns(text):
    """Lines of functions annotated with #[test]."""
    return {text[: m.start()].count("\n") + 1 for m in TESTFN.finditer(text)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=None)
    ap.add_argument("--auto", action="store_true", help="newest run with a ROLE-MAP.tsv")
    ap.add_argument("--root", default=None, help="repo root the ROLE-MAP paths are relative to")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    run_arg = a.run
    if a.auto or not run_arg:
        cands = []
        base = os.path.join(ROOT, "audits")
        for name in os.listdir(base):
            rp = os.path.join(base, name, "ROLE-MAP.tsv")
            if os.path.exists(rp):
                cands.append((os.path.getmtime(rp), os.path.join("audits", name)))
        cands.sort()
        if not cands:
            print("role_map_tests: no run with a ROLE-MAP.tsv")
            return 2
        run_arg = cands[-1][1]
    d = run_arg if os.path.isabs(run_arg) else os.path.join(ROOT, run_arg)
    rp = os.path.join(d, "ROLE-MAP.tsv")
    rows = list(csv.DictReader(open(rp, newline="", encoding="utf-8", errors="ignore"), delimiter="\t"))
    if not rows or "source_path" not in rows[0]:
        print("role_map_tests: ROLE-MAP.tsv missing source_path")
        return 2
    root = a.root
    if not root:
        # the map paths are repo-relative; find a checkout that contains one of them
        for cand in sorted(os.listdir(os.path.join(ROOT, "targets"))):
            p = os.path.join(ROOT, "targets", cand)
            if os.path.isdir(p) and os.path.exists(os.path.join(p, rows[0]["source_path"])):
                root = p
                break
    if not root:
        print("role_map_tests: cannot locate the checkout the ROLE-MAP paths are relative to")
        return 2
    cache = {}
    wrong = []
    for r in rows:
        if r.get("classification") == "test-only":
            continue
        src = r.get("source_path") or ""
        if not src.endswith(".rs"):
            continue
        if src not in cache:
            try:
                cache[src] = open(os.path.join(root, src), encoding="utf-8", errors="ignore").read()
            except OSError:
                cache[src] = ""
        text = cache[src]
        if not text:
            continue
        line = int(float(r.get("line") or 0))
        start = test_start(text)
        if (start and line > start) or line in test_fns(text):
            wrong.append(r)
    print(f"role_map_tests: {d} rows={len(rows)} misclassified_test_only={len(wrong)}")
    for r in wrong[:12]:
        print(f"  {r['source_path']}:{r['line']} {r['function']} ({r['classification']})")
    if not wrong:
        print("VERDICT: every test-module function is marked test-only")
        return 0
    if a.apply:
        ids = {id(r) for r in wrong}
        for r in rows:
            if id(r) in ids:
                r["classification"] = "test-only"
        with open(rp, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, delimiter="\t", fieldnames=list(rows[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(f"applied: {len(wrong)} row(s) -> test-only")
        return 0
    print("REFUSED: a test-module function is counted as a production site; run with --apply")
    return 1

if __name__ == "__main__":
    raise SystemExit(main())
