#!/usr/bin/env python3
"""
extract_roles.py — Extract actual role/actor from finding content.
Role = CODE PATH, not person. Reads finding text to determine:
- Who can trigger? (admin/owner/any caller/privileged/contract)
- What role in code? (onlyOwner/onlyRole/require(msg.sender) = admin, etc)
- Is "attacker" framing used? (should be reframed to trigger/path/role)

Source: solodit.db (content field)
Output: solodit.db (new columns) + analysis.db (role_extraction table)
"""
import sqlite3, os, re, json
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
DB = os.path.join(DSH_ROOT, "audit-data", "solodit.db")
ANALYSIS_DB = os.path.join(DSH_ROOT, "audit-data", "analysis.db")

# Role patterns (ordered by specificity - most specific first)
ROLE_PATTERNS = {
    # Code-level roles (what CODE can reach)
    "admin_role": [
        r'onlyOwner', r'onlyRole', r'onlyAdmin', r'onlyGovernance',
        r'msg\.sender\s*==\s*owner', r'require.*owner', r'default_admin_role',
        r'admin.*can', r'owner.*can', r'privileged.*function',
        r'DEFAULT_ADMIN_ROLE', r'grantRole', r'hasRole',
        r'admin\s+key', r'centralized.*admin',
    ],
    "any_caller": [
        r'anyone\s+can', r'any\s+(user|caller|address|account|participant)',
        r'unprotected\s+function', r'no\s+access\s+control',
        r'missing.*access.*control', r'without.*authorization',
        r'permissionless', r'public.*function',
    ],
    "contract_role": [
        r'any\s+contract', r'external\s+contract', r'callback',
        r'flash\s*loan', r'ERC777.*hook', r'onERC721Received',
        r'delegatecall', r'proxy.*implementation',
    ],
    "machine_system": [
        r'oracle', r'price\s+feed', r'keeper', r'bot',
        r'automatic', r'automated', r'off.?chain.*trigger',
        r'block.*producer', r'miner', r'validator',
        r'sequencer', r'relayer',
    ],
    "timelock_governance": [
        r'timelock', r'governance', r'voting', r'proposal',
        r'multisig', r'4.?of.?7', r'3.?of.?5',
    ],
    "privileged_user": [
        r'whitelist', r'authorized.*user', r'registered.*user',
        r'verified.*user', r'KYC', r'preminter', r'preapprover',
    ],
    # What should NOT be there (framing issues)
    "attacker_framing": [
        r'\battacker\b', r'\bmisan\s*can\b', r'\bthreat\s*actor\b',
        r'\badversary\b', r'\benemy\b', r'\bhostile\b',
    ],
    "malicious_framing": [
        r'\bmalicious\b', r'\badversarial\b', r'\bevil\b',
        r'\bbad\s*actor\b', r'\bexploiter\b',
    ],
}

def extract_roles(content, title=""):
    """Extract roles from finding content. Returns dict of detected roles."""
    if not content:
        return {"detected_roles": [], "primary_role": "UNKNOWN", "has_attacker_framing": False}
    
    text = (content + ' ' + title).lower()
    detected = []
    
    for role_name, patterns in ROLE_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                if role_name not in detected:
                    detected.append(role_name)
                break
    
    # Determine primary role (most specific)
    role_priority = [
        "admin_role", "privileged_user", "timelock_governance",
        "any_caller", "contract_role", "machine_system",
        "attacker_framing", "malicious_framing",
    ]
    primary = "UNKNOWN"
    for r in role_priority:
        if r in detected:
            primary = r
            break
    
    has_attacker = "attacker_framing" in detected
    has_malicious = "malicious_framing" in detected
    
    return {
        "detected_roles": detected,
        "primary_role": primary,
        "has_attacker_framing": has_attacker or has_malicious,
    }

