#!/usr/bin/env python3
"""
compile_knowledge.py — preprocess ALL knowledge/ + checklist/ into compact cards.
Output: audit-data/cards.db (SQLite FTS5) + audit/coverage.json

Card schema (from debate consensus):
  id, kind, title, runtimes, tags, check_id, category_code,
  preconditions, mechanism, invariant, attack_sequence,
  mitigation, verification, source_path, source_hash, extraction_status

No plugin, no daemon. Runs as one-shot script.
"""
import sqlite3, json, os, re, hashlib, glob, sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
DATA = os.path.join(DSH_ROOT, "audit-data")
AUDIT = os.path.join(DSH_ROOT, "audit")
CARDS_DB = os.path.join(DATA, "cards.db")
COVERAGE = os.path.join(AUDIT, "coverage.json")

# ── Schema ──
SCHEMA = """
CREATE TABLE IF NOT EXISTS cards (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,              -- 'check' | 'mechanism' | 'attack_vector' | 'methodology' | 'finding_pattern'
    title TEXT NOT NULL,
    runtimes TEXT DEFAULT 'any',     -- 'evm' | 'solana' | 'move' | 'ton' | 'starknet' | 'any' (comma-sep)
    tags TEXT DEFAULT '',            -- comma-sep vuln_tags
    check_id TEXT DEFAULT '',        -- e.g. 'SOL-AM-PMA' or '474'
    category_code TEXT DEFAULT '',   -- e.g. 'SOL-Defi-Oracle'
    preconditions TEXT DEFAULT '',
    mechanism TEXT DEFAULT '',
    invariant TEXT DEFAULT '',
    attack_sequence TEXT DEFAULT '',
    mitigation TEXT DEFAULT '',
    verification TEXT DEFAULT '',
    source_path TEXT NOT NULL,       -- relative path from audit-data/
    source_hash TEXT NOT NULL,       -- sha256 of source file
    extraction_status TEXT DEFAULT 'full',  -- 'full' | 'partial' | 'reference_only' | 'failed'
    content TEXT DEFAULT '',         -- raw extracted content (for drill-down)
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE VIRTUAL TABLE IF NOT EXISTS cards_fts USING fts5(
    title, mechanism, invariant, attack_sequence, mitigation, preconditions,
    content=cards, content_rowid='rowid'
);

CREATE TABLE IF NOT EXISTS card_edges (
    from_id TEXT, to_id TEXT, relation TEXT,
    PRIMARY KEY (from_id, to_id, relation)
);

CREATE TABLE IF NOT EXISTS coverage (
    source_path TEXT PRIMARY KEY,
    status TEXT NOT NULL,            -- 'extracted' | 'reference_only' | 'extraction_failed' | 'skipped'
    cards_emitted INTEGER DEFAULT 0,
    error TEXT DEFAULT '',
    processed_at TEXT DEFAULT (datetime('now'))
);
"""

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()

def detect_runtime(text, path):
    """Detect runtime from content + path."""
    text_l = text.lower()
    path_l = path.lower()
    if any(x in path_l for x in ['solana', 'anchor']):
        return 'solana'
    if any(x in path_l for x in ['move', 'aptos', 'sui']):
        return 'move'
    if any(x in path_l for x in ['ton', 'tolk']):
        return 'ton'
    if any(x in path_l for x in ['starknet', 'cairo']):
        return 'starknet'
    if any(x in path_l for x in ['eos']):
        return 'eos'
    if any(x in text_l for x in ['solana', 'anchor program', 'declare_id!']):
        return 'solana'
    if any(x in text_l for x in ['module ', 'aptos', 'sui::', 'move::']):
        return 'move'
    return 'evm'

