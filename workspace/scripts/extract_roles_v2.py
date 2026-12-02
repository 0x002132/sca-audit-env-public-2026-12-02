#!/usr/bin/env python3
"""
extract_roles_v2.py — Fixed role extractor.
Fixes: narrow patterns (UNKNOWN inflated), broad patterns (machine false positive),
content filtering (skip metadata/recommendations).
"""
import sqlite3, os, re, json

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
DB = os.path.join(DSH_ROOT, "audit-data", "solodit.db")

# ── Content filtering: extract ONLY vulnerability description ──
def extract_description(content):
    """Extract vulnerability description, skip metadata/recommendations."""
    if not content:
        return ""
    
    # Skip metadata header (Source:, Native ID:, Severity:, etc.)
    # Find where actual description starts
    text = content
    
    # Remove metadata lines
    text = re.sub(r'^-\s*\*\*Source:.*$', '', text, flags=re.M)
    text = re.sub(r'^-\s*\*\*Native ID:.*$', '', text, flags=re.M)
    text = re.sub(r'^-\s*\*\*Severity:.*$', '', text, flags=re.M)
    text = re.sub(r'^-\s*\*\*Language:.*$', '', text, flags=re.M)
    text = re.sub(r'^-\s*\*\*Protocol:.*$', '', text, flags=re.M)
    text = re.sub(r'^-\s*\*\*Report date:.*$', '', text, flags=re.M)
    text = re.sub(r'^-\s*\*\*Link:.*$', '', text, flags=re.M)
    text = re.sub(r'^-\s*\*\*Finders?:.*$', '', text, flags=re.M)
    text = re.sub(r'^-\s*\*\*Tags?:.*$', '', text, flags=re.M)
    text = re.sub(r'^-\s*\*\*GitHub:.*$', '', text, flags=re.M)
    
    # Skip "Recommended Mitigation" / "Recommendation" sections
    # These often mention role but are about fixes, not the bug
    # BUT: only cut if marker appears LATER (after 200 chars), not at start
    for marker in ['## Recommended Mitigation', '## Recommended fix', 
                    '## Suggested fix', '### Recommended Mitigation']:
        idx = text.find(marker)
        if idx > 200:  # Only cut if it's after the main description
            text = text[:idx]
    
    # Skip "Further reading" / "References" sections (only if late)
    for marker in ['## Further reading', '## References', '### References']:
        idx = text.find(marker)
        if idx > 200:
            text = text[:idx]
    
    # If after filtering text is too short, use original content
    if len(text.strip()) < 100:
        text = content  # fallback to full content
    
    return text.strip()

# ── Role patterns (FIXED) ──
ROLE_PATTERNS = {
    # Code-level access control (most specific)
    "admin_role": [
        r'onlyOwner', r'onlyRole', r'onlyAdmin', r'onlyGovernance',
        r'onlyManager', r'onlyOperator', r'onlyAuthorized',
        r'DEFAULT_ADMIN_ROLE', r'grantRole', r'hasRole',
        r'msg\.sender\s*==\s*(owner|admin|governance)',
        r'require\s*\(\s*msg\.sender\s*==',
        r'admin.*privileg', r'owner.*privileg',
        r'admin.*can', r'owner.*can',
        r'centralized.*admin', r'admin.*central',
        r'privileged.*function', r'admin.*function',
        r'admin.*key', r'owner.*key',
        r'admin.*role', r'owner.*role',
        r'only.*admin', r'only.*owner',
        r'admin.*control', r'owner.*control',
        r'setAdmin', r'setOwner', r'transferOwnership',
        r'admin.*can\s+\w+', r'owner.*can\s+\w+',
    ],
    "any_caller": [
        r'anyone\s+can', r'any\s+(user|caller|address|account|participant|entity)',
        r'unprotected\s+(function|method|entry)',
        r'no\s+access\s+control', r'missing.*access.*control',
        r'without.*authorization', r'without.*permission',
        r'permissionless', r'open.*function',
        r'public.*function',
        r'without.*validat', r'without.*requir',
        r'any\s+external', r'any\s+arbitrary',
        r'arbitrary.*caller', r'unrestricted',
        r'missing.*check', r'missing.*validat',
        r'without.*check', r'no.*validat',
        r'not.*restrict', r'not.*limit',
        r'freely', r'unprotected',
    ],
    "contract_role": [
        r'any\s+contract', r'external\s+contract',
        r'callback', r'flash\s*loan', r'flashloan',
        r'ERC777.*hook', r'onERC721Received', r'onERC1155Received',
        r'delegatecall', r'proxy.*implementation',
        r'cross.?contract', r'inter.?contract',
        r're-?entran', r'reentrant',
    ],
    "machine_system": [
        r'\boracle\b.*(?:fail|stale|manipul|incorrect|wrong)',
        r'\bprice\s+feed\b', r'\bprice\s+oracle\b',
        r'\bsequencer\b.*(?:fail|censor|down|halt)',
        r'\bvalidator\b.*(?:fail|equivoc|double.?sign)',
        r'\bbridge\b.*(?:fail|stuck|block|censor)',
        r'\brelayer\b.*(?:fail|censor|skip)',
        r'\bkeeper\b.*(?:fail|skip|miss)',
        r'\bmempool\b', r'\bblock\s+(producer|builder|proposer)',
        r'\bconsensus\b.*(?:fail|halt|stall)',
        r'\bRPC\b.*(?:fail|node|provider)',
    ],
    "timelock_governance": [
        r'timelock', r'governance', r'voting', r'proposal',
        r'multisig', r'4.?of.?7', r'3.?of.?5', r'multi.?sig',
        r'quorum', r'delegate.*vote', r'vote.*delegat',
    ],
    "privileged_user": [
        r'whitelist', r'whitelisted',
        r'authorized.*user', r'registered.*user',
        r'verified.*user', r'KYC',
        r'preminter', r'preapprover', r'pre.?approved',
        r'member.*only', r'account.*only',
    ],
    # Framing issues (what should be reframed)
    "attacker_framing": [
        r'\battacker\b', r'\badversary\b', r'\bthreat\s*actor\b',
        r'\benemy\b', r'\bhostile\b',
    ],
    "malicious_framing": [
        r'\bmalicious\b', r'\badversarial\b',
        r'\bbad\s*actor\b', r'\bexploiter\b',
    ],
}

