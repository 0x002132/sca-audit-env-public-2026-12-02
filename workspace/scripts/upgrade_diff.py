#!/usr/bin/env python3
"""
upgrade_diff.py — upgrade review via AST-level diff.
Compares old vs new source for storage compatibility, authorization changes.
Supports: Solidity, Move, Rust.
Output: audit/upgrade.cards.md
"""
import os, re, json, glob, hashlib, argparse
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
AUDIT = os.path.join(DSH_ROOT, "audit")

SOL_TYPE = r'(?:mapping\s*\([^;{}]*\)|[A-Za-z_]\w*(?:\.\w+)*(?:\s*\[\s*[A-Za-z0-9_]*\s*\])*)'
SOL_VIS = r'(?:public|private|internal|external|constant|immutable|transient|override(?:\s*\([^{};]*\))?)'
SOL_NOT_A_DECL = ('function', 'modifier', 'event', 'error', 'constructor', 'struct', 'enum',
                  'using', 'return', 'if', 'for', 'while', 'emit', 'require', 'assert',
                  'unchecked', 'assembly', 'try', 'catch', 'delete', 'new', 'type')


def blank_solidity_noise(text):
    """Blank comments and string literals, keeping byte offsets and newlines.

    A declaration inside a comment or a string is not storage: without this a doc comment naming a
    variable, or an ABI string, is read as a state variable and the layout diff reports a reorder
    between two identical declarations.
    """
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == '/' and i + 1 < n and text[i + 1] == '/':
            j = text.find('\n', i)
            j = n if j < 0 else j
            for k in range(i, j):
                out[k] = ' '
            i = j
        elif c == '/' and i + 1 < n and text[i + 1] == '*':
            j = text.find('*/', i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, min(j, n)):
                if text[k] not in '\r\n':
                    out[k] = ' '
            i = j
        elif c in '"\'':
            q = c
            j = i + 1
            while j < n:
                if text[j] == '\\':
                    j += 2
                    continue
                if text[j] == q:
                    j += 1
                    break
                j += 1
            for k in range(i, min(j, n)):
                if text[k] not in '\r\n':
                    out[k] = ' '
            i = j
        else:
            i += 1
    return ''.join(out)


def extract_solidity_state(path):
    """Extract state variables, functions, modifiers from Solidity.

    A state variable is a declaration at contract-body depth (brace depth 1), never a local, a struct
    field or a declaration inside a comment or string. The earlier shape read single letters out of
    prose and reported them as a storage reorder between two identical files.
    """
    text = open(path, encoding='utf-8', errors='replace').read()
    code = blank_solidity_noise(text)
    state = {
        'state_vars': [],
        'functions': [],
        'modifiers': [],
        'imports': [],
        'contracts': [],
    }
    # Contracts
    state['contracts'] = re.findall(r'contract\s+(\w+)', code)
    # State variables, one declaration per line at contract-body depth.
    decl = re.compile(r'^(' + SOL_TYPE + r')\s+((?:' + SOL_VIS + r'\s+)*)(\w+)\s*(?:=[^;]*)?;')
    depth = 0
    for line in code.split('\n'):
        stripped = line.strip()
        if depth == 1 and stripped and not stripped.startswith(SOL_NOT_A_DECL):
            m = decl.match(stripped)
            if m:
                state['state_vars'].append(m.group(3))
        depth += line.count('{') - line.count('}')
    # Functions
    for m in re.finditer(r'function\s+(\w+)\s*\(([^)]*)\)\s*([^{}]*)', code):
        state['functions'].append({'name': m.group(1), 'modifiers': m.group(3).strip()})
    # Modifiers
    state['modifiers'] = re.findall(r'modifier\s+(\w+)', code)
    # Imports (the literals are blanked above, so read them from the raw text)
    state['imports'] = re.findall(r'import\s+["\']([^"\']+)["\']', text)
    return state

def extract_move_state(path):
    """Extract struct fields, functions from Move."""
    text = open(path, encoding='utf-8', errors='replace').read()
    state = {'structs': [], 'functions': [], 'modules': []}
    state['modules'] = re.findall(r'module\s+(\w+)::(\w+)', text)
    for m in re.finditer(r'struct\s+(\w+)', text):
        state['structs'].append(m.group(1))
    for m in re.finditer(r'fun\s+(\w+)', text):
        state['functions'].append({'name': m.group(1)})
    return state

def extract_rust_state(path):
    """Extract structs, functions, accounts from Rust (Solana)."""
    text = open(path, encoding='utf-8', errors='replace').read()
    state = {'structs': [], 'functions': [], 'accounts': []}
    for m in re.finditer(r'struct\s+(\w+)', text):
        state['structs'].append(m.group(1))
    for m in re.finditer(r'fn\s+(\w+)', text):
        state['functions'].append({'name': m.group(1)})
    for m in re.finditer(r'#\[derive\(.*Account.*\)\]\s*(?:pub\s+)?struct\s+(\w+)', text):
        state['accounts'].append(m.group(1))
    return state

def detect_language(source_dir):
    langs = set()
    if glob.glob(os.path.join(source_dir, '**', '*.sol'), recursive=True): langs.add('solidity')
    if glob.glob(os.path.join(source_dir, '**', '*.move'), recursive=True): langs.add('move')
    if glob.glob(os.path.join(source_dir, '**', '*.rs'), recursive=True): langs.add('rust')
    return langs or {'solidity'}