def extract_checklist_card(path, rel_path):
    """Extract a single checklist file into a card."""
    text = open(path, encoding='utf-8', errors='replace').read()
    lines = text.split('\n')

    # Extract header title (first # heading)
    title = ''
    for l in lines:
        if l.startswith('# '):
            title = l[2:].strip()
            break
    if not title:
        title = os.path.basename(path).replace('.md', '')

    # Extract Check ID
    check_id = ''
    m = re.search(r'\*\*Check ID[:\s]*\**\s*(\d+|[A-Z]{2,}[-\w]+)', text)
    if m:
        check_id = m.group(1)

    # Extract Category
    category = ''
    m = re.search(r'\*\*Category[:\s]*\**\s*(.+)', text)
    if m:
        category = m.group(1).strip()

    # Extract Description (## Description section)
    desc = ''
    m = re.search(r'##\s*Description\s*\n+(.*?)(?=\n##|\Z)', text, re.S)
    if m:
        desc = m.group(1).strip()

    # Extract Remediation
    rem = ''
    m = re.search(r'##\s*Remediation\s*\n+(.*?)(?=\n##|\Z)', text, re.S)
    if m:
        rem = m.group(1).strip()

    # Extract Referenced Findings (if any)
    refs = ''
    m = re.search(r'##\s*Referenced Findings.*?\n+(.*?)(?=\n##|\Z)', text, re.S)
    if m:
        refs = m.group(1).strip()

    # Determine kind
    kind = 'check'

    # Generate card ID
    card_id = f"check:{check_id or os.path.basename(path)}"

    return {
        'id': card_id,
        'kind': kind,
        'title': title,
        'runtimes': 'evm',  # checklist is mostly EVM (SOL- prefix)
        'tags': '',
        'check_id': check_id,
        'category_code': category or os.path.basename(path).replace('.md', ''),
        'preconditions': '',
        'mechanism': desc,
        'invariant': '',
        'attack_sequence': '',
        'mitigation': rem,
        'verification': '',
        'source_path': rel_path,
        'content': text[:2000],  # store first 2000 chars for drill-down
        'extraction_status': 'full' if desc else 'partial',
    }

