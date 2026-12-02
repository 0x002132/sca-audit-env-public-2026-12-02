#!/usr/bin/env python3
"""
flow_analyze.py — cross-contract temporal analyzer.
Detects: external call before state update, callback patterns, shared state access.
Input: Solidity source directory
Output: audit/flow.json + audit/flow.cards.md

Reads .sol files, extracts functions + external calls + storage access,
builds call graph, detects temporal attack patterns.
No plugin, no daemon. One-shot script.
"""
import os, re, json, glob, hashlib, argparse
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
AUDIT = os.path.join(DSH_ROOT, "audit")

# ── Solidity parsing (regex-based, not full AST) ──
CONTRACT_RE = re.compile(r'contract\s+(\w+)', re.M)
FUNCTION_RE = re.compile(
    r'function\s+(\w+)\s*\(([^)]*)\)\s*([^{}]*)\{', re.M)
EXT_CALL_RE = re.compile(
    r'(\w+)\.(\w+)\s*\(')  # target.function(args)
STORAGE_WRITE_RE = re.compile(
    r'(\w+)\s*(?:\[[^\]]*\])?\s*=[^=]',  # x = ... or x[i] = ...
    re.M)
STORAGE_WRITE_MAP_RE = re.compile(
    r'(\w+)\[(?:[^\]]+)\]\s*=[^=]')
MAPPING_READ_RE = re.compile(r'(\w+)\[(?:[^\]]+)\]')

# ── Move parsing ──
MOVE_MODULE_RE = re.compile(r'module\s+(\w+)::(\w+)', re.M)
MOVE_FUN_RE = re.compile(
    r'(?:public\s+|entry\s+|public\s+entry\s+|fun\s+)(\w+)\s*\(([^)]*)\)\s*([^{]*)\{', re.M)
MOVE_CROSS_MODULE_RE = re.compile(r'(\w+)::(\w+)\s*\(')
MOVE_RESOURCE_WRITE_RE = re.compile(r'(?:move_to|borrow_global_mut|let\s+mut\s+(\w+))')
MOVE_RESOURCE_READ_RE = re.compile(r'(?:borrow_global|exists|move_from)')

# ── Rust parsing ──
RUST_STRUCT_RE = re.compile(r'(?:pub\s+)?struct\s+(\w+)', re.M)
RUST_FN_RE = re.compile(
    r'(?:pub\s+)?(?:async\s+)?fn\s+(\w+)\s*\(([^)]*)\)\s*([^{]*)\{', re.M)
RUST_CPI_RE = re.compile(r'(?:invoke|invoke_signed)\s*\(')
RUST_ACCOUNT_RE = re.compile(r'(?:AccountInfo|Signer|TokenAccount)')
RUST_PDA_RE = re.compile(r'(?:find_program_address|create_program_address)')
RUST_TOKEN_RE = re.compile(r'(?:transfer|burn|mint|approve)\s*\(')

KNOWN_CONTRACTS = set()
EXTERNAL_TARGETS = set()

def parse_solidity(path):
    """Extract functions, external calls, storage access from a .sol file."""
    text = open(path, encoding='utf-8', errors='replace').read()
    contracts = CONTRACT_RE.findall(text)
    KNOWN_CONTRACTS.update(contracts)

    functions = []
    for m in FUNCTION_RE.finditer(text):
        fname = m.group(1)
        params = m.group(2).strip()
        modifiers = m.group(3).strip()
        # Find function body (balanced braces)
        start = m.end() - 1
        depth = 0
        end = start
        for i, ch in enumerate(text[start:], start):
            if ch == '{': depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    end = i
                    break
        body = text[start:end+1]

        # Extract external calls in body
        ext_calls = []
        for em in EXT_CALL_RE.finditer(body):
            target = em.group(1)
            method = em.group(2)
            if target not in ('require', 'revert', 'assert', 'emit',
                              'keccak256', 'abi', 'type', 'block',
                              'msg', 'tx', 'now', 'this'):
                ext_calls.append({'target': target, 'method': method})
                EXTERNAL_TARGETS.add(target)

        # Detect storage writes
        writes = STORAGE_WRITE_RE.findall(body) + STORAGE_WRITE_MAP_RE.findall(body)
        # Detect storage reads (mapping accesses)
        reads = MAPPING_READ_RE.findall(body)

        # Check if function is external/public
        is_external = ('external' in modifiers or 'public' in modifiers)
        # Check if function modifies state
        modifies_state = len(set(writes)) > 0
        # Check for external calls
        has_ext_calls = len(ext_calls) > 0

        functions.append({
            'name': fname,
            'contract': contracts[0] if contracts else 'Unknown',
            'params': params,
            'modifiers': modifiers,
            'is_external': is_external,
            'modifies_state': modifies_state,
            'has_ext_calls': has_ext_calls,
            'ext_calls': ext_calls,
            'state_writes': list(set(writes)),
            'state_reads': list(set(reads)),
            'line': text[:m.start()].count('\n') + 1,
        })

    return {'contracts': contracts, 'functions': functions}

