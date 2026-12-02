#!/usr/bin/env python3
"""targets_mcp — read-only MCP server over the local workspace.

Exposes three tools an agent can call without shelling out:

  target_list   targets/<name> and file counts
  audit_runs    audits/<run> with converted/refuted row counts
  map_status    maps/<name> file/function/view counts from LANGUAGES.tsv

Transport: newline-delimited JSON-RPC 2.0 on stdin/stdout. Nothing is written.
Exit 0 on EOF; a bad request is answered with an error object, not a traceback.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_SUFFIX = {".sol", ".vy", ".rs", ".go", ".move", ".cairo", ".ts", ".js", ".py"}


def _targets() -> list[dict]:
    out = []
    base = ROOT / "targets"
    if base.is_dir():
        for d in sorted(p for p in base.iterdir() if p.is_dir()):
            files = [f for f in d.rglob("*") if f.suffix in SRC_SUFFIX]
            out.append({"target": d.name, "files": len(files)})
    return out


def _audits() -> list[dict]:
    out = []
    base = ROOT / "audits"
    if base.is_dir():
        for d in sorted(p for p in base.iterdir() if p.is_dir()):
            cov = d / "coverage.tsv"
            conv = ref = 0
            if cov.exists():
                with cov.open(newline="") as fh:
                    for row in csv.DictReader(fh, delimiter="\t"):
                        v = (row.get("verdict") or "").strip()
                        conv += v == "converted"
                        ref += v == "refuted"
            out.append({"run": d.name, "converted": conv, "refuted": ref,
                        "coverage": cov.exists()})
    return out


def _maps() -> list[dict]:
    out = []
    base = ROOT / "maps"
    if base.is_dir():
        for d in sorted(p for p in base.iterdir() if p.is_dir()):
            lang = d / "LANGUAGES.tsv"
            paths = d / "PATHS.tsv"
            views = d / "VIEWS.tsv"
            rows = lambda p: max(0, len(p.read_text().splitlines()) - 1) if p.exists() else 0
            out.append({"map": d.name, "functions": rows(paths), "views": rows(views),
                        "languages": lang.read_text().strip().replace("\n", " ") if lang.exists() else ""})
    return out


TOOLS = [
    {"name": "target_list", "description": "List local target checkouts and source file counts.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "audit_runs", "description": "List audit runs with converted and refuted row counts.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "map_status", "description": "List generated code maps with function and view counts.",
     "inputSchema": {"type": "object", "properties": {}}},
]


def call(name: str, _args: dict) -> tuple[str, bool]:
    if name == "target_list":
        rows = _targets()
        return "\n".join(f"{r['target']}\t{r['files']}" for r in rows) or "no targets", False
    if name == "audit_runs":
        rows = _audits()
        return "\n".join(f"{r['run']}\tconverted={r['converted']}\trefuted={r['refuted']}" for r in rows) or "no audits", False
    if name == "map_status":
        rows = _maps()
        return "\n".join(f"{r['map']}\tfunctions={r['functions']}\tviews={r['views']}\t{r['languages']}" for r in rows) or "no maps", False
    return f"unknown tool: {name}", True


def reply(msg_id, result=None, error=None) -> None:
    body = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        body["error"] = {"code": -32601, "message": error}
    else:
        body["result"] = result
    sys.stdout.write(json.dumps(body) + "\n")
    sys.stdout.flush()


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            reply(None, error="parse error")
            continue
        method = req.get("method")
        mid = req.get("id")
        if method == "initialize":
            reply(mid, {"protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "targets", "version": "1"}})
        elif method == "tools/list":
            reply(mid, {"tools": TOOLS})
        elif method == "tools/call":
            params = req.get("params") or {}
            text, bad = call(params.get("name", ""), params.get("arguments") or {})
            reply(mid, {"content": [{"type": "text", "text": text}], "isError": bad})
        elif method == "ping":
            reply(mid, {})
        elif mid is not None:
            reply(mid, error=f"unknown method: {method}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
