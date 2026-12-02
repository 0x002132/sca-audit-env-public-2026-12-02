#!/usr/bin/env python3
"""Merge Solodit + Immunefi into one de-duplicated findings corpus.

Produces:
  * solodit.db          - SQLite + FTS5, one row per finding, with source column
  * solodit/<SEV>/<tag>/<id>-<slug>.md

Dedupe is two-stage and reported explicitly:
  1. intra-source  - Solodit by native id, Immunefi by slug (both already unique)
  2. cross-source  - fingerprint of normalised title + normalised protocol; when a
                     finding appears in both corpora the richer record wins.
"""
import hashlib
import json
import re
import shutil
import sqlite3
import sys
from pathlib import Path

SOL_JSONL = Path("_raw/findings.jsonl")
TOPUP = Path("_raw/topup.jsonl")
IMM_JSONL = Path("_raw/immunefi.jsonl")
DB = Path("solodit.db")
TREE = Path("solodit")

# CRITICAL first, then descending severity; GAS/INSIGHT last.
RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "GAS": 4, "INSIGHT": 5}
BAD_FS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
WS = re.compile(r"\s+")


def safe_name(text: str, fallback: str) -> str:
    text = BAD_FS.sub("_", (text or "").strip())
    text = WS.sub("-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-._ ")
    return (text or fallback)[:180]


def first_tag(tags: str) -> str:
    first = (tags or "").split(",")[0].strip()
    return safe_name(first, "untagged") if first else "untagged"


def fingerprint(title: str, protocol: str) -> str:
    """Stable identity across corpora: normalised title + protocol."""
    norm = lambda s: WS.sub(" ", re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())).strip()
    key = norm(title) + "|" + norm(protocol)
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def richness(rec: dict) -> int:
    """Prefer the record with more substance when two corpora collide."""
    return (
        len(rec.get("content") or "") +
        len(rec.get("tags") or "") * 4 +
        len(rec.get("finders") or "") * 4 +
        (40 if rec.get("report_date") else 0) +
        (40 if rec.get("pdf_link") else 0)
    )


