#!/usr/bin/env python3
"""Index a target's test fixtures so an arm starts from a runnable harness.

Measured reason (2026-11-21, v4lend run): the first blind arms could not build at all
(`lib/uniswap-hooks` empty), and every later arm that wanted a PoC had to write its own
harness: a `MockV4Oracle` with a settable TWAP, a `P5Trader` unlock wrapper, a warped
time base, a lease stack. The pass-4 settlement showed the cost of getting a double wrong
(a fixture that stands in for a damper must reproduce the damper's DATA SOURCE), and the
pass-6c cascade needed the same mock again. Those fixtures already exist in the repo; the
arm just cannot see them from the brief.

This script reads the target's `test/` tree and writes one table: the base contracts, the
deploy helpers they expose, the mock doubles with their setters, and which tests need a
fork RPC. It is a map, not a runner: it never executes a test.

    python3 scripts/fixture_index.py --root .tmp/v4lend-blind/repo \
      --out audits/v4lend-20261121/FIXTURES.md

Exit 0 indexed, 2 refused (no test directory / no base contract), 3 bad input.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DECL = re.compile(r"^\s*(?:abstract\s+)?contract\s+(\w+)\s*(?:is\s+([^{]+))?\{", re.M)
FUNC = re.compile(r"^\s*function\s+(\w+)\s*\(([^)]*)\)\s*([^;{]*)\{", re.M)
SETTER = re.compile(r"^\s*function\s+(set\w+|mock\w+)\s*\(", re.M)
IMPORT = re.compile(r'^\s*import\s+(?:\{[^}]*\}\s+from\s+)?"([^"]+)"', re.M)
FORK = re.compile(r"vm\.createSelectFork|vm\.createFork|MAINNET_RPC_URL|forkBlockNumber|rpcUrl")
WARP = re.compile(r"vm\.warp\(")
SNAP = re.compile(r"vm\.snapshotState\(|vm\.revertToState\(")


def base_of(bases: str | None) -> list[str]:
    if not bases:
        return []
    return [b.strip() for b in bases.replace("\n", " ").split(",") if b.strip()]


def scan(root: Path) -> dict:
    test = root / "test"
    if not test.is_dir():
        return {"error": f"no test directory under {root}"}
    contracts: list[dict] = []
    mocks: list[dict] = []
    for path in sorted(test.rglob("*.sol")):
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        for m in DECL.finditer(text):
            name, bases = m.group(1), m.group(2)
            body_start = m.end()
            body = text[body_start : body_start + 200_000]
            funcs = [f"{f.group(1)}({f.group(2).strip()[:60]})" for f in FUNC.finditer(body)]
            setters = [s.group(1) for s in SETTER.finditer(body)]
            row = {
                "file": rel,
                "contract": name,
                "bases": base_of(bases),
                "functions": funcs,
                "setters": setters,
                "fork": bool(FORK.search(body)),
                "warp": bool(WARP.search(body)),
                "snapshot": bool(SNAP.search(body)),
                "imports": sorted(set(IMPORT.findall(text)))[:6],
            }
            contracts.append(row)
            if name.startswith("Mock") or "mock" in rel.lower():
                mocks.append(row)
    if not any(c["bases"] for c in contracts):
        return {"error": f"no contract with an inheritance base under {test}"}
    return {"contracts": contracts, "mocks": mocks, "test_dir": str(test)}


def render(scan_result: dict, root: Path) -> str:
    cs = scan_result["contracts"]
    mocks = scan_result["mocks"]
    bases: dict[str, list[dict]] = {}
    for c in cs:
        for b in c["bases"]:
            b = re.sub(r"\s+", " ", b).strip()
            if b:
                bases.setdefault(b, []).append(c)
    out = [
        f"# Fixtures available in `{root}`",
        "",
        f"{len(cs)} contracts across `test/`. Use these instead of writing a harness from zero:",
        "a double that stands in for a damper must reproduce the damper's data source, not only",
        "its interface (measured 2026-11-21, pass-4 settlement), so prefer the repo's own mock and",
        "add a setter only when the class you test needs one.",
        "",
        "## Base contracts (inherit one of these to get the stack)",
        "",
        "| base | inherited by | file |",
        "|---|---|---|",
    ]
    for base, kids in sorted(bases.items(), key=lambda kv: -len(kv[1])):
        if len(kids) == 0:
            continue
        sample = kids[0]["file"]
        out.append(f"| `{base}` | {len(kids)} | `{sample}` |")

    out += ["", "## Deploy / setup helpers", "", "| contract | helper |", "|---|---|"]
    for c in cs:
        helpers = [f for f in c["functions"] if re.match(r"^(deploy|_deploy|setUp|_start|_new|_configure|_arm)", f)]
        if helpers:
            out.append(f"| `{c['contract']}` | {', '.join('`' + h + '`' for h in helpers[:8])} |")

    out += ["", "## Mock doubles and their setters", "", "| mock | setters | file |", "|---|---|---|"]
    for m in mocks:
        out.append(
            f"| `{m['contract']}` | {', '.join('`' + s + '`' for s in m['setters'][:10]) or '-'} | `{m['file']}` |"
        )

    fork_files = sorted({c["file"] for c in cs if c["fork"]})
    out += ["", "## Tests that need a fork RPC", ""]
    if fork_files:
        out += [f"- `{f}`" for f in fork_files]
        out += [
            "",
            "Run them with `MAINNET_RPC_URL=https://eth.drpc.org` (measured working 2026-11-21;",
            "`https://ethereum-rpc.publicnode.com` returns HTTP 403 for archive blocks).",
        ]
    else:
        out.append("- none detected")
    out += ["", "## Time and state control already in use", ""]
    for label, key in (("vm.warp", "warp"), ("vm.snapshotState / revertToState", "snapshot")):
        users = sorted({c["contract"] for c in cs if c[key]})
        out.append(f"- {label}: {', '.join('`' + u + '`' for u in users[:12]) or 'none detected'}")
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root)
    if not root.is_absolute():
        root = (ROOT / root).resolve()
    if not root.is_dir():
        print(f"REFUSED exit=3: {root} is not a directory", file=sys.stderr)
        return 3
    result = scan(root)
    if "error" in result:
        print(f"REFUSED exit=2: {result['error']}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps({k: result[k] for k in ("test_dir",)}, indent=2))
    text = render(result, root)
    if a.out:
        out = Path(a.out)
        if not out.is_absolute():
            out = ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"fixture_index: wrote {out} ({len(result['contracts'])} contracts, {len(result['mocks'])} mocks)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
