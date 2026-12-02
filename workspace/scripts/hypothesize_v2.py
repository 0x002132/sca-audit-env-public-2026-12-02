#!/usr/bin/env python3
"""
hypothesize_v2.py — Evidence-based hypothesis generation.
Derives hypotheses FROM graph_edges (actual code analysis), not templates.
Each hypothesis must cite: graph_edge_id, code evidence, falsification test.
"""
import sqlite3, os, json, hashlib
from datetime import datetime

try:
    from .analysis_db import ensure_hypothesis_validation_status
except ImportError:
    from analysis_db import ensure_hypothesis_validation_status

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
ANALYSIS_DB = os.path.join(DSH_ROOT, "audit-data", "analysis.db")
SOL_DIT_DB = os.path.join(DSH_ROOT, "audit-data", "solodit.db")

def get_db():
    db = sqlite3.connect(ANALYSIS_DB)
    db.row_factory = sqlite3.Row
    ensure_hypothesis_validation_status(db)
    return db

def derive_hypotheses_from_edges(db, run_id):
    """Derive unvalidated candidates from graph evidence for one analysis run."""
    hypotheses = []
    
    # Get all storage writes (potential state manipulation points)
    write_edges = db.execute("""
        SELECT * FROM graph_edges 
        WHERE run_id = ? AND mode = 'write' AND edge_type = 'storage_access'
        ORDER BY id
    """, (run_id,)).fetchall()
    
    # Get all data flows (potential value flows)
    data_flow_edges = db.execute("""
        SELECT * FROM graph_edges 
        WHERE run_id = ? AND edge_type = 'data_flow'
        ORDER BY id
    """, (run_id,)).fetchall()
    
    # Get all storage reads (potential stale reads)
    read_edges = db.execute("""
        SELECT * FROM graph_edges 
        WHERE run_id = ? AND mode = 'read' AND edge_type = 'storage_access'
        ORDER BY id
    """, (run_id,)).fetchall()
    
    # HYPOTHESIS 1: Write-before-read pattern (CEI violation)
    # Use variable + contract (src_function is empty)
    write_vars = {}
    for e in write_edges:
        var = e['variable']
        if var:
            if var not in write_vars:
                write_vars[var] = []
            write_vars[var].append(e)
    
    for var, writes in write_vars.items():
        if len(writes) < 2:
            continue
        # Check if same variable is written in multiple contexts
        contracts = set(e['src_contract'] for e in writes if e['src_contract'])
        lines = set(e['line'] for e in writes if e['line'])
        if len(lines) > 1:
            hypotheses.append({
                'type': 'state_consistency',
                'statement': f"Variable '{var}' written at {len(lines)} locations in {len(contracts)} contract(s) — state consistency check needed",
                'evidence_edges': [e['id'] for e in writes],
                'evidence_code': writes[0]['detail'] if writes[0]['detail'] else '',
                'falsification': f"Verify all writes to '{var}' maintain invariant across locations",
                'basis': f"graph_analysis: {len(lines)} write locations for '{var}'",
            })
    
    # HYPOTHESIS 2: Data flow with arithmetic (potential overflow/precision)
    seen_vars = set()
    for e in data_flow_edges:
        detail = (e['detail'] or '').lower()
        var = e['variable'] or '?'
        if var in seen_vars:
            continue
        if any(op in detail for op in ['+', '-', '*', '/', '%', 'mul', 'div', 'add', 'sub']):
            seen_vars.add(var)
            hypotheses.append({
                'type': 'arithmetic_risk',
                'statement': f"Data flow involving '{var}' uses arithmetic — check overflow/precision",
                'evidence_edges': [e['id']],
                'evidence_code': (e['detail'] or '')[:200],
                'falsification': f"Test arithmetic with boundary values for '{var}'",
                'basis': f"graph_analysis: arithmetic in data flow for '{var}'",
            })
    
    # HYPOTHESIS 3: Read after external call (stale read)
    for e in read_edges:
        detail = (e['detail'] or '')
        var = e['variable'] or '?'
        if any(pat in detail for pat in ['call{', 'delegatecall', '.call(', 'external', 'convertToAssets', 'totalAssets']):
            hypotheses.append({
                'type': 'stale_read',
                'statement': f"Storage read '{var}' after external call — verify state freshness",
                'evidence_edges': [e['id']],
                'evidence_code': detail[:200],
                'falsification': f"Verify '{var}' is read after state update, not before external call",
                'basis': f"graph_analysis: read of '{var}' involves external call",
            })
    
    # HYPOTHESIS 4: Cross-contract shared state (from flow_patterns)
    flow_patterns = db.execute("SELECT * FROM flow_patterns WHERE run_id = ?", (run_id,)).fetchall()
    for fp in flow_patterns:
        hypotheses.append({
            'type': 'cross_contract',
            'statement': f"{fp['pattern']}: {(fp['detail'] or '')[:100]}",
            'evidence_edges': [],
            'evidence_code': (fp['detail'] or ''),
            'falsification': fp['description'] or '',
            'basis': f"flow_pattern: {fp['pattern']}",
        })
    
    # HYPOTHESIS 5: Multiple reads of same variable (potential stale/consistency)
    read_vars = {}
    for e in read_edges:
        var = e['variable']
        if var:
            if var not in read_vars:
                read_vars[var] = []
            read_vars[var].append(e)
    
    for var, reads in read_vars.items():
        if len(reads) >= 3:  # Read many times = worth checking
            hypotheses.append({
                'type': 'consistency_check',
                'statement': f"Variable '{var}' read at {len(reads)} locations — verify all reads see consistent state",
                'evidence_edges': [e['id'] for e in reads[:5]],
                'evidence_code': (reads[0]['detail'] or '')[:200],
                'falsification': f"Verify all reads of '{var}' are after relevant state updates",
                'basis': f"graph_analysis: {len(reads)} read locations for '{var}'",
            })
    
    for hypothesis in hypotheses:
        hypothesis['run_id'] = run_id
        hypothesis['validation_status'] = 'candidate_unvalidated'
    return hypotheses

