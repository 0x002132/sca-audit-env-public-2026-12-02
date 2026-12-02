#!/usr/bin/env python3
"""
audit_workflow.py — Simple workflow entry point.
Run: python scripts/audit_workflow.py <command> [args]
No pipes, no manual JSON parsing. Clear output.
"""
import sys, os, json, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)

def run(cmd, args=None):
    """Run a script and return output."""
    full_cmd = ['python3', os.path.join(HERE, cmd)] + (args or [])
    result = subprocess.run(full_cmd, capture_output=True, text=True, timeout=120, cwd=PROJECT)
    return result.stdout, result.stderr, result.returncode

def route(signals, runtime='evm'):
    """Route signals to security terms."""
    out, err, code = run('audit_brain.py', ['route', '--signals', signals, '--runtime', runtime])
    if code != 0:
        print(f"ERROR: {err[:200]}")
        return
    data = json.loads(out)
    print(f"Runtime: {data['runtime']} | Signals: {data['signals']}")
    if data.get('status') == 'UNKNOWN_SURFACE':
        print("⚠️  UNKNOWN_SURFACE — no routing rule matched")
        return
    print(f"Candidate terms ({len(data['candidate_terms'])}):")
    for i, t in enumerate(data['candidate_terms'][:5], 1):
        print(f"  {i}. {t['term']} (score: {t['overlap']})")

def lookup(term, runtime='evm', limit=5):
    """Pull evidence bundle for a term."""
    out, err, code = run('audit_brain.py', ['lookup', '--term', term, '--runtime', runtime, '--limit', str(limit)])
    if code != 0:
        print(f"ERROR: {err[:200]}")
        return
    data = json.loads(out)
    print(f"Term: {data['term']} | Runtime: {data['runtime']}")
    print(f"Findings: {data['finding_count_for_term']}")
    print(f"\nChecklist ({len(data['checklist'])}):")
    for c in data['checklist'][:3]:
        print(f"  [{c['check_id']}] {c['question'][:70]}")
    print(f"\nCards ({len(data.get('cards', []))}):")
    for card in data.get('cards', [])[:3]:
        print(f"  [{card['kind']}/{card['runtimes']}] {card['title'][:60]}")
    print(f"\nTop findings ({len(data['top_findings'])}):")
    for f in data['top_findings']:
        print(f"  [{f['impact']}] {f['protocol']} | {f['title'][:50]}")

def graph(tool, source):
    """Run graph analysis."""
    out, err, code = run('audit_brain.py', ['graph', '--tool', tool, '--source', source])
    if code != 0:
        print(f"ERROR: {err[:300]}")
        return
    data = json.loads(out)
    if not data.get('ok'):
        print(f"ERROR: {data.get('error', 'unknown')}")
        return
    print(f"✅ Graph analysis: {tool}")
    print(f"   Run ID: {data.get('run_id')}")
    print(f"   Saved to: {data.get('saved_to')}")
    r = data.get('result', {})
    if isinstance(r, dict) and 'storage' in r:
        print(f"   Storage edges: {len(r.get('storage', []))}")
        print(f"   Call edges: {len(r.get('calls', []))}")
        print(f"   Paths: {len(r.get('paths', []))}")
    elif isinstance(r, list):
        print(f"   Results: {len(r)}")

def severity(level):
    """Classify severity."""
    out, err, code = run('audit_brain.py', ['severity', '--impact', level])
    if code != 0:
        print(f"ERROR: {err[:200]}")
        return
    data = json.loads(out)
    print(f"Severity: {data['severity']} | Score: {data['score']}")
    print(f"Formula: {data['formula']}")

def severity_formula(formula):
    """Hacken formula severity."""
    out, err, code = run('audit_brain.py', ['severity', '--formula', formula])
    if code != 0:
        print(f"ERROR: {err[:200]}")
        return
    data = json.loads(out)
    print(f"Severity: {data['severity']} | Score: {data['score']}")
    print(f"Inputs: L={data['inputs']['likelihood']} I={data['inputs']['impact']} "
          f"E={data['inputs']['exploitability']} C={data['inputs']['complexity']}")
    print(f"Formula: {data['formula']}")