def parse_move(path):
    """Extract functions, cross-module calls, resource access from a .move file."""
    text = open(path, encoding='utf-8', errors='replace').read()
    modules = MOVE_MODULE_RE.findall(text)
    contract_names = [f"{addr}::{mod}" for addr, mod in modules]
    KNOWN_CONTRACTS.update(contract_names)

    functions = []
    for m in MOVE_FUN_RE.finditer(text):
        fname = m.group(1)
        params = m.group(2).strip()
        modifiers = m.group(3).strip()
        start = m.end() - 1
        depth = 0
        end = start
        for i, ch in enumerate(text[start:], start):
            if ch == '{': depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    end = i
                    break
        body = text[start:end+1]

        # Cross-module calls
        ext_calls = []
        for em in MOVE_CROSS_MODULE_RE.finditer(body):
            mod = em.group(1)
            func = em.group(2)
            if mod not in ('std', 'vector', 'option', 'signer', 'bcs'):
                ext_calls.append({'target': mod, 'method': func})
                EXTERNAL_TARGETS.add(mod)

        # Resource writes
        writes = MOVE_RESOURCE_WRITE_RE.findall(body)
        # Resource reads
        reads = MOVE_RESOURCE_READ_RE.findall(body)

        is_external = 'public' in modifiers or 'entry' in modifiers
        modifies_state = len(writes) > 0
        has_ext_calls = len(ext_calls) > 0

        functions.append({
            'name': fname,
            'contract': contract_names[0] if contract_names else 'Unknown',
            'params': params,
            'modifiers': modifiers,
            'is_external': is_external,
            'modifies_state': modifies_state,
            'has_ext_calls': has_ext_calls,
            'ext_calls': ext_calls,
            'state_writes': list(set(writes)) if writes else [],
            'state_reads': list(set(reads)) if reads else [],
            'line': text[:m.start()].count('\n') + 1,
        })

    return {'contracts': contract_names, 'functions': functions}

def parse_rust(path):
    """Extract functions, CPI calls, account access from a .rs file (Solana)."""
    text = open(path, encoding='utf-8', errors='replace').read()
    structs = RUST_STRUCT_RE.findall(text)
    KNOWN_CONTRACTS.update(structs)

    functions = []
    for m in RUST_FN_RE.finditer(text):
        fname = m.group(1)
        params = m.group(2).strip()
        modifiers = m.group(3).strip()
        start = m.end() - 1
        depth = 0
        end = start
        for i, ch in enumerate(text[start:], start):
            if ch == '{': depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    end = i
                    break
        body = text[start:end+1]

        ext_calls = []
        if RUST_CPI_RE.search(body):
            ext_calls.append({'target': 'CPI', 'method': 'invoke'})
            EXTERNAL_TARGETS.add('CPI')
        if RUST_TOKEN_RE.search(body):
            ext_calls.append({'target': 'TokenProgram', 'method': 'transfer/burn/mint'})
            EXTERNAL_TARGETS.add('TokenProgram')

        writes = []
        if 'mut' in params or 'mut' in body[:200]:
            writes.append('state')
        reads = []
        if RUST_ACCOUNT_RE.search(body):
            reads.append('accounts')
        if RUST_PDA_RE.search(body):
            reads.append('pda')

        functions.append({
            'name': fname,
            'contract': structs[0] if structs else 'Unknown',
            'params': params[:100],
            'modifiers': modifiers[:50],
            'is_external': 'pub' in modifiers,
            'modifies_state': len(writes) > 0,
            'has_ext_calls': len(ext_calls) > 0,
            'ext_calls': ext_calls,
            'state_writes': writes,
            'state_reads': reads,
            'line': text[:m.start()].count('\n') + 1,
        })

    return {'contracts': structs, 'functions': functions}

