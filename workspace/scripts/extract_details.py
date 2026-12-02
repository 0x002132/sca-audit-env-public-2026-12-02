#!/usr/bin/env python3
"""
extract_details.py — Extract root cause, vuln details, and infer role from UNKNOWN.
Reads finding content to extract:
- Root cause code snippet
- Vulnerability details (mechanism)
- Inferred role from vulnerability type
"""
import sqlite3, os, re, json

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
DB = os.path.join(DSH_ROOT, "audit-data", "solodit.db")

# ── Vulnerability type → inferred role ──
VULN_TYPE_ROLE = {
    'oracle': 'machine_system',
    'overflow': 'any_caller',
    'underflow': 'any_caller',
    'arithmetic': 'any_caller',
    'rounding': 'any_caller',
    'precision': 'any_caller',
    'front-run': 'any_caller',
    'frontrun': 'any_caller',
    'signature': 'any_caller',
    'replay': 'any_caller',
    'reentrancy': 'contract_role',
    'proxy': 'admin_role',
    'upgrade': 'admin_role',
    'flash loan': 'contract_role',
    'flashloan': 'contract_role',
    'access control': 'any_caller',
    'unprotected': 'any_caller',
    'integer': 'any_caller',
    'gas': 'any_caller',
    'dos': 'any_caller',
    'denial of service': 'any_caller',
}

def infer_role_from_type(content, title=""):
    """Infer role from vulnerability type keywords."""
    text = ((content or '') + ' ' + (title or '')).lower()
    for vuln_type, role in VULN_TYPE_ROLE.items():
        if vuln_type in text:
            return role, vuln_type
    return None, None

def extract_root_cause(content):
    """Extract root cause code snippet from finding content."""
    if not content:
        return ""
    
    # Look for code blocks
    code_blocks = re.findall(r'```(?:solidity|rust|move|go|javascript|python|vyper)?\n(.*?)```', content, re.DOTALL)
    
    if code_blocks:
        # Return the first substantial code block (likely the root cause)
        for block in code_blocks:
            if len(block.strip()) > 50:  # Skip tiny snippets
                return block.strip()[:1000]
    
    # Look for inline code with file references
    # Pattern: File.sol:123 or file.move:456
    file_refs = re.findall(r'`(\w+\.(?:sol|rs|move|go|js|py|vy)):(\d+)`', content)
    if file_refs:
        # Find the code around that reference
        for fname, linenum in file_refs[:1]:
            # Find the code snippet near this reference
            pattern = re.escape(fname) + r':\s*' + re.escape(linenum)
            idx = content.find(fname + ':' + linenum)
            if idx > 0:
                # Get surrounding context
                start = max(0, idx - 200)
                end = min(len(content), idx + 500)
                snippet = content[start:end]
                # Clean up
                snippet = re.sub(r'^.*?(?=\n)', '', snippet, flags=re.M)
                return snippet.strip()[:1000]
    
    return ""

def extract_vuln_details(content):
    """Extract vulnerability details (mechanism description)."""
    if not content:
        return ""
    
    # Look for sections that describe the vulnerability
    patterns = [
        r'(?:##|###)\s*(?:Vulnerability Details?|Description|Issue|Bug|Problem)\s*\n+(.*?)(?=\n##|\n###|\Z)',
        r'(?:##|###)\s*(?:Root Cause|Root Cause Analysis)\s*\n+(.*?)(?=\n##|\n###|\Z)',
        r'(?:##|###)\s*(?:Summary|Overview)\s*\n+(.*?)(?=\n##|\n###|\Z)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
        if match:
            text = match.group(1).strip()
            if len(text) > 50:
                return text[:1500]
    
    # Fallback: first 500 chars after metadata
    text = content
    # Skip metadata header
    lines = text.split('\n')
    content_start = 0
    for i, line in enumerate(lines):
        if line.startswith('##') or (line and not line.startswith('-') and not line.startswith('#') and len(line.strip()) > 20):
            content_start = i
            break
    
    result = '\n'.join(lines[content_start:])
    return result[:1500]

def main():
    db = sqlite3.connect(DB)
    cur = db.cursor()
    
    # Add columns if not exist
    for col, typ in [('root_cause_code', 'TEXT'), ('vuln_details', 'TEXT'), ('inferred_role', 'TEXT'), ('inferred_from', 'TEXT')]:
        try:
            cur.execute(f"ALTER TABLE findings ADD COLUMN {col} {typ} DEFAULT ''")
        except:
            pass
    db.commit()
    
    # Process HIGH/CRITICAL findings
    findings = cur.execute("""
        SELECT id, title, content, role_primary, impact 
        FROM findings 
        WHERE impact IN ('HIGH','CRITICAL') 
        AND content IS NOT NULL AND content != ''
    """).fetchall()
    
    print(f"Processing {len(findings)} findings...")
    
    stats = {'root_cause': 0, 'vuln_details': 0, 'inferred': 0}
    
    for fid, title, content, current_role, impact in findings:
        # Extract root cause code
        root_cause = extract_root_cause(content)
        if root_cause:
            stats['root_cause'] += 1
        
        # Extract vulnerability details
        vuln_details = extract_vuln_details(content)
        if vuln_details:
            stats['vuln_details'] += 1
        
        # Infer role if UNKNOWN
        inferred_role = ''
        inferred_from = ''
        if current_role == 'UNKNOWN' or not current_role:
            role, vuln_type = infer_role_from_type(content, title)
            if role:
                inferred_role = role
                inferred_from = vuln_type
                stats['inferred'] += 1
        
        cur.execute("""
            UPDATE findings SET 
                root_cause_code = ?,
                vuln_details = ?,
                inferred_role = ?,
                inferred_from = ?
            WHERE id = ?
        """, (root_cause, vuln_details, inferred_role, inferred_from, fid))
    
    db.commit()
    
    # Summary
    total = len(findings)
    print(f"\n=== EXTRACTION RESULTS ===")
    print(f"Total: {total}")
    print(f"Root cause code: {stats['root_cause']} ({stats['root_cause']*100//total}%)")
    print(f"Vuln details: {stats['vuln_details']} ({stats['vuln_details']*100//total}%)")
    print(f"Role inferred: {stats['inferred']} (from UNKNOWN)")
    
    # Update role_primary for inferred
    if stats['inferred'] > 0:
        cur.execute("""
            UPDATE findings 
            SET role_primary = inferred_role 
            WHERE inferred_role != '' AND (role_primary = 'UNKNOWN' OR role_primary = '')
        """)
        db.commit()
        # Re-count
        print(f"\n=== AFTER INFERENCE ===")
        for row in cur.execute("""
            SELECT role_primary, COUNT(*) FROM findings 
            WHERE impact IN ('HIGH','CRITICAL') 
            GROUP BY role_primary ORDER BY COUNT(*) DESC
        """).fetchall():
            print(f"  {row[0]:25s} {row[1]:>5} ({row[1]*100//total}%)")
    
    # Sample
    print(f"\n=== SAMPLE: root cause + vuln details ===")
    samples = cur.execute("""
        SELECT id, substr(title,1,40), 
               substr(root_cause_code,1,80),
               substr(vuln_details,1,80)
        FROM findings 
        WHERE root_cause_code != '' AND impact='HIGH'
        LIMIT 3
    """).fetchall()
    for s in samples:
        print(f"\n  [{s[0]}] {s[1]}")
        print(f"    root_cause: {s[2]}...")
        print(f"    details: {s[3]}...")
    
    db.close()

if __name__ == '__main__':
    main()