def read_jsonl(path: Path):
    if not path.exists():
        return
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def collect() -> tuple[list[dict], dict]:
    by_fp: dict[str, dict] = {}
    intra_dupe = 0
    cross_dupe = 0
    seen_native: set[str] = set()

    def offer(rec: dict):
        nonlocal intra_dupe, cross_dupe
        native = f'{rec["source"]}:{rec["native_id"]}'
        if native in seen_native:
            intra_dupe += 1
            return
        seen_native.add(native)
        fp = rec["dedupe_key"]
        prev = by_fp.get(fp)
        if prev is None:
            by_fp[fp] = rec
            return
        if prev["source"] != rec["source"]:
            cross_dupe += 1
        else:
            intra_dupe += 1
        if richness(rec) > richness(prev):
            by_fp[fp] = rec

    for r in read_jsonl(SOL_JSONL):
        impact = (r.get("impact") or "UNKNOWN").upper()
        offer({
            "source": "solodit", "native_id": r["id"], "slug": r.get("slug", ""),
            "title": r.get("title", ""), "impact": impact,
            "firm_name": r.get("firm_name", ""), "protocol_name": r.get("protocol_name", ""),
            "content": r.get("content", ""), "summary": r.get("summary", ""),
            "tags": r.get("tags", ""), "finders": r.get("finders", ""),
            "finders_count": r.get("finders_count", ""), "quality_score": r.get("quality_score", ""),
            "general_score": r.get("general_score", ""),
            "source_link": r.get("source_link", ""), "github_link": r.get("github_link", ""),
            "pdf_link": r.get("pdf_link", ""), "contest_link": r.get("contest_link", ""),
            "contest_prize_txt": r.get("contest_prize_txt", ""),
            "report_date": r.get("report_date", ""), "origin": r.get("origin", "solodit"),
            "dedupe_key": fingerprint(r.get("title", ""), r.get("protocol_name", "")),
        })

    for r in read_jsonl(TOPUP):
        impact = (r.get("impact") or "UNKNOWN").upper()
        offer({
            "source": "solodit", "native_id": r["id"], "slug": r.get("slug", ""),
            "title": r.get("title", ""), "impact": impact,
            "firm_name": r.get("firm_name", ""), "protocol_name": r.get("protocol_name", ""),
            "content": r.get("content", ""), "summary": r.get("summary", ""),
            "tags": r.get("tags", ""), "finders": r.get("finders", ""),
            "finders_count": r.get("finders_count", ""), "quality_score": r.get("quality_score", ""),
            "general_score": r.get("general_score", ""),
            "source_link": r.get("source_link", ""), "github_link": r.get("github_link", ""),
            "pdf_link": r.get("pdf_link", ""), "contest_link": r.get("contest_link", ""),
            "contest_prize_txt": r.get("contest_prize_txt", ""),
            "report_date": r.get("report_date", ""), "origin": r.get("origin", "solodit-topup"),
            "dedupe_key": fingerprint(r.get("title", ""), r.get("protocol_name", "")),
        })

    for r in read_jsonl(IMM_JSONL):
        if r.get("error"):
            continue
        offer({
            "source": "immunefi", "native_id": r.get("report_id") or r.get("slug"),
            "slug": r.get("slug", ""), "title": r.get("title", ""),
            "impact": (r.get("impact") or "UNKNOWN").upper(),
            "firm_name": "Immunefi", "protocol_name": r.get("program") or r.get("protocol", ""),
            "content": r.get("body") or r.get("content", ""), "summary": "",
            "tags": r.get("report_type", ""), "finders": r.get("submitted_by", ""),
            "finders_count": 1 if r.get("submitted_by") else "",
            "quality_score": "", "general_score": "",
            "source_link": r.get("url", ""), "github_link": r.get("target", ""),
            "pdf_link": "", "contest_link": r.get("url", ""), "contest_prize_txt": "",
            "report_date": r.get("submitted_on", ""), "origin": r.get("origin", "immunefi-gitbook"),
            "dedupe_key": fingerprint(r.get("title", ""), r.get("program") or r.get("protocol", "")),
        })

    stats = {"intra_source_dupes": intra_dupe, "cross_source_dupes": cross_dupe}
    return list(by_fp.values()), stats


def build_tree(rows: list[dict]) -> int:
    if TREE.exists():
        shutil.rmtree(TREE)
    TREE.mkdir(exist_ok=True)
    n = 0
    for r in rows:
        sev = r["impact"] if r["impact"] in RANK else "UNKNOWN"
        tag = first_tag(r["tags"])
        stem = f'{r["source"]}-{r["native_id"]}-{safe_name(r["slug"], "finding")}'
        folder = TREE / sev / tag
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{stem}.md"
        head = [
            f"# {r['title']}".strip(), "",
            f"- **Source:** {r['source']}",
            f"- **Native ID:** {r['native_id']}",
            f"- **Severity:** {r['impact']}",
            f"- **Protocol:** {r['protocol_name'] or '-'}",
            f"- **Audit firm:** {r['firm_name'] or '-'}",
            f"- **Report date:** {r['report_date'] or '-'}",
            f"- **Finders:** {r['finders'] or '-'}",
            f"- **Tags:** {r['tags'] or '-'}",
        ]
        if r["source_link"]:
            head.append(f"- **Link:** {r['source_link']}")
        if r["pdf_link"]:
            head.append(f"- **PDF:** {r['pdf_link']}")
        head += ["", "---", "", r["content"] or "", ""]
        path.write_text("\n".join(head), encoding="utf-8")
        r["md_path"] = str(path)
        n += 1
    return n


