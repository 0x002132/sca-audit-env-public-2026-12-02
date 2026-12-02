#!/usr/bin/env python3
"""
analysis_db.py — Create and manage analysis results database.
Stores: graph results, flow patterns, hypotheses, analyzer output.
All analysis tools write here instead of loose files/stdout.
"""
import sqlite3, os, json, hashlib
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
DB_PATH = os.path.join(DSH_ROOT, "audit-data", "analysis.db")

SCHEMA = """
-- Graph analysis results (data_flow, storage_graph, call_graph, value_flow, cfg)
CREATE TABLE IF NOT EXISTS graph_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,           -- groups results from one analysis run
    tool TEXT NOT NULL,             -- 'data_flow'|'storage_graph'|'call_graph'|'value_flow'|'cfg'
    source_path TEXT NOT NULL,      -- what was analyzed
    runtime TEXT DEFAULT 'any',     -- 'evm'|'move'|'rust'|'any'
    contracts_count INTEGER DEFAULT 0,
    result_json TEXT NOT NULL,      -- full JSON result
    created_at TEXT DEFAULT (datetime('now'))
);

-- Individual graph edges/nodes (queryable)
CREATE TABLE IF NOT EXISTS graph_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    edge_type TEXT NOT NULL,        -- 'data_flow'|'storage_access'|'call'|'value_flow'
    src_contract TEXT,
    src_function TEXT,
    dst_contract TEXT,
    dst_function TEXT,
    variable TEXT,
    mode TEXT,                      -- 'read'|'write'|'call'|'sink'|'source'
    line INTEGER,
    detail TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- Flow analysis patterns (cross-contract temporal)
CREATE TABLE IF NOT EXISTS flow_patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    pattern TEXT NOT NULL,          -- 'CEI_VIOLATION'|'READ_ONLY_REENTRANCY'|etc
    severity_hint TEXT,
    contract TEXT,
    function TEXT,
    line INTEGER,
    detail TEXT,
    check_ids TEXT,                -- JSON array of checklist IDs
    description TEXT,
    source_path TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- Hypotheses (novel bug candidates)
CREATE TABLE IF NOT EXISTS hypotheses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    hypothesis_id TEXT NOT NULL,    -- e.g. 'inv-collateral_coverage'
    type TEXT NOT NULL,             -- 'invariant'|'adversarial_sequence'|'signal'
    invariant TEXT,
    sequence TEXT,
    statement TEXT NOT NULL,
    runtime TEXT,
    severity_hint TEXT,
    validation_status TEXT,
    signals_found TEXT,             -- JSON array
    falsification_test TEXT,
    status TEXT DEFAULT 'open',     -- 'open'|'confirmed'|'falsified'|'unresolved'
    created_at TEXT DEFAULT (datetime('now'))
);

-- Analyzer results (21 analyzers from System A)
CREATE TABLE IF NOT EXISTS analyzer_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    analyzer TEXT NOT NULL,         -- 'reentrancy'|'oracle'|'access-control'|etc
    source_path TEXT NOT NULL,
    findings_count INTEGER DEFAULT 0,
    result_json TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- Run metadata (groups everything from one audit run)
CREATE TABLE IF NOT EXISTS analysis_runs (
    run_id TEXT PRIMARY KEY,
    target TEXT,
    runtime TEXT,
    source_path TEXT,
    tools_run TEXT,                -- JSON array of tools used
    total_findings INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now'))
);

-- Indexes for fast lookup
CREATE INDEX IF NOT EXISTS idx_graph_results_run ON graph_results(run_id, tool);
CREATE INDEX IF NOT EXISTS idx_graph_edges_run ON graph_edges(run_id, edge_type);
CREATE INDEX IF NOT EXISTS idx_flow_patterns_run ON flow_patterns(run_id, pattern);
CREATE INDEX IF NOT EXISTS idx_hypotheses_run ON hypotheses(run_id, status);
CREATE INDEX IF NOT EXISTS idx_analyzer_results_run ON analyzer_results(run_id, analyzer);
"""

def ensure_hypothesis_validation_status(db):
    columns = {row[1] for row in db.execute("PRAGMA table_info(hypotheses)")}
    if columns and 'validation_status' not in columns:
        db.execute("ALTER TABLE hypotheses ADD COLUMN validation_status TEXT")
        db.commit()

def get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.executescript(SCHEMA)
    ensure_hypothesis_validation_status(db)
    return db

