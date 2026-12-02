#!/usr/bin/env python3
"""Refuse dispositions that cite a file the program did not list.

Scope is closed: a row whose site is outside IN-SCOPE.txt has no band, however
good its reasoning. This is a read-only check on a TSV produced by a run.

    python3 scripts/scope_check.py audits/aqua-20261111/DISPOSITIONS.tsv \
        --scope audits/aqua-20261111/IN-SCOPE.txt

Exit 0 when every cited path is listed, 1 when one is not.
"""
import argparse
import os
import re
import sys

SITE_LINE = re.compile(r"^(?P<path>[^\s:][^:]*?)(?::\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*)?$")


def load_scope(path):
    allowed = []
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            allowed.append(parts[-1].lstrip("./"))
    return allowed


def split_sites(cell):
    """Every site in a cell: multi-site cells are ;-separated and may trail prose after
    the path. Each part is parsed with SITE_LINE; a bare word run after the path is prose."""
    out = []
    for part in cell.strip().strip("`").split(";"):
        part = part.strip()
        if not part:
            continue
        # a label may precede the path (e.g. "swap-vm src/instructions/Balances.sol:97");
        # the site is the first token containing a slash, else the first token
        toks = part.split()
        first = next((t for t in toks if "/" in t), toks[0] if toks else part)
        match = SITE_LINE.match(first)
        out.append(match.group("path").lstrip("./") if match else first)
    return out


def split_site(cell):
    sites = split_sites(cell)
    return sites[0] if sites else cell


def in_scope(site, allowed):
    return any(site == entry or site.endswith("/" + entry) or entry.endswith("/" + site) for entry in allowed)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rows")
    parser.add_argument("--scope", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if not os.path.exists(args.rows):
        print(f"missing rows file: {args.rows}", file=sys.stderr)
        return 2
    allowed = load_scope(args.scope)
    if not allowed:
        print(f"scope file lists no files: {args.scope}", file=sys.stderr)
        return 2

    header, outside, inside, total = None, [], 0, 0
    with open(args.rows, encoding="utf-8") as handle:
        for raw in handle:
            if not raw.strip():
                continue
            cells = raw.rstrip("\n").split("\t")
            if header is None:
                header = cells
                continue
            total += 1
            # the site column: a DISPOSITIONS-style file has it first; COVERAGE.tsv names it 'surface'
            site_idx = 0
            for cand in ("surface", "site", "sites"):
                if cand in header:
                    site_idx = header.index(cand)
                    break
            sites = split_sites(cells[site_idx] if site_idx < len(cells) else "")
            sites = [x for x in sites if x and x not in ("-", "n/a")]
            if not sites:
                outside.append({"row": total, "site": cells[site_idx:site_idx+1], "why": "no site"})
                continue
            # a claim is reportable only when EVERY cited site is a listed asset (rule 10)
            bad = [x for x in sites if not in_scope(x, allowed)]
            if bad:
                outside.append({"row": total, "site": bad[0], "why": "not a listed asset"})
            else:
                inside += 1

    if args.json:
        import json
        print(json.dumps({"rows": total, "in_scope": inside, "out_of_scope": outside,
                          "scope_files": len(allowed)}, indent=2))
    else:
        print(f"rows {total}  in-scope {inside}  out-of-scope {len(outside)}  scope files {len(allowed)}")
        for item in outside:
            print(f"  row {item['row']}: {item['site']} — {item['why']}")
    return 1 if outside else 0


if __name__ == "__main__":
    sys.exit(main())