def compare_states(old_state, new_state, lang):
    """Compare old vs new state, detect dangerous changes."""
    issues = []
    
    # Compare state vars (storage layout)
    old_vars = set(old_state.get('state_vars', []))
    new_vars = set(new_state.get('state_vars', []))
    removed = old_vars - new_vars
    added = new_vars - old_vars
    if removed:
        issues.append({'type': 'STORAGE_REMOVED', 'severity': 'HIGH',
                       'detail': f'Storage variables removed: {", ".join(removed)}. May cause storage collision on upgrade.'})
    if added:
        issues.append({'type': 'STORAGE_ADDED', 'severity': 'MEDIUM',
                       'detail': f'Storage variables added: {", ".join(added)}. Verify storage layout compatibility.'})
    # Reorder: same names, same count, different order. Two lists that print identically cannot be a
    # reorder, so the comparison is exact and names the first slot that moves.
    old_list = old_state.get('state_vars', [])
    new_list = new_state.get('state_vars', [])
    if old_vars == new_vars and len(old_list) == len(new_list) and old_list != new_list:
        first = next(i for i, (a, b) in enumerate(zip(old_list, new_list)) if a != b)
        issues.append({'type': 'STORAGE_REORDERED', 'severity': 'CRITICAL',
                       'detail': f'Storage variables reordered from slot {first}: old={old_list} new={new_list}. Storage collision risk!'})

    # Compare functions
    old_funcs = {f['name']: f for f in old_state.get('functions', [])}
    new_funcs = {f['name']: f for f in new_state.get('functions', [])}
    removed_funcs = set(old_funcs) - set(new_funcs)
    added_funcs = set(new_funcs) - set(old_funcs)
    if removed_funcs:
        issues.append({'type': 'FUNCTION_REMOVED', 'severity': 'HIGH',
                       'detail': f'Functions removed: {", ".join(removed_funcs)}. May break integrations.'})
    if added_funcs:
        issues.append({'type': 'FUNCTION_ADDED', 'severity': 'INFO',
                       'detail': f'Functions added: {", ".join(added_funcs)}'})

    # Compare modifiers
    old_mods = set(old_state.get('modifiers', []))
    new_mods = set(new_state.get('modifiers', []))
    removed_mods = old_mods - new_mods
    if removed_mods:
        issues.append({'type': 'MODIFIER_REMOVED', 'severity': 'CRITICAL',
                       'detail': f'Modifiers removed: {", ".join(removed_mods)}. May remove access control!'})

    # Compare imports
    old_imports = set(old_state.get('imports', []))
    new_imports = set(new_state.get('imports', []))
    changed_imports = old_imports ^ new_imports
    if changed_imports:
        issues.append({'type': 'IMPORT_CHANGED', 'severity': 'MEDIUM',
                       'detail': f'Imports changed: {", ".join(changed_imports)}. May indicate dependency version change.'})

    return issues

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--old', required=True, help='Path to old version source')
    parser.add_argument('--new', required=True, help='Path to new version source')
    parser.add_argument('--out', default=None)
    args = parser.parse_args()

    out_dir = args.out or AUDIT
    os.makedirs(out_dir, exist_ok=True)

    langs = detect_language(args.old)
    print(f"=== Detected: {', '.join(langs)} ===")

    extractors = {'solidity': extract_solidity_state, 'move': extract_move_state, 'rust': extract_rust_state}
    all_issues = []

    for lang in langs:
        ext_map = {'solidity': '*.sol', 'move': '*.move', 'rust': '*.rs'}
        extractor = extractors.get(lang, extract_solidity_state)
        ext = ext_map.get(lang, '*.sol')

        old_files = sorted(glob.glob(os.path.join(args.old, '**', ext), recursive=True))
        new_files = sorted(glob.glob(os.path.join(args.new, '**', ext), recursive=True))

        # Compare by filename
        old_by_name = {os.path.basename(f): f for f in old_files}
        new_by_name = {os.path.basename(f): f for f in new_files}

        for name in sorted(set(old_by_name) & set(new_by_name)):
            old_state = extractor(old_by_name[name])
            new_state = extractor(new_by_name[name])
            issues = compare_states(old_state, new_state, lang)
            for issue in issues:
                issue['file'] = name
                issue['runtime'] = lang
            all_issues.extend(issues)

    # Write output
    out_path = os.path.join(out_dir, 'upgrade.cards.md')
    with open(out_path, 'w') as f:
        f.write("# Upgrade Review\n\n")
        f.write(f"**Old:** {args.old}\n")
        f.write(f"**New:** {args.new}\n")
        f.write(f"**Issues found:** {len(all_issues)}\n\n")

        by_severity = defaultdict(list)
        for issue in all_issues:
            by_severity[issue['severity']].append(issue)

        for sev in ['CRITICAL', 'HIGH', 'MEDIUM', 'INFO']:
            if by_severity[sev]:
                f.write(f"## {sev}\n\n")
                for issue in by_severity[sev]:
                    f.write(f"### {issue['type']} ({issue['file']})\n")
                    f.write(f"{issue['detail']}\n\n")

    # Summary
    by_sev = defaultdict(int)
    for i in all_issues:
        by_sev[i['severity']] += 1
    print(f"\n=== DONE ===")
    print(f"Issues: {len(all_issues)}")
    print(f"By severity: {dict(by_sev)}")
    print(f"Output: {out_path}")

if __name__ == '__main__':
    main()