def extract_roles(content, title=""):
    """Extract roles from FULL content (no aggressive filtering)."""
    # Use full content + title - filtering removes role info
    text = ((content or '') + ' ' + (title or '')).lower()
    
    # Skip if text is too short
    if len(text) < 50:
        return {"detected_roles": [], "primary_role": "UNKNOWN", "has_attacker_framing": False}
    
    detected = []
    
    for role_name, patterns in ROLE_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                if role_name not in detected:
                    detected.append(role_name)
                break
    
    # Determine primary role (priority order)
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
    
    has_attacker = "attacker_framing" in detected or "malicious_framing" in detected
    
    return {
        "detected_roles": detected,
        "primary_role": primary,
        "has_attacker_framing": has_attacker,
        "content_length": len(text),
    }

def reframe_role(role):
    """Generate reframed actor description."""
    reframes = {
        "admin_role": "Admin/owner role in code (onlyOwner/onlyRole)",
        "any_caller": "Any caller of unprotected function",
        "contract_role": "External contract callback/hook",
        "machine_system": "Oracle/sequencer/bridge system trigger",
        "timelock_governance": "Governance/timelock action",
        "privileged_user": "Whitelisted/registered user",
        "attacker_framing": "Any caller (reframe from 'attacker')",
        "malicious_framing": "Any caller (reframe from 'malicious')",
        "UNKNOWN": "Role not determinable from content",
    }
    return reframes.get(role, role)

def main():
    db = sqlite3.connect(DB)
    cur = db.cursor()
    
    # Reset previous extraction
    cur.execute("UPDATE findings SET role_primary='', role_detected='', has_attacker_framing=0, role_reframed='' WHERE impact IN ('HIGH','CRITICAL')")
    db.commit()
    
    findings = cur.execute("""
        SELECT id, title, content, impact FROM findings 
        WHERE impact IN ('HIGH','CRITICAL') 
        AND content IS NOT NULL AND content != ''
    """).fetchall()
    
    print(f"Processing {len(findings)} HIGH/CRITICAL findings...")
    
    stats = {}
    
    for fid, title, content, impact in findings:
        roles = extract_roles(content, title)
        reframed = reframe_role(roles["primary_role"])
        
        cur.execute("""
            UPDATE findings SET 
                role_primary = ?, role_detected = ?, 
                has_attacker_framing = ?, role_reframed = ?
            WHERE id = ?
        """, (
            roles["primary_role"],
            ','.join(roles["detected_roles"]),
            1 if roles["has_attacker_framing"] else 0,
            reframed, fid,
        ))
        
        p = roles["primary_role"]
        stats[p] = stats.get(p, 0) + 1
    
    db.commit()
    
    # Summary
    total = len(findings)
    print(f"\n=== ROLE EXTRACTION v2 RESULTS ===")
    print(f"Total HIGH/CRITICAL: {total}")
    for role, count in sorted(stats.items(), key=lambda x: -x[1]):
        pct = count * 100 // total
        print(f"  {role:25s} {count:>5} ({pct}%)")
    
    # Verify UNKNOWN is now smaller
    unknown_pct = stats.get("UNKNOWN", 0) * 100 // total
    print(f"\nUNKNOWN: {unknown_pct}% (was 26%)")
    
    # Sample verification
    print(f"\n=== SAMPLE VERIFICATION ===")
    for role in ["UNKNOWN", "machine_system", "any_caller", "admin_role"]:
        sample = cur.execute("""
            SELECT substr(title,1,55) FROM findings 
            WHERE role_primary=? AND impact IN ('HIGH','CRITICAL')
            ORDER BY RANDOM() LIMIT 1
        """, (role,)).fetchone()
        if sample:
            print(f"  [{role:20s}] {sample[0]}")
    
    db.close()

if __name__ == '__main__':
    main()
