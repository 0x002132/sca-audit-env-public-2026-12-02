#!/usr/bin/env python3
"""
tag_languages.py — Auto-tag finding_languages based on content analysis.
Source: solodit.db ONLY (not the solodit/ folder).
Fixes incomplete finding_languages table.
"""
import sqlite3, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
DB = os.path.join(DSH_ROOT, "audit-data", "solodit.db")

# Language detection patterns (order matters - most specific first)
LANG_PATTERNS = {
    'Move': [
        r'\bmodule\s+\w+::\w+',
        r'\bfun\s+\w+\s*\(',
        r'\bsui::',
        r'\baptos::',
        r'\bmove_to\b',
        r'\bborrow_global\b',
        r'\bvector::',
        r'\bsigner\s*:',
        r'public\s+entry\s+fun',
        r'public\s+fun',
        r'#[a-z_]+\s*\n\s*(public\s+)?fun',
        r'\btype_name::get\b',
        r'\bbalance::value\b',
        r'\bcoin::',
        r'\bobject::',
        r'Move\.toml',
        r'Sui Move',
        r'Aptos Move',
        r'move_unit_test',
        r'sui move test',
        r'\bfun\s+\w+\s*\([^)]*\)\s*\{',
        r'\bpublic\s+(entry\s+)?fun\b',
        r'\bentry\s+fun\b',
        r'\bstruct\s+\w+\s*\{',
        r'\buse\s+\w+::\w+',
        r'\berror::\w+',
        r'\bevent::emit',
        r'\bdynamic_field::',
        r'\bbalance::join',
        r'\bbalance::split',
        r'\bbalance::zero',
        r'\bmath::',
        r'\bstring::utf8',
        r'\boption::',
        r'\btable::',
        r'\bvec_map::',
        r'\bclock::',
        r'\btx_context::',
        r'\btransfer::',
        r'\bobject::delete',
        r'\bobject::transfer',
        r'\bsui::transfer',
        r'\bsui::object',
        r'\blending_core::',
        r'\bpool::',
        r'\bstorage::',
        r'\bincentive',
        r'\blending::',
        r'\blending_v2::',
    ],
    'Rust': [
        r'\bfn\s+\w+\s*\(',
        r'\bpub\s+fn\b',
        r'\bmod\s+\w+\s*\{',
        r'\buse\s+solana_program\b',
        r'\bsolana_program::',
        r'\bdeclare_id!\b',
        r'\banchor_lang\b',
        r'#\[program\]',
        r'#\[account\]',
        r'\binvoke\s*\(',
        r'\binvoke_signed\s*\(',
        r'\bAccountInfo\b',
        r'Cargo\.toml',
        r'\.rs\b',
        r'\bcrate::',
        r'\bimpl\s+\w+',
    ],
    'Solidity': [
        r'\bpragma\s+solidity\b',
        r'\bcontract\s+\w+',
        r'\bfunction\s+\w+\s*\([^)]*\)\s*(public|private|internal|external)',
        r'\bmodifier\s+\w+',
        r'\bevent\s+\w+',
        r'\bmapping\s*\(',
        r'\brequire\s*\(',
        r'\bmsg\.sender\b',
        r'\bmsg\.value\b',
        r'\bblock\.timestamp\b',
        r'\baddress\s+ payable\b',
        r'\bIERC20\b',
        r'\bERC20\b',
        r'\bOwnable\b',
        r'@openzeppelin',
        r'\.sol\b',
    ],
    'Cairo': [
        r'\b#\[starknet::contract\]',
        r'\bstarknet::contract',
        r'#\[storage\]',
        r'#\[abi\]',
        r'\buse\s+starknet\b',
        r'\bfelt252\b',
        r'\bCairo\b',
        r'\.cairo\b',
        r'\bstarknet::',
        r'\bContractAddress\b',
    ],
    'Go': [
        r'\bpackage\s+main\b',
        r'\bfunc\s+\w+\s*\(',
        r'\bimport\s+\(',
        r'\bgo\s+func\b',
        r'\btype\s+\w+\s+struct\b',
        r'\bethereum\b',
        r'\bgeth\b',
        r'\.go\b',
        r'\babi\.Pack\b',
    ],
    'JavaScript': [
        r'\bconst\s+\w+\s*=',
        r'\brequire\s*\(',
        r'\bmodule\.exports\b',
        r'\basync\s+function\b',
        r'\.js\b',
        r'\bweb3\.js\b',
        r'\bethers\b',
    ],
    'TypeScript': [
        r'\binterface\s+\w+',
        r'\btype\s+\w+\s*=',
        r'\bimport\s+.*\s+from\b',
        r'\.ts\b',
        r'\.tsx\b',
    ],
    'Python': [
        r'\bdef\s+\w+\s*\(',
        r'\bclass\s+\w+\s*[:\(]',
        r'\bimport\s+\w+',
        r'\bfrom\s+\w+\s+import\b',
        r'\.py\b',
        r'\bweb3\.py\b',
    ],
    'Vyper': [
        r'@external',
        r'@internal',
        r'@payable',
        r'@nonreentrant',
        r'\bvyper\b',
        r'\.vy\b',
        r'@\w+:',
    ],
    'FunC': [
        r'\bpragma\s+func\b',
        r'\brecv\(\s*internal',
        r'\brecv\(\s*external',
        r'\bconst\s+\w+\s*:\s*int',
        r'\.fc\b',
        r'\bTON\b.*\bcontract\b',
    ],
}

