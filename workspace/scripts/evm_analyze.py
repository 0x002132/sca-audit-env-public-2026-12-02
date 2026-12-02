#!/usr/bin/env python3
"""
evm_analyze.py — EVM bytecode verification.
Compares deployed bytecode vs compiled source. Detects proxy patterns.
Supports: EVM only.
Output: audit/bytecode.json
"""
import os, re, json, hashlib, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
AUDIT = os.path.join(DSH_ROOT, "audit")

PROXY_PATTERNS = {
    'transparent': {'init_code_hash': '363d3d373d3d3d363d73', 'desc': 'EIP-1967 transparent proxy'},
    'uups': {'init_code_hash': '363d3d373d3d3d363d73', 'desc': 'EIP-1822 UUPS proxy'},
    'minimal': {'init_code_hash': '3d602d80600a3d3981f3363d3d373d3d3d363d73', 'desc': 'EIP-1167 minimal proxy (clone)'},
    'diamond': {'selector': '1f931c1c', 'desc': 'EIP-2535 Diamond proxy'},
}

SELECTOR_PATTERN = re.compile(r'^63([0-9a-f]{8})')  # PUSH4 selector

def extract_selectors(bytecode_hex):
    """Extract function selectors from bytecode."""
    selectors = set()
    # Look for PUSH4 <selector> patterns
    for m in re.finditer(r'63([0-9a-f]{8})', bytecode_hex):
        selectors.add(m.group(1))
    return selectors

def detect_proxy(bytecode_hex):
    """Detect proxy pattern from bytecode prefix."""
    results = []
    if len(bytecode_hex) < 20:
        return results
    for name, pattern in PROXY_PATTERNS.items():
        if pattern.get('init_code_hash', '') in bytecode_hex[:100]:
            results.append({'pattern': name, 'desc': pattern['desc']})
    if 'delegatecall' in bytecode_hex and len(bytecode_hex) > 100:
        results.append({'pattern': 'delegatecall', 'desc': 'Contains DELEGATECALL'})
    return results

def bytecode_hash(bytecode_hex):
    """Compute keccak-like hash of bytecode (simplified: sha256)."""
    return hashlib.sha256(bytecode_hex.encode()).hexdigest()

def compare_bytecode(deployed_hex, compiled_hex):
    """Compare deployed vs compiled bytecode."""
    if not deployed_hex or not compiled_hex:
        return {'match': 'UNKNOWN', 'reason': 'missing bytecode'}
    
    # Normalize
    deployed = deployed_hex.lower().replace('0x', '')
    compiled = compiled_hex.lower().replace('0x', '')
    
    if deployed == compiled:
        return {'match': 'EXACT', 'deployed_hash': bytecode_hash(deployed), 'compiled_hash': bytecode_hash(compiled)}
    
    # Check if deployed is prefix of compiled (metadata differences)
    if deployed in compiled or compiled in deployed:
        return {'match': 'PREFIX', 'deployed_hash': bytecode_hash(deployed), 'compiled_hash': bytecode_hash(compiled),
                'note': 'Bytecode differs at metadata section — likely compiler version difference'}
    
    # Compare selectors
    dep_sels = extract_selectors(deployed)
    comp_sels = extract_selectors(compiled)
    common = dep_sels & comp_sels
    only_dep = dep_sels - comp_sels
    only_comp = comp_sels - dep_sels
    
    return {
        'match': 'DIFFERENT',
        'deployed_hash': bytecode_hash(deployed),
        'compiled_hash': bytecode_hash(compiled),
        'deployed_selectors': len(dep_sels),
        'compiled_selectors': len(comp_sels),
        'common_selectors': len(common),
        'only_deployed': list(only_dep)[:20],
        'only_compiled': list(only_comp)[:20],
        'note': 'Bytecode differs — check for proxy, delegatecall, or source mismatch'
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--deployed', help='Path to deployed bytecode hex file')
    parser.add_argument('--compiled', help='Path to compiled bytecode hex file')
    parser.add_argument('--out', default=None)
    args = parser.parse_args()

    out_dir = args.out or AUDIT
    os.makedirs(out_dir, exist_ok=True)

    result = {'runtime': 'evm'}

    # Load bytecode
    deployed_hex = ''
    if args.deployed and os.path.exists(args.deployed):
        deployed_hex = open(args.deployed).read().strip()
        result['deployed_size'] = len(deployed_hex) // 2
        result['deployed_selectors'] = len(extract_selectors(deployed_hex))
        result['proxy_patterns'] = detect_proxy(deployed_hex)

    compiled_hex = ''
    if args.compiled and os.path.exists(args.compiled):
        compiled_hex = open(args.compiled).read().strip()
        result['compiled_size'] = len(compiled_hex) // 2

    # Compare
    if deployed_hex and compiled_hex:
        result['comparison'] = compare_bytecode(deployed_hex, compiled_hex)
    elif deployed_hex:
        result['comparison'] = {'match': 'NO_REFERENCE', 'note': 'Only deployed bytecode provided, no compiled reference'}
    else:
        result['comparison'] = {'match': 'NO_DATA', 'note': 'No bytecode provided'}

    # Write output
    out_path = os.path.join(out_dir, 'bytecode.json')
    with open(out_path, 'w') as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))
    print(f"\nOutput: {out_path}")

if __name__ == '__main__':
    main()
