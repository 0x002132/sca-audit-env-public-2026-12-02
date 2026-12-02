#!/usr/bin/env python3
"""
bridge_a.py — Python → Node.js subprocess bridge.
Calls System A (dist/smartcontract-audit/) tools via subprocess.
No plugin, no MCP. One-shot JSON I/O.

Usage:
  python3 bridge_a.py --tool logic_analyze --input '{"source":"...","contracts":[...]}'
  python3 bridge_a.py --tool severity_assess --input '{"finding_id":1,...}'
  python3 bridge_a.py --list-tools
"""
import os, sys, json, subprocess, tempfile, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
SYSTEM_A = os.path.join(PROJECT, "dist", "smartcontract-audit")

# Tool registry: python_name → {node_module, node_function, input_schema}
TOOLS = {
    # ── 21 Analyzers (via tools/logic.js) ──
    "logic_analyze": {
        "module": "dist/smartcontract-audit/tools/logic.js",
        "function": "logicAnalyzeTool",
        "description": "Run 21 vulnerability analyzers on source code"
    },
    # ── Severity classification (via audit/severity.js) ──
    "severity_assess": {
        "module": "dist/smartcontract-audit/audit/severity.js",
        "function": "assessSeverity",
        "description": "Assess finding severity (Critical/High/Medium/Low)"
    },
    "severity_for_impact": {
        "module": "dist/smartcontract-audit/audit/severity.js",
        "function": "severityForImpact",
        "description": "Map impact to severity level"
    },
    # ── PoC Gate (via core/pocgate.js) ──
    "poc_style": {
        "module": "dist/smartcontract-audit/core/pocgate.js",
        "function": "assertPocStyle",
        "description": "Validate PoC code style"
    },
    "poc_wiring": {
        "module": "dist/smartcontract-audit/core/pocgate.js",
        "function": "assertSolidityWiring",
        "description": "Validate Solidity import graph reaches audited source"
    },
    "poc_content": {
        "module": "dist/smartcontract-audit/core/pocgate.js",
        "function": "assertPocContent",
        "description": "Validate PoC content requirements"
    },
    # ── Graph Analysis ──
    "call_graph": {
        "module": "dist/smartcontract-audit/graph/call-graph.js",
        "function": "analyzeCalls",
        "description": "Build interprocedural call graph"
    },
    "cfg": {
        "module": "dist/smartcontract-audit/graph/cfg.js",
        "function": "buildCfg",
        "description": "Build control flow graph"
    },
    "data_flow": {
        "module": "dist/smartcontract-audit/graph/data-flow.js",
        "function": "analyzeDataFlow",
        "description": "Analyze data flow between functions"
    },
    "value_flow": {
        "module": "dist/smartcontract-audit/graph/value-flow.js",
        "function": "analyzeValueFlow",
        "description": "Analyze value/asset flow"
    },
    "storage_graph": {
        "module": "dist/smartcontract-audit/graph/storage-graph.js",
        "function": "analyzeStorage",
        "description": "Analyze storage layout and access patterns"
    },
    "contradiction_graph": {
        "module": "dist/smartcontract-audit/graph/contradiction-graph.js",
        "function": "buildContradictionGraph",
        "description": "Build contradiction graph for findings"
    },
    "provenance_graph": {
        "module": "dist/smartcontract-audit/graph/provenance-graph.js",
        "function": "buildProvenanceGraph",
        "description": "Build provenance graph for evidence"
    },
    "deployment_graph": {
        "module": "dist/smartcontract-audit/graph/deployment-graph.js",
        "function": "buildDeploymentGraph",
        "description": "Build deployment graph"
    },
    "completeness": {
        "module": "dist/smartcontract-audit/graph/completeness.js",
        "function": "computeCoverage",
        "description": "Compute graph coverage"
    },
    # ── State Machine ──
    "state_machine": {
        "module": "dist/smartcontract-audit/core/state-machine.js",
        "function": "assertState",
        "description": "Validate state transitions"
    },
    "policy_phases": {
        "module": "dist/smartcontract-audit/core/state-machine.js",
        "function": "isPhase",
        "description": "Check if phase is valid"
    },
    # ── Evidence ──
    "evidence_import": {
        "module": "dist/smartcontract-audit/tools/evidence.js",
        "function": "evidenceImportTool",
        "description": "Import evidence artifact"
    },
    # ── Reachability ──
    "reachability": {
        "module": "dist/smartcontract-audit/audit/reachability.js",
        "function": "validateReachability",
        "description": "Validate reachability of vulnerability"
    },
    # ── Prior Art ──
    "prior_art": {
        "module": "dist/smartcontract-audit/audit/prior.js",
        "function": "matchFamilies",
        "description": "Match against known bug families"
    },
    # ── Hashing ──
    "sha256": {
        "module": "dist/smartcontract-audit/core/hashing.js",
        "function": "sha256Hex",
        "description": "Compute SHA-256 hash"
    },
    # ── Actors ──
    "derive_actor": {
        "module": "dist/smartcontract-audit/audit/actors.js",
        "function": "deriveActorClass",
        "description": "Derive actor class (trigger/path/role)"
    },
}

def list_tools():
    for name, info in sorted(TOOLS.items()):
        print(f"  {name}: {info['description']}")

def call_tool(tool_name, input_json):
    """Call a System A tool via Node.js subprocess."""
    if tool_name not in TOOLS:
        return {"error": f"Unknown tool: {tool_name}", "available": list(TOOLS.keys())}

    info = TOOLS[tool_name]
    module_path = os.path.join(PROJECT, info["module"])

    if not os.path.exists(module_path):
        return {"error": f"Module not found: {module_path}"}

    # Create a temporary JS wrapper that calls the function
    module_rel = info["module"].replace(os.sep, '/')
    func_name = info['function']
    wrapper = (
        f"import {{ {func_name} }} from './{module_rel}';\n"
        "const raw = JSON.parse(process.argv[2] || '{}');\n"
        "const input = (typeof raw === 'object' && raw !== null && 'data' in raw) ? raw.data : raw;\n"
        "try {\n"
        f"    const result = await {func_name}(input);\n"
        "    process.stdout.write(JSON.stringify({ok:true, result}));\n"
        "} catch(e) {\n"
        "    process.stdout.write(JSON.stringify({ok:false, error: e.message, code: e.code}));\n"
        "    process.exit(1);\n"
        "}\n"
    )
    with tempfile.NamedTemporaryFile(mode='w', suffix='.mjs', dir=PROJECT, delete=False) as f:
        f.write(wrapper)
        wrapper_path = f.name

    try:
        # Pass input as single arg - functions that take strings get input["data"] or input["value"]
        input_str = json.dumps(input_json)
        proc = subprocess.run(
            ['node', wrapper_path, input_str],
            capture_output=True, text=True, timeout=30,
            cwd=PROJECT
        )
        try:
            return json.loads(proc.stdout)
        except json.JSONDecodeError:
            return {"ok": False, "error": f"Invalid JSON from Node: {proc.stdout[:500]}", "stderr": proc.stderr[:500]}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Timeout (30s)"}
    except FileNotFoundError:
        return {"ok": False, "error": "Node.js not found"}
    finally:
        os.unlink(wrapper_path)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", help="Tool name to call")
    parser.add_argument("--input", default="{}", help="JSON input")
    parser.add_argument("--list-tools", action="store_true", help="List available tools")
    args = parser.parse_args()

    if args.list_tools:
        print(f"Available tools ({len(TOOLS)}):")
        list_tools()
        return

    if not args.tool:
        parser.print_help()
        return

    input_json = json.loads(args.input)
    result = call_tool(args.tool, input_json)
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
