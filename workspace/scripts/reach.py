#!/usr/bin/env python3
"""reach — which public entry actually reaches a private formula.

The direction question is never "fuzz the private function". It is "which reachable
public path moves the value that formula guards". This reads a map's PATHS.tsv and
answers that with the call graph.

Usage:
  reach.py <map-dir> <function> [--depth 4]
Exit 0 path found (printed), 1 no public caller in the mapped set, 2 bad input.
"""
from __future__ import annotations

import argparse
import sys
from collections import deque
from pathlib import Path


def load(map_dir: Path) -> list[dict[str, str]]:
    p = map_dir / "PATHS.tsv"
    if not p.is_file():
        raise SystemExit(f"REFUSED: {p} missing (run code_map.py first)")
    lines = p.read_text().splitlines()
    head = lines[0].split("\t")
    return [dict(zip(head, ln.split("\t"))) for ln in lines[1:] if ln.strip()]


def calls_of(row: dict[str, str]) -> set[str]:
    return {c.strip().split("(")[0].split(".")[-1]
            for c in (row.get("calls") or "").split(",") if c.strip()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("map_dir")
    ap.add_argument("function")
    ap.add_argument("--depth", type=int, default=4)
    a = ap.parse_args()

    rows = load(Path(a.map_dir))
    by_name: dict[str, list[dict[str, str]]] = {}
    callers: dict[str, list[dict[str, str]]] = {}
    for r in rows:
        by_name.setdefault(r["function"], []).append(r)
        for c in calls_of(r):
            callers.setdefault(c, []).append(r)

    if a.function not in by_name:
        print(f"REFUSED: {a.function} not in PATHS.tsv", file=sys.stderr)
        return 2

    # BFS upward through callers until a public/external function is reached.
    seen = {a.function}
    q = deque([(a.function, [a.function])])
    while q:
        fn, path = q.popleft()
        if len(path) > a.depth + 1:
            continue
        for caller in callers.get(fn, []):
            name = caller["function"]
            if name in seen:
                continue
            seen.add(name)
            new_path = [name] + path
            if caller.get("visibility") in ("public", "external"):
                print(f"public path: {' -> '.join(new_path)}")
                print(f"entry: {caller['file']}:{caller['line']} "
                      f"{caller['visibility']} {caller.get('mutability','')}")
                return 0
            q.append((name, new_path))

    print(f"no public path within depth {a.depth}: {a.function} is not reachable "
          f"from an external entry in this map")
    print("direction: the finding is the reachability itself (dead guard or "
          "test-only path), not a fuzz target")
    return 1


if __name__ == "__main__":
    sys.exit(main())