def detect_temporal_patterns(functions):
    """Detect cross-contract temporal attack patterns."""
    patterns = []

    # Pattern 1: External call BEFORE state update (CEI violation)
    for f in functions:
        if f['has_ext_calls'] and f['modifies_state']:
            # Check if ext_call comes before state_write in the function
            # (simplified: if both exist, flag for review)
            patterns.append({
                'pattern': 'CEI_VIOLATION',
                'severity_hint': 'HIGH',
                'function': f['name'],
                'contract': f['contract'],
                'line': f['line'],
                'detail': f"External call to {f['ext_calls'][0]['target']}.{f['ext_calls'][0]['method']}() with state writes to {', '.join(f['state_writes'][:3])}",
                'check_ids': ['4'],  # ReentrancyAttack
                'description': 'External call before state update — potential reentrancy. Verify CEI pattern.',
            })

    # Pattern 2: Function reads shared state AND makes external call (read-only reentrancy)
    for f in functions:
        if f['has_ext_calls'] and f['state_reads'] and not f['modifies_state']:
            patterns.append({
                'pattern': 'READ_ONLY_REENTRANCY',
                'severity_hint': 'MEDIUM',
                'function': f['name'],
                'contract': f['contract'],
                'line': f['line'],
                'detail': f"View/pure function reads {', '.join(f['state_reads'][:3])} and calls {f['ext_calls'][0]['target']}.{f['ext_calls'][0]['method']}()",
                'check_ids': ['4'],
                'description': 'Read-only function with external call — stale data risk during reentrancy.',
            })

    # Pattern 3: Cross-contract shared state (two contracts access same variable name)
    var_to_contracts = defaultdict(set)
    for f in functions:
        for var in f['state_writes'] + f['state_reads']:
            var_to_contracts[var].add(f['contract'])
    for var, contracts in var_to_contracts.items():
        if len(contracts) > 1:
            patterns.append({
                'pattern': 'CROSS_CONTRACT_SHARED_STATE',
                'severity_hint': 'HIGH',
                'function': '(multiple)',
                'contract': ', '.join(contracts),
                'line': 0,
                'detail': f"Variable '{var}' accessed by contracts: {', '.join(contracts)}",
                'check_ids': [],
                'description': 'Multiple contracts access same state — verify consistency across transactions.',
            })

    # Pattern 4: External call to unknown target (dynamic dispatch)
    for f in functions:
        for ec in f['ext_calls']:
            if ec['target'] not in KNOWN_CONTRACTS and ec['target'] not in ('IERC20', 'IERC721'):
                patterns.append({
                    'pattern': 'UNRESOLVED_EXTERNAL_CALL',
                    'severity_hint': 'INFO',
                    'function': f['name'],
                    'contract': f['contract'],
                    'line': f['line'],
                    'detail': f"External call to unresolved target: {ec['target']}.{ec['method']}()",
                    'check_ids': ['434'],  # EC msg.sender
                    'description': 'Call to unresolved external target — verify target behavior.',
                })

    return patterns