def build_db(rows: list[dict]) -> None:
    if DB.exists():
        DB.unlink()
    conn = sqlite3.connect(DB)
    conn.executescript("""
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA temp_store=MEMORY;
        CREATE TABLE findings (
            id INTEGER PRIMARY KEY, source TEXT, native_id TEXT, slug TEXT, title TEXT,
            impact TEXT, impact_rank INTEGER, firm_name TEXT, protocol_name TEXT,
            content TEXT, summary TEXT, tags TEXT, finders TEXT, finders_count TEXT,
            quality_score REAL, general_score REAL, source_link TEXT, github_link TEXT,
            pdf_link TEXT, contest_link TEXT, contest_prize_txt TEXT, report_date TEXT,
            origin TEXT, dedupe_key TEXT UNIQUE, md_path TEXT
        );
        CREATE INDEX idx_impact ON findings(impact);
        CREATE INDEX idx_source ON findings(source);
        CREATE INDEX idx_firm ON findings(firm_name);
        CREATE INDEX idx_proto ON findings(protocol_name);
        CREATE INDEX idx_date ON findings(report_date);
        CREATE INDEX idx_rank ON findings(impact_rank);
        CREATE VIRTUAL TABLE findings_fts USING fts5(
            title, content, tags, protocol_name, firm_name,
            content='findings', content_rowid='id', tokenize='porter unicode61');
    """)
    rows.sort(key=lambda r: (RANK.get(r["impact"], 9), r["source"], str(r["native_id"])))

    def f(v, cast=float):
        try:
            return cast(v)
        except (TypeError, ValueError):
            return None

    conn.executemany("""
        INSERT INTO findings (source,native_id,slug,title,impact,impact_rank,firm_name,
        protocol_name,content,summary,tags,finders,finders_count,quality_score,general_score,
        source_link,github_link,pdf_link,contest_link,contest_prize_txt,report_date,origin,
        dedupe_key,md_path) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, [(
        r["source"], str(r["native_id"]), r["slug"], r["title"], r["impact"],
        RANK.get(r["impact"], 9), r["firm_name"], r["protocol_name"], r["content"],
        r["summary"], r["tags"], r["finders"], r["finders_count"],
        f(r["quality_score"]), f(r["general_score"]), r["source_link"], r["github_link"],
        r["pdf_link"], r["contest_link"], r["contest_prize_txt"], r["report_date"],
        r["origin"], r["dedupe_key"], r.get("md_path", ""),
    ) for r in rows])

    conn.execute("""INSERT INTO findings_fts(rowid,title,content,tags,protocol_name,firm_name)
                    SELECT id,title,content,tags,protocol_name,firm_name FROM findings""")
    conn.execute("ANALYZE")
    conn.commit()
    conn.close()


def main() -> int:
    rows, stats = collect()
    print("=== DEDUPE ===")
    print(json.dumps(stats, indent=2))
    print(f"unique findings: {len(rows):,}")

    n = build_tree(rows)
    print(f"markdown files: {n:,}")

    build_db(rows)

    conn = sqlite3.connect(DB)
    print("\n=== SEVERITY x SOURCE ===")
    for sev, src, c in conn.execute(
        "SELECT impact, source, COUNT(*) FROM findings GROUP BY impact, source ORDER BY impact_rank, source"
    ):
        print(f"  {sev:9s} {src:10s} {c:>7,}")
    total = conn.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    print(f"  {'TOTAL':20s} {total:>7,}")

    dup = conn.execute("SELECT COUNT(*) FROM (SELECT dedupe_key FROM findings GROUP BY dedupe_key HAVING COUNT(*)>1)").fetchone()[0]
    print(f"\nduplicate dedupe_key groups (must be 0): {dup}")
    print("integrity:", conn.execute("PRAGMA integrity_check").fetchone()[0])
    conn.close()

    Path("manifest.json").write_text(json.dumps({
        "db": str(DB), "tree": str(TREE), "total": total,
        "by_source": dict(conn.execute("SELECT source, COUNT(*) FROM findings GROUP BY source")) if False else None,
        "dedupe": stats,
    }, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
