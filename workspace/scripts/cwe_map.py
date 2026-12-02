#!/usr/bin/env python3
"""Suggest CWE ids for a Solodit corpus tag.

solodit.db holds tags, not CWE. The map in docs/cwe-map.json bridges the two so a
finding's CWE is grounded in the base data. Read-only; no SQL.

    python3 scripts/cwe_map.py --tag "Reentrancy"
    python3 scripts/cwe_map.py --list
"""
import argparse, json, os, sys

MAP_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "cwe-map.json")


def load():
    with open(MAP_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", help="a Solodit vulnerability tag")
    ap.add_argument("--list", action="store_true", help="print every tag and its CWEs")
    args = ap.parse_args()
    data = load()
    m = data["map"]
    if args.list:
        for tag in sorted(m):
            print(f"{tag:<26} {', '.join(m[tag])}")
        return
    if not args.tag:
        ap.error("--tag or --list is required")
    hit = m.get(args.tag)
    if not hit:
        print(f"no mapping for '{args.tag}'; known tags: {', '.join(sorted(m))}")
        raise SystemExit(2)
    print(", ".join(hit))


if __name__ == "__main__":
    main()