def extract_knowledge_card(path, rel_path):
    """Extract a knowledge file into one or more mechanism cards."""
    text = open(path, encoding='utf-8', errors='replace').read()
    runtime = detect_runtime(text, rel_path)
    cards = []

    # Split by ## headings (each section = potential card)
    sections = re.split(r'\n(?=#{1,3}\s)', text)

    for section in sections:
        if len(section.strip()) < 100:
            continue

        # Extract section heading as title
        m = re.match(r'(#{1,3})\s+(.+)', section)
        if m:
            title = m.group(2).strip()
            level = len(m.group(1))
        else:
            title = os.path.basename(path).replace('.md', '')
            level = 1

        # Only make cards for ## level (section-level, not full document)
        if level > 3:
            continue

        # Detect if this section describes a vulnerability/mechanism
        content_lower = section.lower()
        is_vuln = any(x in content_lower for x in [
            'vulnerability', 'attack', 'exploit', 'manipulation', 'reentrancy',
            'overflow', 'underflow', 'front-run', 'flash loan', 'oracle',
            'access control', 'privilege', 'malicious', 'drain', 'steal',
            'bug', 'issue', 'risk', 'threat', 'bypass', 'insecure',
            'misconfiguration', 'invariant', 'pitfall', 'common error',
        ])

        if not is_vuln and level == 1:
            # Top-level doc sections that aren't vulnerability-related
            # Still create a card but mark as methodology
            kind = 'methodology'
        elif is_vuln:
            kind = 'mechanism'
        else:
            kind = 'methodology'

        # Extract mechanism description (first 500 chars of section body)
        body = re.sub(r'^#{1,3}\s+.+\n', '', section).strip()
        mechanism = body[:500]

        # Try to extract code blocks
        code_blocks = re.findall(r'```(?:solidity|rust|move|python|javascript|go)?\n(.*?)```', section, re.S)
        attack_seq = '\n---\n'.join(code_blocks[:2]) if code_blocks else ''

        # Try to extract mitigation
        mitigation = ''
        m2 = re.search(r'(?:mitigat|defens|fix|solution|recommend|prevent)s?\w*\s*:?\s*\n+(.*?)(?=\n\n|\Z)', section, re.S | re.I)
        if m2:
            mitigation = m2.group(1).strip()[:300]

        # Detect tags from content
        tags = []
        tag_map = {
            'reentrancy': 'Reentrancy', 'front-run': 'Front-Running', 'frontrun': 'Front-Running',
            'oracle': 'Oracle Manipulation', 'flash loan': 'Flash Loan', 'flashloan': 'Flash Loan',
            'access control': 'Access Control', 'privilege': 'Access Control',
            'overflow': 'Integer Overflow', 'underflow': 'Integer Overflow',
            'precision': 'Precision Loss', 'rounding': 'Precision Loss',
            'dos': 'Denial of Service', 'denial of service': 'Denial of Service',
            'signature': 'Signature Verification', 'replay': 'Signature Verification',
            'liquidation': 'Liquidation', 'slippage': 'Slippage',
            'governance': 'Governance', 'centralization': 'Centralization',
            'proxy': 'Proxy / Upgrade', 'upgrade': 'Proxy / Upgrade',
            'delegatecall': 'Proxy / Upgrade', 'selfdestruct': 'Selfdestruct',
        }
        for kw, tag in tag_map.items():
            if kw in content_lower and tag not in tags:
                tags.append(tag)

        card_id = f"mech:{runtime}:{hashlib.sha256((rel_path + title).encode()).hexdigest()[:12]}"

        cards.append({
            'id': card_id,
            'kind': kind,
            'title': title[:200],
            'runtimes': runtime,
            'tags': ','.join(tags),
            'check_id': '',
            'category_code': '',
            'preconditions': '',
            'mechanism': mechanism,
            'invariant': '',
            'attack_sequence': attack_seq[:500],
            'mitigation': mitigation,
            'verification': '',
            'source_path': rel_path,
            'content': section[:2000],
            'extraction_status': 'full' if mechanism else 'partial',
        })

    # If no cards from sections, create one card from the whole file
    if not cards:
        card_id = f"doc:{runtime}:{hashlib.sha256(rel_path.encode()).hexdigest()[:12]}"
        cards.append({
            'id': card_id,
            'kind': 'methodology',
            'title': os.path.basename(path).replace('.md', '')[:200],
            'runtimes': runtime,
            'tags': '',
            'check_id': '',
            'category_code': '',
            'preconditions': '',
            'mechanism': text[:500],
            'invariant': '',
            'attack_sequence': '',
            'mitigation': '',
            'verification': '',
            'source_path': rel_path,
            'content': text[:2000],
            'extraction_status': 'partial',
        })

    return cards