def save_hypotheses(db, run_id, hypotheses):
    """Save hypotheses to analysis.db with evidence links."""
    ensure_hypothesis_validation_status(db)
    for h in hypotheses:
        h_id = hashlib.sha256(f"{run_id}:{h['statement']}".encode()).hexdigest()[:16]
        db.execute("""
            INSERT OR REPLACE INTO hypotheses 
            (run_id, hypothesis_id, type, statement, runtime, severity_hint, validation_status,
             signals_found, falsification_test, status, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """, (
            run_id, h_id, h['type'], h['statement'],
            h.get('runtime', 'any'), None,
            h.get('validation_status', 'candidate_unvalidated'),
            json.dumps(h.get('evidence_edges', [])),
            h['falsification'], 'open',
            datetime.utcnow().isoformat(),
        ))
    db.commit()

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', help='Analysis run ID (default: latest)')
    args = parser.parse_args()
    
    db = get_db()
    
    # Get latest run or use provided
    if args.run_id:
        run_id = args.run_id
    else:
        latest = db.execute("SELECT run_id FROM graph_results ORDER BY id DESC LIMIT 1").fetchone()
        if not latest:
            print("No graph analysis found. Run audit_brain.py graph first.")
            return
        run_id = latest['run_id']
    
    print(f"Deriving hypotheses from graph analysis (run: {run_id})...")
    
    # Get graph stats
    edges_count = db.execute("SELECT COUNT(*) FROM graph_edges").fetchone()[0]
    flows_count = db.execute("SELECT COUNT(*) FROM flow_patterns").fetchone()[0]
    print(f"  graph_edges: {edges_count}")
    print(f"  flow_patterns: {flows_count}")
    
    # Derive hypotheses from actual graph data
    hypotheses = derive_hypotheses_from_edges(db, run_id)
    print(f"  hypotheses derived: {len(hypotheses)}")
    
    # Save to analysis.db
    save_hypotheses(db, run_id, hypotheses)
    
    # Also save to JSONL for compatibility
    jsonl_path = os.path.join(DSH_ROOT, "audit", "hypotheses.jsonl")
    with open(jsonl_path, 'w') as f:
        for h in hypotheses:
            h['run_id'] = run_id
            f.write(json.dumps(h, ensure_ascii=False) + '\n')
    
    # Summary
    print(f"\n=== HYPOTHESES (evidence-based) ===")
    by_type = {}
    for h in hypotheses:
        by_type[h['type']] = by_type.get(h['type'], 0) + 1
    for t, c in sorted(by_type.items(), key=lambda x: -x[1]):
        print(f"  {t:25s} {c:>5}")
    
    print(f"\nSample:")
    for h in hypotheses[:3]:
        print(f"  [candidate_unvalidated] {h['type']}: {h['statement'][:80]}")
        print(f"    evidence: {h['basis']}")
        print(f"    edges: {h.get('evidence_edges', [])[:3]}")
    
    # Verify DB
    total = db.execute("SELECT COUNT(*) FROM hypotheses").fetchone()[0]
    print(f"\nTotal in analysis.db: {total}")
    
    db.close()

if __name__ == '__main__':
    main()