def reframe_role(role, content=""):
    """Generate reframed actor description (trigger/path/role)."""
    reframes = {
        "admin_role": "Admin role (onlyOwner/onlyRole) in code",
        "any_caller": "Any caller of unprotected function (no access control)",
        "contract_role": "External contract callback/hook",
        "machine_system": "Oracle/keeper/automated system trigger",
        "timelock_governance": "Governance/timelock action",
        "privileged_user": "Whitelisted/registered user",
        "attacker_framing": "Any caller (reframe: not 'attacker')",
        "malicious_framing": "Any caller (reframe: not 'malicious')",
        "UNKNOWN": "Role not stated in finding — needs manual verification",
    }
    return reframes.get(role, role)

def main():
    db = sqlite3.connect(DB)
    cur = db.cursor()
    
    # Add role columns if not exist
    try:
        cur.execute("ALTER TABLE findings ADD COLUMN role_primary TEXT DEFAULT ''")
    except:
        pass
    try:
        cur.execute("ALTER TABLE findings ADD COLUMN role_detected TEXT DEFAULT ''")
    except:
        pass
    try:
        cur.execute("ALTER TABLE findings ADD COLUMN has_attacker_framing INTEGER DEFAULT 0")
    except:
        pass
    try:
        cur.execute("ALTER TABLE findings ADD COLUMN role_reframed TEXT DEFAULT ''")
    except:
        pass
    db.commit()
    
    # Get HIGH/CRITICAL findings with content
    findings = cur.execute("""
        SELECT id, title, content, impact FROM findings 
        WHERE impact IN ('HIGH','CRITICAL') 
        AND content IS NOT NULL AND content != ''
    """).fetchall()
    
    print(f"Processing {len(findings)} HIGH/CRITICAL findings...")
    
    stats = {
        "total": 0,
        "admin_role": 0,
        "any_caller": 0,
        "attacker_framing": 0,
        "malicious_framing": 0,
        "no_role": 0,
        "UNKNOWN": 0,
    }
    
    for fid, title, content, impact in findings:
        roles = extract_roles(content, title)
        reframed = reframe_role(roles["primary_role"])
        
        cur.execute("""
            UPDATE findings SET 
                role_primary = ?, 
                role_detected = ?, 
                has_attacker_framing = ?,
                role_reframed = ?
            WHERE id = ?
        """, (
            roles["primary_role"],
            ','.join(roles["detected_roles"]),
            1 if roles["has_attacker_framing"] else 0,
            reframed,
            fid,
        ))
        
        stats["total"] += 1
        if roles["primary_role"] == "admin_role":
            stats["admin_role"] += 1
        elif roles["primary_role"] == "any_caller":
            stats["any_caller"] += 1
        elif roles["primary_role"] == "attacker_framing":
            stats["attacker_framing"] += 1
        elif roles["primary_role"] == "malicious_framing":
            stats["malicious_framing"] += 1
        elif roles["primary_role"] == "UNKNOWN":
            stats["UNKNOWN"] += 1
        if roles["has_attacker_framing"]:
            stats["attacker_framing"] += 1
    
    db.commit()
    
    # Summary
    print(f"\n=== ROLE EXTRACTION RESULTS ===")
    print(f"Total HIGH/CRITICAL: {stats['total']}")
    print(f"  admin_role (onlyOwner/onlyRole): {stats['admin_role']} ({stats['admin_role']*100//stats['total']}%)")
    print(f"  any_caller (no access control): {stats['any_caller']} ({stats['any_caller']*100//stats['total']}%)")
    print(f"  attacker framing (needs reframe): {stats['attacker_framing']} ({stats['attacker_framing']*100//stats['total']}%)")
    print(f"  UNKNOWN (role not stated): {stats['UNKNOWN']} ({stats['UNKNOWN']*100//stats['total']}%)")
    
    # Sample reframes
    print(f"\n=== SAMPLE REFRAMES ===")
    samples = cur.execute("""
        SELECT id, impact, substr(title,1,50), role_primary, role_reframed, has_attacker_framing
        FROM findings 
        WHERE has_attacker_framing = 1 
        LIMIT 5
    """).fetchall()
    for row in samples:
        print(f"  [{row[1]}] {row[2]}")
        print(f"    role: {row[3]} → {row[4]}")
    
    db.close()

if __name__ == '__main__':
    main()