def main():
    os.makedirs(AUDIT, exist_ok=True)

    # Create cards.db
    if os.path.exists(CARDS_DB):
        os.remove(CARDS_DB)
    db = sqlite3.connect(CARDS_DB)
    db.executescript(SCHEMA)

    coverage = {}
    total_cards = 0

    # ── Process checklist/ ──
    print("=== Processing checklist/ ===")
    for path in sorted(glob.glob(os.path.join(DATA, 'checklist', '**', '*.md'), recursive=True)):
        rel = os.path.relpath(path, DATA)
        try:
            card = extract_checklist_card(path, rel)
            card['source_hash'] = sha256_file(path)
            db.execute("""INSERT OR REPLACE INTO cards
                (id,kind,title,runtimes,tags,check_id,category_code,
                 preconditions,mechanism,invariant,attack_sequence,
                 mitigation,verification,source_path,source_hash,extraction_status,content)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (card['id'],card['kind'],card['title'],card['runtimes'],
                 card['tags'],card['check_id'],card['category_code'],
                 card['preconditions'],card['mechanism'],card['invariant'],
                 card['attack_sequence'],card['mitigation'],card['verification'],
                 card['source_path'],card['source_hash'],card['extraction_status'],
                 card['content']))
            coverage[rel] = {'status': 'extracted', 'cards': 1}
            total_cards += 1
        except Exception as e:
            coverage[rel] = {'status': 'extraction_failed', 'error': str(e)}
        if total_cards % 50 == 0:
            print(f"  ... {total_cards} cards")

    # ── Process knowledge/ (non-standards) ──
    print("=== Processing knowledge/ (non-standards) ===")
    for path in sorted(glob.glob(os.path.join(DATA, 'knowledge', '**', '*'), recursive=True)):
        if os.path.isdir(path):
            continue
        if '/standards/' in path:
            coverage[os.path.relpath(path, DATA)] = {'status': 'skipped'}
            continue
        rel = os.path.relpath(path, DATA)
        try:
            cards = extract_knowledge_card(path, rel)
            src_hash = sha256_file(path)
            n = 0
            for card in cards:
                card['source_hash'] = src_hash
                db.execute("""INSERT OR REPLACE INTO cards
                    (id,kind,title,runtimes,tags,check_id,category_code,
                     preconditions,mechanism,invariant,attack_sequence,
                     mitigation,verification,source_path,source_hash,extraction_status,content)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (card['id'],card['kind'],card['title'],card['runtimes'],
                     card['tags'],card['check_id'],card['category_code'],
                     card['preconditions'],card['mechanism'],card['invariant'],
                     card['attack_sequence'],card['mitigation'],card['verification'],
                     card['source_path'],card['source_hash'],card['extraction_status'],
                     card['content']))
                n += 1
            coverage[rel] = {'status': 'extracted', 'cards': n}
            total_cards += n
        except Exception as e:
            coverage[rel] = {'status': 'extraction_failed', 'error': str(e)}
        if total_cards % 200 == 0:
            print(f"  ... {total_cards} cards")

    # ── Build FTS index ──
    print("=== Building FTS index ===")
    db.execute("INSERT INTO cards_fts(rowid, title, mechanism, invariant, attack_sequence, mitigation, preconditions) SELECT rowid, title, mechanism, invariant, attack_sequence, mitigation, preconditions FROM cards")
    db.commit()

    # ── Write coverage.json ──
    extracted = sum(1 for v in coverage.values() if v.get('status') == 'extracted')
    failed = sum(1 for v in coverage.values() if v.get('status') == 'extraction_failed')
    skipped = sum(1 for v in coverage.values() if v.get('status') == 'skipped')
    cov = {
        'generated_at': datetime.utcnow().isoformat() + 'Z',
        'total_cards': total_cards,
        'total_sources': len(coverage),
        'extracted': extracted,
        'failed': failed,
        'skipped': skipped,
        'sources': coverage,
    }
    with open(COVERAGE, 'w') as f:
        json.dump(cov, f, indent=2, ensure_ascii=False)

    # BUG FIX: also write to coverage table in cards.db
    db.execute("DELETE FROM coverage")
    for source_path, info in coverage.items():
        db.execute("INSERT OR REPLACE INTO coverage (source_path, status, cards_emitted, error) VALUES (?, ?, ?, ?)",
                    (source_path, info.get('status', 'unknown'), info.get('cards', 0), info.get('error', '')))
    db.commit()

    # ── Summary ──
    print(f"\n=== DONE ===")
    print(f"Total cards: {total_cards}")
    print(f"Sources: {len(coverage)} (extracted:{extracted} failed:{failed} skipped:{skipped})")
    by_kind = db.execute("SELECT kind, COUNT(*) FROM cards GROUP BY kind ORDER BY 2 DESC").fetchall()
    print(f"By kind: {dict(by_kind)}")
    by_runtime = db.execute("SELECT runtimes, COUNT(*) FROM cards GROUP BY runtimes ORDER BY 2 DESC").fetchall()
    print(f"By runtime: {dict(by_runtime)}")
    db.close()

if __name__ == '__main__':
    main()
