#!/usr/bin/env python3
"""relation — answer the direction of a call relation with an exit code, not with "maybe".

The failure this replaces: an agent reads function A and function B and says "A might be
connected to B" (or "B might call A") because it cannot hold the call graph in its head.
The graph already exists as a machine artifact — `scripts/repo_flow.py` writes
`callflow.json` with one edge per call site, each carrying `kind` (internal | external |
unresolved), `method`, `from_file:from_line` and, for internal edges, the target id.

This script reads that artifact and answers one question per invocation:

  A -> B ?        (shortest call path, every hop with its file:line)
  B -> A ?        (same search, other direction — the answer is directed, never symmetric)
  neither ?       (reported as NO PATH, with the reachable set's depth so the negative is bounded)
  unknown ?       (the edge exists in the source but the resolver could not type the receiver;
                   printed as UNRESOLVED + reason + the file:line that settles it, never as a guess)

usage:
  relation.py --index <callflow.json> --a <sym>            # callees + callers + unresolved
  relation.py --index <callflow.json> --a <sym> --b <sym>  # directed path A -> B
  relation.py --index <callflow.json> --a <sym> --b <sym> --reverse   # only B -> A
  relation.py --index <callflow.json> --a <sym> --json

sym forms:  fn | Contract.fn | Contract@file.fn | path/to/file.sol:line

exit 0  the question was answered (including NO PATH — a bounded negative is an answer)
exit 2  the input is ambiguous or resolves to nothing (the caller must qualify the symbol)
exit 3  the index is missing or unreadable (run repo_flow.py first)
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict, deque
from pathlib import Path

MAX_LINES = 80


def die(code: int, message: str) -> "None":
    print(message)
    raise SystemExit(code)


def load(path: str) -> dict:
    p = Path(path)
    if not p.is_file():
        die(3, f"REFUSED: {p} is missing. Build it first: python3 scripts/repo_flow.py --source <repo> --out {p}")
    try:
        data = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError) as error:
        die(3, f"REFUSED: {p} is not readable JSON: {error}")
    if data.get("schema") != "repo-flow/1":
        die(3, f"REFUSED: {p} declares schema {data.get('schema')!r}, expected 'repo-flow/1'")
    return data


def function_index(functions: list[dict]) -> dict[str, dict]:
    return {row["id"]: row for row in functions}


def label(row: dict) -> str:
    return f"{row.get('contract')}.{row.get('function')}" if row.get("contract") else str(row.get("function"))


def match_symbol(functions: list[dict], raw: str) -> list[dict]:
    """Resolve a symbol the way a human writes it, refusing to pick when several fit."""
    symbol = raw.strip()
    if not symbol:
        return []
    hits: list[dict] = []
    if ":" in symbol and not symbol.split(":")[0].endswith(".sol:0"):
        file_part, _, line_part = symbol.rpartition(":")
        if file_part and line_part.isdigit():
            line = int(line_part)
            for row in functions:
                if str(row.get("file", "")).endswith(file_part) and int(row.get("line", -1)) == line:
                    hits.append(row)
            return hits
    for row in functions:
        name = row.get("function")
        contract = row.get("contract") or ""
        ident = f"{contract}.{name}" if contract else str(name)
        source = f"{contract}@{row.get('file')}.{name}" if contract else f"@{row.get('file')}.{name}"
        if symbol in (name, ident, source, row.get("id")):
            hits.append(row)
    return hits


def build_graph(edges: list[dict]) -> tuple[dict[str, list[dict]], dict[str, list[dict]]]:
    """internal edges are the callable relation; unresolved edges are kept apart on purpose."""
    forward: dict[str, list[dict]] = defaultdict(list)
    for edge in edges:
        if edge.get("kind") == "internal" and edge.get("to"):
            forward[edge["from"]].append(edge)
    return forward, defaultdict(list)


def shortest_path(forward: dict[str, list[dict]], start: str, goal: str, depth: int):
    queue = deque([(start, [])])
    seen = {start}
    while queue:
        node, hops = queue.popleft()
        if len(hops) > depth:
            continue
        for edge in forward.get(node, []):
            step = hops + [edge]
            if edge["to"] == goal:
                return step
            if edge["to"] not in seen:
                seen.add(edge["to"])
                queue.append((edge["to"], step))
    return None


def unresolved_from(edges: list[dict], node: str) -> list[dict]:
    return [e for e in edges if e.get("kind") == "unresolved" and e.get("from") == node]


def describe_edge(edge: dict) -> str:
    return f"{edge['from_file']}:{edge['from_line']} {edge['from_function']} --{edge.get('method')}--> {edge['to']}"


def main() -> int:
    parser = argparse.ArgumentParser(description="directed call-relation answerer")
    parser.add_argument("--index", required=True)
    parser.add_argument("--a", required=True)
    parser.add_argument("--b")
    parser.add_argument("--depth", type=int, default=6)
    parser.add_argument("--reverse", action="store_true", help="ask B -> A only")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    data = load(args.index)
    functions = data.get("functions", [])
    edges = data.get("edges", [])
    rows = function_index(functions)

    a_hits = match_symbol(functions, args.a)
    if len(a_hits) != 1:
        if not a_hits:
            die(2, f"REFUSED: no function matches {args.a!r} in {args.index} ({len(functions)} functions indexed)")
        names = ", ".join(sorted({f"{label(r)}@{r.get('file')}:{r.get('line')}" for r in a_hits})[:10])
        die(2, f"REFUSED: {args.a!r} matches {len(a_hits)} functions — qualify it: {names}")
    a = a_hits[0]

    forward, _ = build_graph(edges)
    unresolved = unresolved_from(edges, a["id"])

    if args.b is None:
        callees = forward.get(a["id"], [])
        callers = [e for e in edges if e.get("kind") == "internal" and e.get("to") == a["id"]]
        payload = {
            "a": {"id": a["id"], "label": label(a), "file": a.get("file"), "line": a.get("line")},
            "calls_out": [describe_edge(e) for e in callees],
            "called_by": [describe_edge(e) for e in callers],
            "unresolved_out": [
                {"at": f"{e['from_file']}:{e['from_line']}", "method": e.get("method"), "reason": e.get("reason")}
                for e in unresolved
            ],
        }
        if args.json:
            print(json.dumps(payload, indent=1))
            return 0
        lines = [f"A: {label(a)} ({a.get('file')}:{a.get('line')})", f"calls out ({len(callees)}):"]
        lines += [f"  -> {describe_edge(e)}" for e in callees[:MAX_LINES]] or ["  none"]
        lines.append(f"called by ({len(callers)}):")
        lines += [f"  <- {describe_edge(e)}" for e in callers[:MAX_LINES]] or ["  none"]
        if unresolved:
            lines.append(f"unresolved out ({len(unresolved)}) — unknown, and this is what settles it:")
            lines += [
                f"  ? {e['from_file']}:{e['from_line']} {e.get('method')}() reason={e.get('reason')}"
                for e in unresolved[:12]
            ]
        print("\n".join(lines))
        return 0

    b_hits = match_symbol(functions, args.b)
    if len(b_hits) != 1:
        if not b_hits:
            die(2, f"REFUSED: no function matches {args.b!r} in {args.index}")
        names = ", ".join(sorted({f"{label(r)}@{r.get('file')}:{r.get('line')}" for r in b_hits})[:10])
        die(2, f"REFUSED: {args.b!r} matches {len(b_hits)} functions — qualify it: {names}")
    b = b_hits[0]

    if args.reverse:
        path = shortest_path(forward, b["id"], a["id"], args.depth)
        direction, start, goal = f"{label(b)} -> {label(a)}", b, a
    else:
        path = shortest_path(forward, a["id"], b["id"], args.depth)
        direction, start, goal = f"{label(a)} -> {label(b)}", a, b

    if path:
        payload = {
            "relation": direction,
            "hops": len(path),
            "path": [describe_edge(e) for e in path],
        }
        if args.json:
            print(json.dumps(payload, indent=1))
            return 0
        lines = [f"{direction}: FOUND ({len(path)} hop{'s' if len(path) != 1 else ''})"]
        lines += [f"  {describe_edge(e)}" for e in path]
        print("\n".join(lines))
        return 0

    reverse_path = shortest_path(forward, goal["id"], start["id"], args.depth)
    bounded = len(forward.get(start["id"], []))
    if args.json:
        print(
            json.dumps(
                {
                    "relation": direction,
                    "result": "NO PATH",
                    "reverse": "FOUND" if reverse_path else "NO PATH",
                    "depth": args.depth,
                    "start_direct_callees": bounded,
                    "unresolved_from_start": len(unresolved_from(edges, start["id"])),
                },
                indent=1,
            )
        )
        return 0
    lines = [f"{direction}: NO PATH within depth {args.depth}"]
    lines.append(
        f"  reverse ({label(goal)} -> {label(start)}): "
        + ("FOUND — the direction you assumed is backwards" if reverse_path else "also NO PATH")
    )
    if reverse_path:
        lines += [f"    {describe_edge(e)}" for e in reverse_path]
    lines.append(f"  start has {bounded} direct callee(s); negative is bounded to depth {args.depth}")
    loose = unresolved_from(edges, start["id"])
    if loose:
        lines.append(f"  UNRESOLVED out of {label(start)} ({len(loose)}) — a path through these is unknown:")
        lines += [
            f"    ? {e['from_file']}:{e['from_line']} {e.get('method')}() reason={e.get('reason')}"
            for e in loose[:8]
        ]
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
