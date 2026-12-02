#!/usr/bin/env python3
"""Every mapping tool names what consumes it, or it is not an environment tool.

The operator's question (2026-11-22): a directory of mapping scripts that nobody consumes is
clutter, and clutter makes an agent choose a tool by name instead of by what the gate reads.
The answer is not "delete them all"; it is a manifest where each row carries the consumer, and
a check that refuses the next mapping script that arrives without one.

Rules, in order:
  1. every mapping-shaped script in scripts/ has a row in config/map-tools.tsv, else refuse
  2. every row's file exists (a row whose file is gone is stale bookkeeping)
  3. a kept producer reaches a gate or a tool plugin, directly or through another producer
  4. a runtime row's consumer exists (it is served by a process, not by a gate)
  5. a retire row's file is gone (archived) and no AGENTS.md line names it

Exit 0 clean, 1 refused.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, "config", "map-tools.tsv")
AGENTS = os.path.join(ROOT, "AGENTS.md")
SCRIPTS = os.path.join(ROOT, "scripts")
MAP_NAME = re.compile(r"(map|index|graph|diagram|lane|codebook|census)", re.I)
MAP_EXT = (".py", ".mjs", ".js")


def load():
    out = []
    with open(MANIFEST, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            cells = line.split("\t")
            if len(cells) < 5:
                raise SystemExit(f"REFUSED: manifest row has {len(cells)} cells, needs 5: {line!r}")
            out.append(dict(zip(("tool", "kind", "consumer", "status", "note"), cells)))
    return out


def consumers(row):
    return [c.strip() for c in row["consumer"].split(",") if c.strip() and c.strip() != "-"]


def resolve(name):
    """A consumer is a script basename, a repo-relative path, or a plugin path."""
    if "/" in name or name.endswith((".md", ".json", ".tsv")):
        return os.path.join(ROOT, name)
    local = os.path.join(SCRIPTS, name)
    return local if os.path.exists(local) else os.path.join(ROOT, name)


def reaches_gate(tool, by_tool, seen=None):
    seen = seen or set()
    if tool in seen:
        return False
    seen.add(tool)
    row = by_tool.get(tool)
    if not row:
        return False
    for c in consumers(row):
        if c.startswith("plugins/"):
            return True
        child = by_tool.get(c)
        if child and child["kind"] == "gate":
            return True
        if child and child["kind"] == "producer" and reaches_gate(c, by_tool, seen):
            return True
    return False


def main(argv):
    table = load()
    by_tool = {r["tool"]: r for r in table}
    present = set(os.listdir(SCRIPTS))
    mapping = {n for n in present if n.endswith(MAP_EXT) and MAP_NAME.search(n)}
    agents_text = open(AGENTS, encoding="utf-8").read() if os.path.exists(AGENTS) else ""
    problems = []

    for name in sorted(mapping - set(by_tool)):
        problems.append(
            f"unmanifested mapping tool scripts/{name}: declare its consumer in config/map-tools.tsv "
            f"or do not add it"
        )
    for tool, row in sorted(by_tool.items()):
        if row["status"] == "retire":
            if tool in present:
                problems.append(f"retired tool scripts/{tool} is still present: archive it before the row says retire")
            if tool in agents_text:
                problems.append(f"AGENTS.md still names retired tool {tool}: remove the command line it names")
            continue
        if tool not in present:
            problems.append(f"manifest names scripts/{tool} but the file does not exist")
            continue
        for c in consumers(row):
            if not os.path.exists(resolve(c)):
                problems.append(f"{tool}: consumer {c} does not exist")
        if row["kind"] == "producer" and not reaches_gate(tool, by_tool):
            problems.append(
                f"{tool}: a kept producer needs a gate or a tool plugin in its consumer graph "
                f"(a producer no gate reads is a picture, not an environment tool)"
            )
        if row["kind"] == "runtime" and not consumers(row):
            problems.append(f"{tool}: a runtime tool names the process that serves it")

    print(f"map_inventory: manifest={len(table)} mapping_scripts={len(mapping)} "
          f"keep={sum(1 for r in table if r['status'] == 'keep')} "
          f"runtime={sum(1 for r in table if r['status'] == 'runtime')} "
          f"retired={sum(1 for r in table if r['status'] == 'retire')}")
    for p in problems:
        print(f"  - {p}")
    if problems:
        print(f"REFUSED: {len(problems)} problem(s)")
        return 1
    print("OK: every mapping tool declares its consumer, and every retired tool is gone")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