def save_graph_result(run_id, tool, source_path, runtime, contracts_count, result):
    """Save graph analysis result."""
    db = get_db()
    db.execute("""INSERT INTO graph_results 
        (run_id, tool, source_path, runtime, contracts_count, result_json)
        VALUES (?,?,?,?,?,?)""",
        (run_id, tool, source_path, runtime, contracts_count, json.dumps(result)))
    db.commit()
    db.close()

def save_graph_edges(run_id, edges):
    """Save individual graph edges."""
    db = get_db()
    for e in edges:
        db.execute("""INSERT INTO graph_edges 
            (run_id, edge_type, src_contract, src_function, dst_contract, dst_function,
             variable, mode, line, detail)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (run_id, e.get('edge_type'), e.get('src_contract'), e.get('src_function'),
             e.get('dst_contract'), e.get('dst_function'), e.get('variable'),
             e.get('mode'), e.get('line'), e.get('detail')))
    db.commit()
    db.close()

def save_flow_patterns(run_id, patterns):
    """Save flow analysis patterns."""
    db = get_db()
    for p in patterns:
        db.execute("""INSERT INTO flow_patterns 
            (run_id, pattern, severity_hint, contract, function, line, 
             detail, check_ids, description, source_path)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (run_id, p.get('pattern'), p.get('severity_hint'), p.get('contract'),
             p.get('function'), p.get('line'), p.get('detail'),
             json.dumps(p.get('check_ids', [])), p.get('description'),
             p.get('source_path')))
    db.commit()
    db.close()

def save_hypotheses(run_id, hypotheses):
    """Save hypotheses."""
    db = get_db()
    for h in hypotheses:
        db.execute("""INSERT INTO hypotheses 
            (run_id, hypothesis_id, type, invariant, sequence, statement,
             runtime, severity_hint, validation_status, signals_found, falsification_test)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (run_id, h.get('id'), h.get('type'), h.get('invariant'),
             h.get('sequence'), h.get('statement'), h.get('runtime'),
             h.get('severity_hint'), h.get('validation_status', 'candidate_unvalidated'),
             json.dumps(h.get('signals_found', [])),
             h.get('falsification_test')))
    db.commit()
    db.close()

def save_analyzer_result(run_id, analyzer, source_path, findings_count, result):
    """Save analyzer result."""
    db = get_db()
    db.execute("""INSERT INTO analyzer_results 
        (run_id, analyzer, source_path, findings_count, result_json)
        VALUES (?,?,?,?,?)""",
        (run_id, analyzer, source_path, findings_count, json.dumps(result)))
    db.commit()
    db.close()

def query_edges(edge_type=None, variable=None, contract=None, limit=50):
    """Query graph edges."""
    db = get_db()
    query = "SELECT * FROM graph_edges WHERE 1=1"
    params = []
    if edge_type:
        query += " AND edge_type = ?"
        params.append(edge_type)
    if variable:
        query += " AND variable LIKE ?"
        params.append(f"%{variable}%")
    if contract:
        query += " AND (src_contract = ? OR dst_contract = ?)"
        params.extend([contract, contract])
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    rows = db.execute(query, params).fetchall()
    db.close()
    return [dict(zip([c[0] for c in db.execute("SELECT * FROM graph_edges LIMIT 0").description], r)) for r in rows]

def query_flow_patterns(pattern=None, severity=None, limit=50):
    """Query flow patterns."""
    db = get_db()
    query = "SELECT * FROM flow_patterns WHERE 1=1"
    params = []
    if pattern:
        query += " AND pattern = ?"
        params.append(pattern)
    if severity:
        query += " AND severity_hint = ?"
        params.append(severity)
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    cur = db.execute(query, params)
    cols = [c[0] for c in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    db.close()
    return rows

def query_hypotheses(status=None, runtime=None, limit=50):
    """Query hypotheses."""
    db = get_db()
    query = "SELECT * FROM hypotheses WHERE 1=1"
    params = []
    if status:
        query += " AND status = ?"
        params.append(status)
    if runtime:
        query += " AND runtime = ?"
        params.append(runtime)
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    cur = db.execute(query, params)
    cols = [c[0] for c in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    db.close()
    return rows

def stats():
    """Get analysis database statistics."""
    db = get_db()
    result = {}
    for table in ['graph_results', 'graph_edges', 'flow_patterns', 'hypotheses', 'analyzer_results']:
        result[table] = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    db.close()
    return result

if __name__ == '__main__':
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == 'stats':
        s = stats()
        print(json.dumps(s, indent=2))
    else:
        db = get_db()
        print(f"Database created: {DB_PATH}")
        print(f"Tables: graph_results, graph_edges, flow_patterns, hypotheses, analyzer_results, analysis_runs")
        db.close()
