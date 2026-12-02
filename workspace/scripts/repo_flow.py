#!/usr/bin/env python3
"""Build a repository-wide call-flow index.

`repo_scan.py` already parses every Solidity/Move file, every entry point and
the call edges between them. This script turns that raw scan into a stable
call-flow document with one node per function, one edge per call site, explicit
unresolved reasons, per-file coverage, and the entry-point flows. It does not
invent semantic paths and it does not replace the audit ledger.

Usage:
  python3 scripts/repo_flow.py --source <repo-root> --out <repo-flow.json>
  python3 scripts/repo_flow.py --source <repo-root> --out <repo-flow.json> \
      --include-vendor --markdown <repo-flow.md>
  python3 scripts/repo_flow.py --scan <repo_scan.json> --out <repo-flow.json>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from repo_scan import build_scan, git_head  # noqa: E402

SCHEMA = "repo-flow/1"
DEEP_LANGUAGES = {"solidity", "move"}


def is_vendor(path: str) -> bool:
    parts = str(path).split("/")
    return bool(parts) and parts[0] in {"lib", "vendor", "node_modules"}


PROTOCOL_ROOTS = ("src/", "script/")
NON_PROTOCOL_MOVE_DIRS = {
    "dependencies", "tests", "test", "build", "examples",
    "node_modules", "lib", "vendor",
}


def is_protocol_source_path(path: str) -> bool:
    """Return whether a file is a protocol entry surface.

    Foundry projects keep Solidity under ``src/``; Hardhat and many audited
    repositories keep it under ``contracts/``. Sui Move modules live under
    ``<package>/sources/``. Test, mock and dependency trees are excluded; this
    is a layout rule, not a claim that every file under ``contracts/`` is core.
    """
    value = str(path or "")
    parts = value.split("/")
    if value.startswith("src/"):
        return True
    if "sources" in parts:
        return not any(part in NON_PROTOCOL_MOVE_DIRS for part in parts[:-1])
    if parts and parts[0] == "contracts":
        excluded = {"test", "tests", "mock", "mocks", "test-harness", "dependencies"}
        return not any(part in excluded for part in parts[:-1])
    return False


def is_protocol_path(path: str) -> bool:
    """Return whether a file belongs to the protocol or its deployment surface."""
    return str(path or "").startswith(PROTOCOL_ROOTS) or is_protocol_source_path(path)


def parse_depth(language: str) -> str:
    return "deep" if language in DEEP_LANGUAGES else "inventory"


def function_key(contract: str, file_path: str, name: str, line) -> str:
    return f"{contract}@{file_path}.{name}@{line}"


def build_index(scan: dict) -> dict:
    files = scan.get("files") or {}
    records = list(scan.get("contract_records") or [])
    records.extend(scan.get("move_records") or [])
    if not records:
        records = list((scan.get("contracts") or {}).values())

    functions = []
    function_ids = {}
    function_sites = defaultdict(list)
    sites_by_contract_method = defaultdict(list)
    per_file = defaultdict(lambda: {"functions": 0, "out": 0, "in": 0, "unresolved": 0})
    for rec in records:
        if not isinstance(rec, dict):
            continue
        file_path = rec.get("file") or ""
        layer = rec.get("layer") or ""
        vendor = is_vendor(file_path)
        language = rec.get("language") or ("move" if rec.get("kind") == "module" else "solidity")
        for fn in rec.get("functions") or []:
            key = function_key(rec.get("name") or "", file_path, fn.get("name") or "", fn.get("line"))
            item = {
                "id": key,
                "contract": rec.get("name"),
                "function": fn.get("name"),
                "file": file_path,
                "line": fn.get("line"),
                "visibility": fn.get("visibility"),
                "mutability": fn.get("mutability"),
                "language": language,
                "entry": bool(fn.get("entry")),
                "layer": layer,
                "vendor": vendor,
                "declaration": bool(fn.get("declaration")),
                "guards": list(fn.get("guards") or []) + [
                    str(item.get("condition")) for item in fn.get("modifier_guards") or []
                    if item.get("condition")
                ],
                "modifier_guards": list(fn.get("modifier_guards") or []),
                "reads": [str(v.get("name")) for v in fn.get("reads") or [] if v.get("name")],
                "writes": [
                    f"{v.get('name')}.{v.get('field')}" if v.get("field") else str(v.get("name"))
                    for v in fn.get("writes") or [] if v.get("name")
                ],
                "locals": list(fn.get("locals") or []),
                "params": list(fn.get("params_typed") or fn.get("params") or []),
            }
            functions.append(item)
            function_ids[key] = item
            function_sites[(item["contract"], file_path, item["function"])].append(item)
            sites_by_contract_method[(item["contract"], item["function"])].append(item)
            per_file[file_path]["functions"] += 1
    for site_records in function_sites.values():
        site_records.sort(key=lambda item: (int(item.get("line") or 0), item["id"]))
    for site_records in sites_by_contract_method.values():
        site_records.sort(key=lambda item: (int(item.get("line") or 0), item["id"]))

    edges = []
    for edge in scan.get("call_edges") or []:
        from_file = edge.get("from_file") or ""
        resolved = edge.get("resolved")
        to_file = (resolved or {}).get("file") or ""
        from_key = function_key(
            edge.get("from_contract") or "", from_file,
            edge.get("from_function") or "", edge.get("from_line"),
        )
        if from_key not in function_ids:
            site = sites_by_contract_method.get(
                (edge.get("from_contract") or "", edge.get("from_function") or "")
            ) or []
            if site:
                from_key = site[0]["id"]
                from_file = site[0]["file"]
        to_key = None
        if resolved:
            site = function_sites.get((resolved.get("contract"), to_file, resolved.get("method"))) or []
            if not site:
                site = sites_by_contract_method.get(
                    (resolved.get("contract") or "", resolved.get("method") or "")
                ) or []
            to_key = site[0]["id"] if site else function_key(
                resolved.get("contract") or "", to_file,
                resolved.get("method") or "", None,
            )
        item = {
            "from": from_key,
            "from_contract": edge.get("from_contract"),
            "from_function": edge.get("from_function"),
            "from_file": from_file,
            "from_line": edge.get("from_line"),
            "from_layer": edge.get("from_layer"),
            "from_vendor": is_vendor(from_file),
            "receiver": edge.get("receiver"),
            "method": edge.get("method"),
            "to": to_key,
            "to_contract": (resolved or {}).get("contract"),
            "to_file": to_file or None,
            "to_layer": (resolved or {}).get("layer"),
            "to_vendor": is_vendor(to_file) if to_file else None,
            "kind": (resolved or {}).get("kind") or "unresolved",
            "ambiguity": (resolved or {}).get("ambiguity"),
            "reason": edge.get("reason"),
        }
        edges.append(item)
        per_file[from_file]["out"] += 1
        if resolved:
            if to_file:
                per_file[to_file]["in"] += 1
        else:
            per_file[from_file]["unresolved"] += 1

    file_nodes = {}
    for path, entry in files.items():
        stats = per_file.get(path, {})
        language = entry.get("language") or "other"
        file_nodes[path] = {
            "language": language,
            "layer": entry.get("layer"),
            "vendor": is_vendor(path),
            "bytes": entry.get("bytes"),
            "sha256": entry.get("sha256"),
            "parse_depth": parse_depth(language),
            "contracts": list(entry.get("contracts") or []),
            "functions": stats.get("functions", 0),
            "call_edges_out": stats.get("out", 0),
            "call_edges_in": stats.get("in", 0),
            "unresolved_out": stats.get("unresolved", 0),
        }

    def entry_kind(fn: dict) -> str | None:
        # Sui Move has two external surfaces: an ``entry`` function is callable
        # from a transaction, and a ``public`` function is callable from another
        # module. Both are recorded, with the distinction kept explicit.
        if fn.get("language") == "move":
            if fn.get("entry"):
                return "entry"
            return "public" if fn.get("visibility") == "public" else None
        if fn.get("visibility") == "external":
            return "external"
        return "public" if fn.get("visibility") == "public" else None

    def is_entry_function(fn: dict) -> bool:
        return entry_kind(fn) is not None

    entry_points = [
        {
            "id": fn["id"], "contract": fn["contract"], "function": fn["function"],
            "file": fn["file"], "line": fn["line"], "layer": fn["layer"],
            "language": fn["language"], "entry": fn["entry"],
            "entry_kind": entry_kind(fn),
            "vendor": fn["vendor"], "visibility": fn["visibility"],
        }
        for fn in functions
        if not fn["declaration"] and is_entry_function(fn)
    ]

    unresolved = [edge for edge in edges if edge["kind"] == "unresolved"]
    reasons = Counter(edge.get("reason") or "unresolved" for edge in unresolved)
    by_layer = Counter()
    unresolved_by_layer = Counter()
    for edge in edges:
        layer = "vendor" if edge.get("from_vendor") else (edge.get("from_layer") or "unknown")
        by_layer[layer] += 1
        if edge["kind"] == "unresolved":
            unresolved_by_layer[layer] += 1

    protocol_edges = [e for e in edges if is_protocol_source_path(e.get("from_file") or "")]
    protocol_unresolved = [e for e in protocol_edges if e["kind"] == "unresolved"]
    protocol_internal = [
        e for e in protocol_edges
        if is_protocol_source_path(e.get("to_file") or "")
    ]
    flows = scan.get("flows") or []
    protocol_flows = [f for f in flows if is_protocol_path(f.get("entrypoint") or "")]

    graph = defaultdict(list)
    for edge in edges:
        if edge.get("to"):
            graph[edge["from"]].append(edge["to"])
    for targets in graph.values():
        targets[:] = sorted(set(targets))

    def reachable(start: str, limit: int = 250) -> list[str]:
        seen = set()
        stack = [start]
        while stack and len(seen) < limit:
            current = stack.pop()
            for target in graph.get(current, []):
                if target in function_ids and target not in seen:
                    seen.add(target)
                    stack.append(target)
        return sorted(seen)

    protocol_entries = [
        fn for fn in functions
        if not fn["vendor"] and not fn["declaration"]
        and is_protocol_source_path(fn.get("file") or "")
        and is_entry_function(fn)
    ]
    path_candidates = []
    for entry in sorted(protocol_entries, key=lambda item: (item["file"], item["line"] or 0, item["function"])):
        reached = reachable(entry["id"])
        reachable_nodes = [entry["id"], *reached]
        writes = sorted({name for node_id in reachable_nodes for name in function_ids[node_id]["writes"]})
        reads = sorted({name for node_id in reachable_nodes for name in function_ids[node_id]["reads"]})
        guards = sorted({guard for node_id in reachable_nodes for guard in function_ids[node_id]["guards"]})
        unresolved_calls = sorted({
            f"{edge.get('receiver')}.{edge.get('method')}"
            for edge in edges
            if edge["from"] in reachable_nodes and edge["kind"] == "unresolved"
        })
        path_candidates.append({
            "id": f"candidate-{entry['contract']}-{entry['function']}-{entry['line']}",
            "entry": entry["id"],
            "contract": entry["contract"],
            "function": entry["function"],
            "file": entry["file"],
            "line": entry["line"],
            "layer": entry["layer"],
            "language": entry["language"],
            "entry_kind": entry_kind(entry),
            "guards": guards,
            "state_reads": reads,
            "state_writes": writes,
            "first_hops": graph.get(entry["id"], [])[:25],
            "reachable_count": len(reached),
            "reachable_functions": reached,
            "unresolved_calls": unresolved_calls,
            "status": "machine_candidate",
        })

    by_language = Counter(node["language"] for node in file_nodes.values())
    by_file_layer = Counter(
        "vendor" if node["vendor"] else (node["layer"] or "unknown")
        for node in file_nodes.values()
    )
    depth_counts = Counter(node["parse_depth"] for node in file_nodes.values())
    vendor_files = sum(1 for node in file_nodes.values() if node["vendor"])
    vendor_functions = sum(1 for fn in functions if fn["vendor"])

    doc = {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_root": str(Path(scan.get("source_root") or ".").resolve()),
        "commit": scan.get("commit") or git_head(Path(scan.get("source_root") or ".")),
        "scan_sha256": scan.get("sha256"),
        "totals": {
            "files": len(file_nodes),
            "vendor_files": vendor_files,
            "protocol_files": len(file_nodes) - vendor_files,
            "functions": len(functions),
            "functions_by_language": dict(Counter(fn["language"] for fn in functions)),
            "vendor_functions": vendor_functions,
            "declarations": sum(1 for fn in functions if fn["declaration"]),
            "call_edges": len(edges),
            "resolved_edges": len(edges) - len(unresolved),
            "unresolved_edges": len(unresolved),
            "entry_points": len(entry_points),
            "flows": len(flows),
            "protocol_flows": len(protocol_flows),
            "path_candidates": len(path_candidates),
        },
        "coverage": {
            "by_language": dict(by_language),
            "by_layer": dict(by_file_layer),
            "parse_depth": dict(depth_counts),
            "edges_by_layer": dict(by_layer),
            "unresolved_by_layer": dict(unresolved_by_layer),
            "unresolved_reasons": dict(reasons),
            "protocol": {
                "files": sum(1 for path in file_nodes if is_protocol_path(path)),
                "functions": sum(1 for fn in functions if is_protocol_path(fn.get("file") or "")),
                "edges": len(protocol_edges),
                "resolved_edges": len(protocol_edges) - len(protocol_unresolved),
                "unresolved_edges": len(protocol_unresolved),
                "internal_edges": len(protocol_internal),
                "unresolved_reasons": dict(Counter(e.get("reason") or "unresolved" for e in protocol_unresolved)),
            },
        },
        "files": file_nodes,
        "functions": functions,
        "edges": edges,
        "entry_points": entry_points,
        "flows": flows,
        "path_candidates": path_candidates,
        "path_candidate_summary": {
            "count": len(path_candidates),
            "with_reachable_calls": sum(1 for item in path_candidates if item["reachable_count"]),
            "total_reachable_links": sum(item["reachable_count"] for item in path_candidates),
            "with_unresolved_calls": sum(1 for item in path_candidates if item["unresolved_calls"]),
        },
        "unresolved_summary": {
            "count": len(unresolved),
            "by_reason": dict(reasons),
            "top_receivers": Counter(
                f"{e.get('receiver')}.{e.get('method')}" for e in unresolved
            ).most_common(40),
        },
        "limitations": [
            "Solidity/Move are parsed deeply; TypeScript, JavaScript, Python, shell, docs, JSON/YAML/TOML are inventoried only. Rust, Go, Cairo, Sway, Func, Tact and Daml are not indexed by this call-flow builder; use deepmap for those languages.",
            "Move entry points carry an explicit ``entry_kind``: ``entry`` for a transaction entry function and ``public`` for a cross-module callable function. Neither kind proves runtime reachability.",
            "Call edges are source-level heuristics. Typed receivers, parameters, locals and inherited functions are resolved when the type is declared in the repository; dynamic dispatch, assembly, delegatecall and interface casts outside the parsed set remain unresolved.",
            "Vendor trees are included when the scan is run with --include-vendor. Duplicate vendor interface names are resolved to the shallowest matching path and marked with ambiguity.",
            "A resolved edge is not a proof that the runtime target is the same contract; proxies, clones and dependency injection are outside this static index.",
            "Path candidates are entry-point reachability summaries from the static call graph. They are hypotheses for the analyst, not recorded audit paths and not findings.",
        ],
    }
    body = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
    doc["sha256"] = hashlib.sha256(body).hexdigest()
    return doc


def render_markdown(doc: dict) -> str:
    totals = doc["totals"]
    coverage = doc["coverage"]
    protocol = coverage["protocol"]
    lines = [
        "# Repository call flow",
        "",
        f"- Files: **{totals['files']}** ({totals['vendor_files']} vendor, {totals['protocol_files']} non-vendor)",
        f"- Functions: **{totals['functions']}** ({totals['declarations']} declarations)",
        f"- Call edges: **{totals['call_edges']}** — resolved {totals['resolved_edges']}, unresolved {totals['unresolved_edges']}",
        f"- Entry points: **{totals['entry_points']}**; entry flows: **{totals['flows']}**",
        "",
        "## Protocol surface",
        "",
        f"- Files: **{protocol['files']}**; functions: **{protocol['functions']}**",
        f"- Edges: **{protocol['edges']}** — resolved {protocol['resolved_edges']}, unresolved {protocol['unresolved_edges']}, internal {protocol['internal_edges']}",
        "",
        "## Coverage",
        "",
        "| Language | Files |",
        "|---|---:|",
    ]
    for language, count in sorted(coverage["by_language"].items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"| {language} | {count} |")
    lines += ["", "| Layer | Files | Edges | Unresolved |", "|---|---:|---:|---:|"]
    for layer, count in sorted(coverage["by_layer"].items(), key=lambda item: (-item[1], item[0])):
        lines.append(
            f"| {layer} | {count} | {coverage['edges_by_layer'].get(layer, 0)} | "
            f"{coverage['unresolved_by_layer'].get(layer, 0)} |"
        )
    lines += ["", "## Unresolved call sites", ""]
    for reason, count in sorted(coverage["unresolved_reasons"].items(), key=lambda item: (-item[1], item[0])):
        lines.append(f"- `{reason}`: {count}")
    lines += ["", "Top unresolved receivers:", ""]
    for receiver, count in doc["unresolved_summary"]["top_receivers"][:20]:
        lines.append(f"- `{receiver}`: {count}")
    lines += ["", "## Path candidates", ""]
    summary = doc["path_candidate_summary"]
    lines.append(
        f"- {summary['count']} protocol entry candidates; "
        f"{summary['with_reachable_calls']} with reachable internal calls; "
        f"{summary['total_reachable_links']} total reachable links."
    )
    lines += ["", "## Limitations", ""]
    lines += [f"- {item}" for item in doc["limitations"]]
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build a repo-wide call-flow index")
    parser.add_argument("--source")
    parser.add_argument("--scan", help="reuse an existing repo_scan JSON")
    parser.add_argument("--out", required=True)
    parser.add_argument("--markdown")
    vendor = parser.add_mutually_exclusive_group()
    vendor.add_argument("--include-vendor", dest="include_vendor", action="store_true", default=True)
    vendor.add_argument("--exclude-vendor", dest="include_vendor", action="store_false")
    parser.add_argument("--max-flows", type=int, default=100000)
    args = parser.parse_args(argv)

    if args.scan:
        scan = json.loads(Path(args.scan).read_text(encoding="utf-8"))
        if not scan.get("source_root"):
            raise SystemExit("scan has no source_root")
        source = Path(scan["source_root"])
    else:
        if not args.source:
            raise SystemExit("--source or --scan is required")
        source = Path(args.source).resolve()
        if not source.is_dir():
            raise SystemExit(f"source is not a directory: {source}")
        scan = build_scan(source, args.include_vendor, args.max_flows)

    doc = build_index(scan)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    if args.markdown:
        md = Path(args.markdown)
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text(render_markdown(doc), encoding="utf-8")
    print(json.dumps({
        "out": str(out),
        "sha256": doc["sha256"],
        "totals": doc["totals"],
        "protocol": doc["coverage"]["protocol"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
