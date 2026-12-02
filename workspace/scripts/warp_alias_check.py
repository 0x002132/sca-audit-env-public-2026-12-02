#!/usr/bin/env python3
"""warp_alias_check.py -- gate for the vm.warp / block.timestamp rematerialization trap.

A local derived from block.timestamp or block.blocknumber and referenced after a
vm.warp / vm.roll in the same function can be rematerialized by the solc optimizer
(valid under EVM transaction-constant semantics) and silently read the post-warp
value. Receipt: audits/1inch-20261117/unit-U28-notes.md S7 ("start must not drift:
1000001 != 1000000"). Fix pattern: use literal timestamps in test constants.

Usage:
  python3 scripts/warp_alias_check.py --check <root> [<root> ...]
  python3 scripts/warp_alias_check.py <root> [<root> ...]      # report only

Exit 1 when --check finds any crossing; exit 0 otherwise.
"""
import argparse
import re
import sys
from pathlib import Path

DECL = re.compile(r"\b(?:uint\d+|int\d+)\s+(\w+)\s*=\s*(?:uint\d+\s*\(\s*)?block\.(?:timestamp|number)")
WARP = re.compile(r"\bvm\.(?:warp|roll)\s*\(")
FN = re.compile(r"^\s*function\s+\w+")


def scan_file(path):
    hits = []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    fn_start = None
    fn_vars = {}
    for i, line in enumerate(lines):
        if FN.match(line):
            fn_start = i
            fn_vars = {}
        if fn_start is None:
            continue
        for m in DECL.finditer(line):
            fn_vars.setdefault(m.group(1), []).append(i)
        if WARP.search(line):
            for name, decls in fn_vars.items():
                for d in decls:
                    if d >= i:
                        continue
                    for j in range(i + 1, len(lines)):
                        if FN.match(lines[j]):
                            break
                        if re.search(r"\b" + re.escape(name) + r"\b", lines[j]):
                            hits.append((path, d + 1, name, i + 1))
                            break
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    all_hits = []
    for root in args.roots:
        r = Path(root)
        files = r.rglob("*.sol") if r.is_dir() else [r]
        for f in files:
            all_hits.extend(scan_file(f))

    for path, decl, name, warp in all_hits:
        print(f"WARP-ALIAS {path}:{decl} local `{name}` derived from block context is referenced after vm.warp/roll at line {warp}")
    print(f"warp_alias_check: files_with_hits={len({h[0] for h in all_hits})} hits={len(all_hits)}")
    if args.check and all_hits:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