def build_call_graph(functions):
    """Build simple call graph from function-level data."""
    graph = defaultdict(list)
    for f in functions:
        key = f"{f['contract']}.{f['name']}"
        for ec in f['ext_calls']:
            # Try to resolve target to known contract
            target_contract = ec['target']
            if target_contract in KNOWN_CONTRACTS:
                graph[key].append(f"{target_contract}.{ec['method']}")
            else:
                graph[key].append(f"EXTERNAL.{ec['target']}.{ec['method']}")
    return dict(graph)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True, help='Path to Solidity source directory')
    parser.add_argument('--out', default=None, help='Output directory (default: audit/)')
    args = parser.parse_args()

    out_dir = args.out or AUDIT
    os.makedirs(out_dir, exist_ok=True)

    # Parse all source files (Solidity + Move + Rust)
    print(f"=== Parsing {args.source} ===")
    all_functions = []
    all_contracts = []

    parsers = {
        '.sol': ('Solidity', parse_solidity),
        '.move': ('Move', parse_move),
        '.rs': ('Rust', parse_rust),
    }

    for path in sorted(glob.glob(os.path.join(args.source, '**', '*'), recursive=True)):
        if os.path.isdir(path):
            continue
        ext = os.path.splitext(path)[1]
        if ext in parsers:
            lang_name, parser = parsers[ext]
            try:
                result = parser(path)
                all_functions.extend(result['functions'])
                all_contracts.extend(result['contracts'])
                print(f"  [{lang_name}] {os.path.basename(path)}: {len(result['functions'])} functions, {len(result['contracts'])} contracts")
            except Exception as e:
                print(f"  [{lang_name}] {os.path.basename(path)}: ERROR {e}")

    print(f"\nTotal: {len(all_contracts)} contracts, {len(all_functions)} functions")

    # Detect patterns
    print("\n=== Detecting temporal patterns ===")
    patterns = detect_temporal_patterns(all_functions)
    by_pattern = defaultdict(int)
    for p in patterns:
        by_pattern[p['pattern']] += 1
    for pat, count in sorted(by_pattern.items(), key=lambda x: -x[1]):
        print(f"  {pat}: {count}")

    # Build call graph
    call_graph = build_call_graph(all_functions)

    # Output flow.json
    flow = {
        'source': os.path.relpath(args.source, DSH_ROOT),
        'contracts': all_contracts,
        'n_functions': len(all_functions),
        'functions': all_functions,
        'patterns': patterns,
        'call_graph': call_graph,
        'unresolved_targets': list(EXTERNAL_TARGETS - KNOWN_CONTRACTS),
    }
    flow_path = os.path.join(out_dir, 'flow.json')
    with open(flow_path, 'w') as f:
        json.dump(flow, f, indent=2, ensure_ascii=False)
    print(f"\n=== Output: {flow_path} ===")

    # Output flow.cards.md
    cards_path = os.path.join(out_dir, 'flow.cards.md')
    with open(cards_path, 'w') as f:
        f.write("# Cross-Contract Flow Analysis\n\n")
        f.write(f"**Source:** {args.source}\n")
        f.write(f"**Contracts:** {len(all_contracts)} | **Functions:** {len(all_functions)}\n\n")

        if patterns:
            f.write("## Temporal Patterns Detected\n\n")
            for p in patterns:
                sev = p.get('severity_hint', '?')
                f.write(f"### [{sev}] {p['pattern']}\n")
                f.write(f"- **Function:** `{p['contract']}.{p['function']}` (line {p['line']})\n")
                f.write(f"- **Detail:** {p['detail']}\n")
                f.write(f"- **Check:** {p['description']}\n")
                if p.get('check_ids'):
                    f.write(f"- **Check IDs:** {', '.join(p['check_ids'])}\n")
                f.write("\n")
        else:
            f.write("No temporal patterns detected.\n")

        if call_graph:
            f.write("\n## Call Graph\n\n")
            for caller, callees in call_graph.items():
                f.write(f"- `{caller}` → {', '.join(f'`{c}`' for c in callees)}\n")

        if flow['unresolved_targets']:
            f.write(f"\n## Unresolved External Targets ({len(flow['unresolved_targets'])})\n\n")
            for t in flow['unresolved_targets']:
                f.write(f"- `{t}`\n")
            f.write("\n*These targets need manual verification.*\n")

    print(f"=== Output: {cards_path} ===")
    print(f"\nPatterns: {len(patterns)} total")
    print(f"Unresolved targets: {len(flow['unresolved_targets'])}")

if __name__ == '__main__':
    main()