def stats():
    """Show analysis database statistics."""
    out, err, code = run('analysis_db.py', ['stats'])
    if code != 0:
        print(f"ERROR: {err[:200]}")
        return
    data = json.loads(out)
    print("📊 Analysis Database:")
    for table, count in data.items():
        status = "✅" if count > 0 else "⬜"
        print(f"  {status} {table}: {count}")

def hyp():
    """Derive hypotheses from graph analysis."""
    out, err, code = run('hypothesize_v2.py', [])
    if code != 0:
        print(f"ERROR: {err[:300]}")
        return
    print(out)

def report(report_path, poc=None, poc_output=None):
    """Generate report."""
    args = ['--report', report_path]
    if poc: args += ['--poc', poc]
    if poc_output: args += ['--poc-output', poc_output]
    out, err, code = run('report_generator.py', args)
    print(out)
    if code != 0 and err:
        print(f"ERROR: {err[:300]}")

def categories():
    """List vulnerability categories."""
    out, _, _ = run('report_generator.py', ['--list-categories'])
    print(out)

def status():
    """Full audit brain status."""
    print("=" * 50)
    print("🧠 AUDIT BRAIN STATUS")
    print("=" * 50)
    
    # Stats
    out, _, _ = run('analysis_db.py', ['stats'])
    data = json.loads(out)
    print("\n📊 Analysis DB:")
    for table, count in data.items():
        status = "✅" if count > 0 else "⬜"
        print(f"  {status} {table}: {count}")
    
    # Findings
    findings_dir = os.path.join(PROJECT, '.dsh', 'findings')
    if os.path.exists(findings_dir):
        findings = os.listdir(findings_dir)
        print(f"\n📁 Generated findings: {len(findings)}")
        for f in findings[:5]:
            print(f"  - {f[:60]}")
    
    # Scripts
    scripts = [f for f in os.listdir(HERE) if f.endswith('.py')]
    print(f"\n🔧 Scripts: {len(scripts)}")
    
    # Data
    data_dir = os.path.join(PROJECT, '.dsh', 'audit-data')
    for db in ['solodit.db', 'cards.db', 'analysis.db']:
        path = os.path.join(data_dir, db)
        if os.path.exists(path):
            size = os.path.getsize(path) / (1024*1024)
            print(f"  💾 {db}: {size:.1f} MB")

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("\nCommands:")
        print("  route <signals> [--runtime evm]")
        print("  lookup <term> [--runtime evm] [--limit 5]")
        print("  graph <tool> <source>")
        print("  severity <level>")
        print("  severity-formula <L,I,E,C>")
        print("  hyp")
        print("  stats")
        print("  report <report.json> [--poc file] [--poc-output file]")
        print("  categories")
        print("  status")
        return
    
    cmd = sys.argv[1]
    args = sys.argv[2:]
    
    if cmd == 'route':
        signals = args[0] if args else ''
        runtime = args[1] if len(args) > 1 else 'evm'
        route(signals, runtime)
    elif cmd == 'lookup':
        term = args[0] if args else ''
        runtime = args[1] if len(args) > 1 else 'evm'
        limit = args[2] if len(args) > 2 else '5'
        lookup(term, runtime, limit)
    elif cmd == 'graph':
        tool = args[0] if args else 'full_graph'
        source = args[1] if len(args) > 1 else '.'
        graph(tool, source)
    elif cmd == 'severity':
        level = args[0] if args else 'medium'
        severity(level)
    elif cmd == 'severity-formula':
        formula = args[0] if args else '3,4,0,0'
        severity_formula(formula)
    elif cmd == 'hyp':
        hyp()
    elif cmd == 'stats':
        stats()
    elif cmd == 'report':
        report(args[0] if args else '', 
               args[1] if len(args) > 1 else None,
               args[2] if len(args) > 2 else None)
    elif cmd == 'categories':
        categories()
    elif cmd == 'status':
        status()
    else:
        print(f"Unknown command: {cmd}")
        print(__doc__)

if __name__ == '__main__':
    main()
