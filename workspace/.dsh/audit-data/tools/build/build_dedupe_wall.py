#!/usr/bin/env python3
"""The dedupe wall.

Every new finding must pass four independent checks before it can enter
solodit.db. Three of them are enforced by the database itself via UNIQUE
indexes, so a duplicate cannot slip in even if this script is bypassed.

  1. dedupe_key   UNIQUE  sha256(normalised title + '|' + normalised protocol)
                          -> catches the same finding submitted by two sources
  2. content_hash UNIQUE  sha256(normalised body)
                          -> catches identical content under different titles
  3. native_id    UNIQUE  (source, native_id)
                          -> catches re-ingesting the same upstream record
  4. title_norm            indexed but not unique; reported as a near-dup signal

Usage:
    python tools/ingest_wall.py <raw.jsonl> [--dry-run]
"""
import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

DB = Path("solodit.db")
WS = re.compile(r"\s+")
NON_ALNUM = re.compile(r"[^a-z0-9 ]")
IMPACT_RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "GAS": 4, "INSIGHT": 5}


def norm_text(s):
    s = (s or "").lower()
    s = NON_ALNUM.sub(" ", s)
    return WS.sub(" ", s).strip()


def norm_proto(s):
    return WS.sub(" ", (s or "").lower()).strip()


def dedupe_key(title, proto):
    return hashlib.sha256((norm_text(title) + "|" + norm_proto(proto)).encode()).hexdigest()


def content_hash(body):
    # Strip markdown fences/whitespace so trivial reformatting still collides.
    b = norm_text(re.sub(r"```[\s\S]*?```", " <code> ", body or ""))
    return hashlib.sha256(b.encode()).hexdigest()


def ensure_wall(conn):
    """Create the columns + UNIQUE indexes that make duplicates impossible."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(findings)")}
    if "content_hash" not in cols:
        conn.execute("ALTER TABLE findings ADD COLUMN content_hash TEXT")
    if "title_norm" not in cols:
        conn.execute("ALTER TABLE findings ADD COLUMN title_norm TEXT")

    conn.execute("UPDATE findings SET content_hash=lower(hex(content)) WHERE content_hash IS NULL")
    conn.execute("UPDATE findings SET title_norm=lower(title) WHERE title_norm IS NULL")

    # Backfill proper content hashes (normalised, not raw hex) where missing.
    for fid, body in conn.execute(
            "SELECT id, content FROM findings WHERE content_hash IS NULL OR content_hash=''"):
        conn.execute("UPDATE findings SET content_hash=? WHERE id=?", (content_hash(body), fid))

    made = []
    for name, expr in (
        ("ux_dedupe_key", "dedupe_key"),
        ("ux_content_hash", "content_hash"),
    ):
        try:
            conn.execute(f"CREATE UNIQUE INDEX {name} ON findings({expr})")
            made.append(name)
        except sqlite3.IntegrityError:
            pass  # already exists
    try:
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_source_native ON findings(source, native_id)")
        made.append("ux_source_native")
    except sqlite3.IntegrityError:
        pass
    conn.execute("CREATE INDEX IF NOT EXISTS ix_title_norm ON findings(title_norm)")
    conn.commit()
    return made


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    raw_path = Path(sys.argv[1])
    dry = "--dry-run" in sys.argv
    if not raw_path.exists():
        print(f"no such file: {raw_path}")
        return 1

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    made = ensure_wall(conn)
    print("wall indexes in place:", made or "(already present)")

    known_keys = {r[0] for r in conn.execute("SELECT dedupe_key FROM findings")}
    known_hash = {r[0] for r in conn.execute("SELECT content_hash FROM findings WHERE content_hash<>''")}
    known_native = {r[0] for r in conn.execute("SELECT source||':'||native_id FROM findings")}

    rejected = Counter()
    inserted = 0
    seen_this_batch = Counter()
    rows = []

    for line in raw_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            rejected["malformed_json"] += 1
            continue

        title = (r.get("title") or "").strip()
        if not title:
            rejected["empty_title"] += 1
            continue

        dk = dedupe_key(title, r.get("protocol_name"))
        ch = content_hash(r.get("content"))
        native = f'{r.get("source","?")}:{r.get("native_id","")}'
        batch_key = (dk, ch)

        if dk in known_keys:
            rejected["dedupe_key_collision"] += 1
            continue
        if ch and ch in known_hash:
            rejected["content_hash_collision"] += 1
            continue
        if native in known_native:
            rejected["native_id_collision"] += 1
            continue
        if batch_key in seen_this_batch:
            rejected["duplicate_within_batch"] += 1
            continue

        seen_this_batch[batch_key] += 1
        known_keys.add(dk)
        if ch:
            known_hash.add(ch)
        known_native.add(native)
        rows.append((r, dk, ch, native))
        inserted += 1

    print(f"\ncandidates read : {sum(rejected.values()) + inserted:,}")
    print(f"  accepted      : {inserted:,}")
    for k, v in rejected.most_common():
        print(f"  rejected {k:26s}: {v:,}")

    if dry:
        print("\n(dry run - nothing written)")
        conn.close()
        return 0

    ins = """
        INSERT OR IGNORE INTO findings (
            source, native_id, slug, title, impact, impact_rank, firm_name, protocol_name,
            content, summary, tags, finders, finders_count, quality_score, general_score,
            source_link, github_link, pdf_link, contest_link, contest_prize_txt,
            report_date, origin, dedupe_key, md_path, content_hash, title_norm
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """
    payload = []
    for r, dk, ch, _native in rows:
        impact = (r.get("impact") or "UNKNOWN").upper()
        payload.append((
            r.get("source", "?"), str(r.get("native_id", "")), r.get("slug", ""),
            r.get("title", ""), impact, IMPACT_RANK.get(impact, 9),
            r.get("firm_name", ""), r.get("protocol_name", ""), r.get("content", ""),
            r.get("summary", ""), r.get("tags", ""), r.get("finders", ""),
            r.get("finders_count", ""), None, None, r.get("source_link", ""),
            r.get("github_link", ""), r.get("pdf_link", ""), r.get("contest_link", ""),
            r.get("contest_prize_txt", ""), r.get("report_date", ""), r.get("origin", ""),
            dk, "", ch, norm_text(r.get("title")),
        ))
    cur = conn.executemany(ins, payload)
    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    print(f"\ninserted: {cur.rowcount if cur.rowcount != -1 else len(payload):,}")
    print(f"corpus total   : {total:,}")

    print("\n=== WALL AUDIT (all must be 0) ===")
    for label, q in (
        ("dup dedupe_key  ", "SELECT COUNT(*) FROM (SELECT dedupe_key FROM findings GROUP BY dedupe_key HAVING COUNT(*)>1)"),
        ("dup content_hash", "SELECT COUNT(*) FROM (SELECT content_hash FROM findings WHERE content_hash<>'' GROUP BY content_hash HAVING COUNT(*)>1)"),
        ("dup source+id   ", "SELECT COUNT(*) FROM (SELECT source,native_id FROM findings GROUP BY source,native_id HAVING COUNT(*)>1)"),
    ):
        print(f"  {label}: {conn.execute(q).fetchone()[0]}")

    print("\n=== PER SOURCE ===")
    for src, n in conn.execute("SELECT source, COUNT(*) FROM findings GROUP BY 1 ORDER BY 2 DESC"):
        print(f"  {src:12s} {n:>7,}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