def detect_language(text):
    """Detect language from content. Returns (language, confidence)."""
    scores = {}
    for lang, patterns in LANG_PATTERNS.items():
        score = 0
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
            score += len(matches)
        if score > 0:
            scores[lang] = score

    if not scores:
        return None, 0

    # Return language with highest score
    best = max(scores, key=scores.get)
    total = sum(scores.values())
    confidence = scores[best] / total if total > 0 else 0
    return best, confidence

def main():
    db = sqlite3.connect(DB)
    cur = db.cursor()

    # Get all language IDs
    langs = {row[1]: row[0] for row in cur.execute("SELECT id, name FROM languages")}
    print(f"Languages in DB: {list(langs.keys())}")

    # Get untagged findings
    untagged = cur.execute("""
        SELECT f.id, f.title, f.content
        FROM findings f
        WHERE NOT EXISTS (SELECT 1 FROM finding_languages fl WHERE fl.finding_id = f.id)
        AND (f.title IS NOT NULL AND f.title != '' OR f.content IS NOT NULL AND f.content != '')
    """).fetchall()
    print(f"Untagged findings: {len(untagged)}")

    tagged_count = 0
    by_lang = {}
    for fid, title, content in untagged:
        # Combine title + first 2000 chars of content for detection
        text = (title or '') + ' ' + (content or '')[:2000]
        lang, confidence = detect_language(text)

        if lang and confidence > 0.15:  # Lowered threshold from 0.3 to 0.15
            lang_id = langs.get(lang)
            if lang_id:
                try:
                    cur.execute("INSERT OR IGNORE INTO finding_languages (finding_id, language_id) VALUES (?, ?)", (fid, lang_id))
                    tagged_count += 1
                    by_lang[lang] = by_lang.get(lang, 0) + 1
                except:
                    pass

    db.commit()

    # Summary
    print(f"\n=== DONE ===")
    print(f"New language tags created: {tagged_count}")
    print(f"\nBy language:")
    for lang, count in sorted(by_lang.items(), key=lambda x: -x[1]):
        print(f"  {lang}: {count}")

    # Final counts
    print(f"\n=== FINAL COUNTS (all findings) ===")
    final = cur.execute("""
        SELECT l.name, COUNT(fl.finding_id)
        FROM languages l
        LEFT JOIN finding_languages fl ON l.id = fl.language_id
        GROUP BY l.id ORDER BY 2 DESC
    """).fetchall()
    for name, count in final:
        print(f"  {name}: {count}")

    total_tagged = cur.execute("SELECT COUNT(DISTINCT finding_id) FROM finding_languages").fetchone()[0]
    total_findings = cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    print(f"\nTotal tagged: {total_tagged}/{total_findings} ({total_tagged*100//total_findings}%)")

    db.close()

if __name__ == '__main__':
    main()
