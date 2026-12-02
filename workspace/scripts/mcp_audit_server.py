#!/usr/bin/env python3
"""mcp_audit_server.py - the smart contract audit harness as an MCP server.

The DeepSeek Harness desktop app speaks MCP over stdio. This server exposes
the audit harness to it: the deep map of a target, the band decision for a
finding, the CodeGraphContext queries and the Whiteboard canvas.

It is deliberately dependency-free: the JSON-RPC framing of MCP is small, and
a server that needs nothing but the standard library cannot break because a
wheel did not install.

Every engine it drives runs in this WSL distro:

  /root/SMART_CONTRACT_AUDIT/scripts/deepmap.py        the machine map
  /root/SMART_CONTRACT_AUDIT/scripts/bounty_assess.py   the band decision
  /root/.venvs/cgc/bin/cgc                              CodeGraphContext
  /root/.local/bin/whiteboard                           the canvas

Usage:
  python3 scripts/mcp_audit_server.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "sca-audit"
SERVER_VERSION = "1.0.0"

AUDIT_HOME = Path(os.environ.get("DSH_AUDIT_HOME") or Path(__file__).resolve().parents[1])
DEEPMAP_SCRIPT = AUDIT_HOME / "scripts" / "deepmap.py"
REPO_FLOW_SCRIPT = AUDIT_HOME / "scripts" / "repo_flow.py"
ASSESS_SCRIPT = AUDIT_HOME / "scripts" / "bounty_assess.py"
CGC_BIN = Path(os.environ.get("CGC_BIN", "/root/.venvs/cgc/bin/cgc"))
WHITEBOARD_BIN = Path(os.environ.get("DSH_WHITEBOARD_BIN", "/root/.local/bin/whiteboard"))
WHITEBOARD_STATE = os.environ.get("DSH_WHITEBOARD_STATE", "/root/.local/share/whiteboard")
STATE_DIR = Path(os.environ.get("DSH_STATE_DIR", str(AUDIT_HOME / ".state" / "deepmap")))

SYSTEM_PROMPT = (
    "Audit targets are mapped before they are judged. deepmap_build describes every layer, contract, "
    "function, invariant, event, mechanism, trust boundary and access-control row of the target from its "
    "source. repo_flow indexes the call flow of every file and reports resolved and unresolved call sites. "
    "Every claim about the target cites a row of that map with its file and line. Judge a finding "
    "with bounty_assess: the engine caps the band at the lower of the discipline ceiling and the deep map "
    "ceiling, so a finding never outranks its evidence. A runtime-test finding also needs a poc_review: "
    "the execution risks, negative control, assertion behind each claim, original execution evidence and "
    "claim boundary; a passing test that was never reviewed is not evidence. A language the map could not "
    "parse is declared as a coverage gap, never papered over."
)

TOOLS = [
    {
        "name": "audit_deepmap_build",
        "description": (
            "Map a target repository completely: every layer, contract, function, invariant with the condition "
            "that enforces it, event with its lifecycle, business mechanism with its entry points, trust "
            "boundary, access-control row, oracle, token flow, upgrade marker and call-graph edge. Derived from "
            "source only; a language it cannot parse is reported as a coverage gap."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["source"],
            "properties": {
                "source": {"type": "string", "description": "Path to the target repository root."},
                "map_id": {"type": "string", "description": "Name of the map. Defaults to 'default'."},
                "use_cgc": {
                    "type": "boolean",
                    "description": "Also index with CodeGraphContext and cross-check the call edges.",
                },
                "workspace": {
                    "type": "string",
                    "description": "Workspace that receives a copy of the map, so the app's file panel shows it.",
                },
            },
        },
    },
    {
        "name": "audit_deepmap_query",
        "description": (
            "Read the deep map. Kinds: summary, layers, contracts, functions, invariants, events, mechanisms, "
            "trust, access, unguarded, oracles, tokens, upgrade, danger, callgraph, coverage, limitations."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["kind"],
            "properties": {
                "kind": {
                    "type": "string",
                    "enum": [
                        "summary", "layers", "contracts", "functions", "invariants", "events",
                        "mechanisms", "trust", "access", "unguarded", "oracles", "tokens",
                        "upgrade", "danger", "callgraph", "coverage", "limitations",
                    ],
                },
                "map_id": {"type": "string"},
                "text": {"type": "string", "description": "Case-insensitive substring filter."},
                "layer": {"type": "string"},
                "mechanism": {"type": "string"},
                "criticality": {"type": "string"},
                "offset": {"type": "number"},
                "limit": {"type": "number"},
            },
        },
    },
    {
        "name": "audit_repo_flow",
        "description": (
            "Index the call flow of every file in a repository: function nodes, resolved and unresolved call "
            "edges with reasons, per-file coverage, entry-point flows and machine path candidates. Includes "
            "vendor/test code by default. This is a static hypothesis index, not a recorded audit path."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["source"],
            "properties": {
                "source": {"type": "string", "description": "Path to the target repository root."},
                "map_id": {"type": "string", "description": "Name of the index. Defaults to 'default'."},
                "exclude_vendor": {
                    "type": "boolean",
                    "description": "Exclude lib/, vendor/ and node_modules/ from the parsed call graph.",
                },
                "max_flows": {"type": "number", "description": "Maximum entry-point flows. Defaults to 100000."},
            },
        },
    },
    {
        "name": "audit_bounty_assess",
        "description": (
            "Assess a finding for a bug bounty. The band is computed: the lower of the claimed band, the "
            "discipline ceiling and the deep map ceiling wins. The result lists the missing evidence, including "
            "a missing or unexecuted poc_review for a runtime-test finding, and rejects a probability claim "
            "without a declared basis."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["finding_json"],
            "properties": {
                "finding_json": {"type": "string", "description": "The finding record as JSON."},
                "assessment_json": {"type": "string", "description": "The discipline assessment as JSON."},
                "map_id": {"type": "string"},
            },
        },
    },
    {
        "name": "audit_cgc_query",
        "description": (
            "Query CodeGraphContext for an indexed repository: callers, callees, call chain, dead code, "
            "complexity or the graph statistics."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["command"],
            "properties": {
                "repo": {"type": "string", "description": "Path to the indexed repository."},
                "command": {"type": "string", "description": "cgc command, e.g. 'analyze callers withdraw'."},
            },
        },
    },
    {
        "name": "audit_whiteboard_publish",
        "description": (
            "Draw the deep map and the finding on the Whiteboard canvas: a section per mechanism and a flow "
            "diagram of the mechanism that carries the finding."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["title", "repository_path"],
            "properties": {
                "title": {"type": "string"},
                "repository_path": {"type": "string", "description": "The audited checkout, as a WSL path."},
                "map_id": {"type": "string"},
                "mechanism": {"type": "string"},
                "finding_json": {"type": "string"},
            },
        },
    },
    {
        "name": "audit_doctor",
        "description": (
            "Health check of the audit harness: the deep map engine, the assessment engine, CodeGraphContext, "
            "the Whiteboard server and the maps already built."
        ),
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def run(argv: list, *, cwd: str | None = None, timeout: int = 1800) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            argv, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"timeout after {timeout}s"
    except Exception as exc:  # noqa: BLE001
        return 1, "", str(exc)


def map_path(map_id: str) -> Path:
    return STATE_DIR / f"{map_id}.json"


def load_map(map_id: str) -> dict:
    path = map_path(map_id)
    if not path.exists():
        raise FileNotFoundError(
            f"no deep map named {map_id} at {path}. Build it with deepmap_build first."
        )
    return json.loads(path.read_text(encoding="utf-8"))


def filter_rows(rows: list, args: dict) -> list:
    text = str(args.get("text") or "").lower()
    kept = []
    for row in rows:
        if args.get("layer") and str(row.get("layer", "")) != args["layer"]:
            continue
        if args.get("mechanism") and args["mechanism"] not in str(row.get("mechanism", "")):
            continue
        if args.get("criticality") and str(row.get("criticality", "")) != args["criticality"]:
            continue
        if text and text not in json.dumps(row, default=str).lower():
            continue
        kept.append(row)
    return kept


def tool_deepmap_build(args: dict) -> str:
    map_id = args.get("map_id") or "default"
    source = args["source"]
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    out = map_path(map_id)
    argv = ["python3", str(DEEPMAP_SCRIPT), "--source", source, "--out", str(out)]
    if args.get("use_cgc"):
        argv.append("--cgc")
    code, stdout, stderr = run(argv, timeout=3600)
    if code != 0:
        return f"FAIL_CLOSED: deepmap_build failed ({code}).\n{stdout[-4000:]}\n{stderr[-4000:]}"
    try:
        summary = json.loads(stdout)
    except json.JSONDecodeError:
        return stdout
    summary["map_path"] = str(out)
    # The app's own file panel reads the workspace, so the map lands there too.
    # What lands there is the trimmed workbench document: the full map is tens
    # of megabytes and the workspace read has a size cap.
    workspace = args.get("workspace") or os.environ.get("DSH_WORKSPACE")
    if workspace:
        try:
            mirror = Path(workspace) / ".sca" / "deepmap"
            mirror.mkdir(parents=True, exist_ok=True)
            workbench_path = mirror / f"{map_id}.workbench.json"
            code, stdout, stderr = run([
                "python3", str(AUDIT_HOME / "scripts" / "deepmap_workbench.py"),
                "--map", str(out), "--out", str(workbench_path),
            ], timeout=300)
            if code != 0:
                raise RuntimeError(f"workbench extraction failed ({code}): {stderr[-400:]}")
            (mirror / "index.json").write_text(
                json.dumps({
                    "map_id": map_id,
                    "source_root": source,
                    "sha256": summary.get("sha256"),
                    "totals": summary.get("totals", {}),
                    "coverage_gaps": summary.get("coverage_gaps", []),
                    "path": f".sca/deepmap/{map_id}.workbench.json",
                }, indent=2),
                encoding="utf-8",
            )
            summary["workspace_copy"] = str(workbench_path)
        except Exception as exc:  # noqa: BLE001
            summary["workspace_copy_error"] = str(exc)[:200]

    return json.dumps(summary, indent=2)


def tool_repo_flow(args: dict) -> str:
    map_id = args.get("map_id") or "default"
    source = args["source"]
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    out = STATE_DIR / f"{map_id}.repo-flow.json"
    markdown = STATE_DIR / f"{map_id}.repo-flow.md"
    argv = [
        "python3", str(REPO_FLOW_SCRIPT),
        "--source", source, "--out", str(out), "--markdown", str(markdown),
        "--max-flows", str(int(args.get("max_flows") or 100000)),
    ]
    if args.get("exclude_vendor"):
        argv.append("--exclude-vendor")
    code, stdout, stderr = run(argv, timeout=3600)
    if code != 0:
        return f"FAIL_CLOSED: repo_flow failed ({code}).\n{stdout[-4000:]}\n{stderr[-4000:]}"
    try:
        summary = json.loads(stdout)
    except json.JSONDecodeError:
        return stdout
    summary["map_path"] = str(out)
    summary["markdown_path"] = str(markdown)
    return json.dumps(summary, indent=2)


def tool_deepmap_query(args: dict) -> str:
    doc = load_map(args.get("map_id") or "default")
    kind = args["kind"]
    access = doc.get("access_control") or {}
    if kind == "summary":
        return json.dumps({
            "schema": doc.get("schema"),
            "generated_at": doc.get("generated_at"),
            "source_root": doc.get("source_root"),
            "commit": doc.get("commit"),
            "sha256": doc.get("sha256"),
            "totals": doc.get("totals"),
            "layers": doc.get("layers"),
            "coverage": doc.get("coverage"),
            "limitations": doc.get("limitations"),
        }, indent=2)
    if kind == "layers":
        rows = [
            {
                "layer": name,
                "files": data.get("files"),
                "contracts": data.get("contracts"),
                "bytes": data.get("bytes"),
                "languages": ",".join((data.get("languages") or {}).keys()),
            }
            for name, data in (doc.get("layers") or {}).items()
        ]
    elif kind == "contracts":
        rows = [
            {
                "key": key,
                "name": rec.get("name"),
                "kind": rec.get("kind"),
                "language": rec.get("language"),
                "file": rec.get("file"),
                "line": rec.get("line"),
                "layer": rec.get("layer"),
                "functions": len(rec.get("functions") or []),
                "state_vars": len(rec.get("state_vars") or []),
                "events": len(rec.get("events") or []),
            }
            for key, rec in (doc.get("contracts") or {}).items()
        ]
    elif kind == "functions":
        rows = [
            {"qualified": qual, **row}
            for qual, rows_ in (doc.get("functions") or {}).items()
            for row in rows_
        ]
    elif kind == "invariants":
        rows = doc.get("invariants") or []
    elif kind == "events":
        rows = [
            {
                "name": name,
                "lifecycle": ev.get("lifecycle"),
                "emits": ev.get("emit_count"),
                "declared": len(ev.get("declared") or []),
                "listeners": len(ev.get("listeners") or []),
                "file": (ev.get("declared") or [{}])[0].get("file"),
                "line": (ev.get("declared") or [{}])[0].get("line"),
            }
            for name, ev in (doc.get("events") or {}).items()
        ]
    elif kind == "mechanisms":
        rows = [
            {
                "mechanism": m.get("name"),
                "entry_points": m.get("entry_point_count"),
                "test_entry_points": m.get("test_entry_point_count"),
                "contracts": len(m.get("contracts") or []),
                "state": len(m.get("state_touched") or []),
                "invariants": len(m.get("invariants") or []),
                "events": len(m.get("events") or []),
                "files": len(m.get("files") or []),
            }
            for m in (doc.get("mechanisms") or [])
        ]
    elif kind == "trust":
        rows = doc.get("trust_boundaries") or []
    elif kind == "access":
        rows = access.get("matrix") or []
    elif kind == "unguarded":
        rows = access.get("unguarded") or []
    elif kind == "oracles":
        rows = doc.get("oracles") or []
    elif kind == "tokens":
        rows = doc.get("token_flows") or []
    elif kind == "upgrade":
        rows = (doc.get("upgradeability") or {}).get("markers") or []
    elif kind == "danger":
        rows = doc.get("danger_patterns") or []
    elif kind == "callgraph":
        graph = doc.get("call_graph") or {}
        return json.dumps({
            "edges": filter_rows(graph.get("edges") or [], args)[: (args.get("limit") or 100)],
            "roots": graph.get("roots") or [],
            "leaves": graph.get("leaves") or [],
            "cycles": graph.get("cycles") or [],
        }, indent=2)
    elif kind == "coverage":
        return json.dumps(doc.get("coverage"), indent=2)
    elif kind == "limitations":
        rows = [{"limitation": text} for text in (doc.get("limitations") or [])]
    else:
        return f"unknown kind {kind}"

    kept = filter_rows(rows, args)
    offset = int(args.get("offset") or 0)
    limit = int(args.get("limit") or 100)
    return json.dumps({"total": len(kept), "offset": offset, "rows": kept[offset:offset + limit]}, indent=2)


def tool_bounty_assess(args: dict) -> str:
    map_id = args.get("map_id") or "default"
    work = STATE_DIR / ".assess"
    work.mkdir(parents=True, exist_ok=True)
    finding_file = work / "finding.json"
    assessment_file = work / "assessment.json"
    finding_file.write_text(args["finding_json"], encoding="utf-8")
    assessment_file.write_text(args.get("assessment_json") or "{}", encoding="utf-8")
    code, stdout, stderr = run([
        "python3", str(ASSESS_SCRIPT),
        "--finding", str(finding_file),
        "--assessment", str(assessment_file),
        "--deepmap", str(map_path(map_id)),
    ], timeout=300)
    if code not in (0, 2):
        return f"FAIL_CLOSED: bounty_assess failed ({code}).\n{stdout[-3000:]}\n{stderr[-3000:]}"
    return stdout.strip() or stderr.strip()


def tool_cgc_query(args: dict) -> str:
    command = args["command"]
    argv = [str(CGC_BIN), *command.split()]
    cwd = args.get("repo")
    code, stdout, stderr = run(argv, cwd=cwd, timeout=600)
    return json.dumps({"command": command, "returncode": code, "stdout": stdout[-20000:], "stderr": stderr[-4000:]}, indent=2)


def tool_whiteboard_publish(args: dict) -> str:
    doc = load_map(args.get("map_id") or "default")

    def api(tool: str, payload: dict) -> dict:
        code, stdout, stderr = run([
            str(WHITEBOARD_BIN), "--state-dir", WHITEBOARD_STATE, "api", tool, json.dumps(payload)
        ], timeout=180)
        if code != 0:
            raise RuntimeError(f"whiteboard {tool} failed ({code}): {stderr[-800:]}")
        try:
            return json.loads(stdout)
        except json.JSONDecodeError:
            return {"raw": stdout}

    created = api("session_create", {
        "title": args["title"],
        "target": {"kind": "worktree", "repositoryPath": args["repository_path"]},
        "open": False,
    })
    session_id = created.get("session", {}).get("id") or created.get("sessionId") or created.get("id")
    if not session_id:
        return json.dumps({"error": "session_create returned no session", "raw": created}, indent=2)
    activity = api("session_activity_begin", {"sessionId": session_id})
    activity_id = activity.get("activityId") or activity.get("activity", {}).get("id")

    mechanisms = doc.get("mechanisms") or []
    chosen = (
        [m for m in mechanisms if m.get("name") == args["mechanism"]]
        if args.get("mechanism")
        else mechanisms[:3]
    )
    sections = []
    for m in chosen:
        entry_points = m.get("entry_points") or []
        sections.append({
            "type": "section",
            "title": f"Mechanism: {m.get('name')}",
            "children": [
                {
                    "type": "markdown",
                    "markdown": (
                        f"{m.get('entry_point_count')} entry points across {len(m.get('contracts') or [])} contracts, "
                        f"{len(m.get('invariants') or [])} invariants and {len(m.get('events') or [])} events. "
                        f"State touched: {', '.join((m.get('state_touched') or [])[:8]) or 'none recorded'}."
                    ),
                },
                {
                    "type": "flow_diagram",
                    "title": f"{m.get('name')} flow",
                    "nodes": [
                        {
                            "key": f"ep{i}",
                            "label": str(ep.get("function")),
                            "description": f"{ep.get('file')}:{ep.get('line')}",
                            "kind": "process",
                        }
                        for i, ep in enumerate(entry_points[:20])
                    ],
                    "edges": [
                        {"from": f"ep{i}", "to": f"ep{i + 1}", "style": "dashed"}
                        for i in range(min(len(entry_points), 20) - 1)
                    ],
                },
            ],
        })
    if args.get("finding_json"):
        try:
            finding = json.loads(args["finding_json"])
        except json.JSONDecodeError:
            finding = {}
        sections.append({
            "type": "section",
            "title": "Finding",
            "children": [{
                "type": "markdown",
                "markdown": f"**{finding.get('title') or finding.get('id') or 'finding'}** - claimed {finding.get('impact', '?')}.",
            }],
        })

    edits = []
    for section in sections:
        payload = {"sessionId": session_id, "edit": {"type": "insert", "content": section}}
        if activity_id:
            payload["activityId"] = activity_id
        edits.append(api("session_edit", payload))
    if activity_id:
        api("session_activity_end", {"sessionId": session_id, "activityId": activity_id})
    return json.dumps({"sessionId": session_id, "sections": len(sections), "edits": len(edits)}, indent=2)


def tool_doctor(_args: dict) -> str:
    checks = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": ok, "detail": detail[:400]})

    for name, path in (("deepmap engine", DEEPMAP_SCRIPT), ("assessment engine", ASSESS_SCRIPT)):
        check(name, path.exists(), str(path))
    check("codegraphcontext", CGC_BIN.exists(), str(CGC_BIN))
    check("whiteboard binary", WHITEBOARD_BIN.exists(), str(WHITEBOARD_BIN))
    code, stdout, stderr = run([
        str(WHITEBOARD_BIN), "--state-dir", WHITEBOARD_STATE, "server", "status", "--json"
    ], timeout=60)
    check("whiteboard server", '"ready":true' in stdout, (stdout or stderr).strip())
    maps = sorted(p.stem for p in STATE_DIR.glob("*.json")) if STATE_DIR.exists() else []
    check("maps on disk", bool(maps), ", ".join(maps) or "none")
    return json.dumps({
        "status": "ok" if all(c["ok"] for c in checks) else "degraded",
        "state_dir": str(STATE_DIR),
        "checks": checks,
    }, indent=2)


# Canonical tool names carry the audit_ prefix used by the prompts and the
# workflow. The unprefixed names stay as aliases so an older client does not
# break, but tools/list exposes only the canonical set.
HANDLERS = {
    "audit_deepmap_build": tool_deepmap_build,
    "audit_deepmap_query": tool_deepmap_query,
    "audit_repo_flow": tool_repo_flow,
    "audit_bounty_assess": tool_bounty_assess,
    "audit_cgc_query": tool_cgc_query,
    "audit_whiteboard_publish": tool_whiteboard_publish,
    "audit_doctor": tool_doctor,
    "deepmap_build": tool_deepmap_build,
    "deepmap_query": tool_deepmap_query,
    "repo_flow": tool_repo_flow,
    "bounty_assess": tool_bounty_assess,
    "cgc_query": tool_cgc_query,
    "whiteboard_publish": tool_whiteboard_publish,
}


def handle(message: dict) -> dict | None:
    method = message.get("method")
    params = message.get("params") or {}
    mid = message.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": mid,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "instructions": SYSTEM_PROMPT,
            },
        }
    if method == "notifications/initialized" or method.startswith("notifications/"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        handler = HANDLERS.get(name)
        if handler is None:
            return {
                "jsonrpc": "2.0", "id": mid,
                "result": {"content": [{"type": "text", "text": f"unknown tool {name}"}], "isError": True},
            }
        try:
            text = handler(args)
            is_error = False
        except Exception as exc:  # noqa: BLE001
            text = f"FAIL_CLOSED: {name} failed: {exc}"
            is_error = True
        return {
            "jsonrpc": "2.0", "id": mid,
            "result": {"content": [{"type": "text", "text": text}], "isError": is_error},
        }
    if mid is not None:
        return {
            "jsonrpc": "2.0", "id": mid,
            "error": {"code": -32601, "message": f"method not found: {method}"},
        }
    return None


def main() -> int:
    log(f"[sca-audit] MCP server {SERVER_NAME} {SERVER_VERSION} on stdio")
    log(f"[sca-audit] state dir {STATE_DIR}")
    stdin = sys.stdin
    while True:
        line = stdin.readline()
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(message, list):
            for item in message:
                response = handle(item)
                if response is not None:
                    sys.stdout.write(json.dumps(response) + "\n")
                    sys.stdout.flush()
            continue
        response = handle(message)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
