#!/usr/bin/env python3
"""Build solodit.db (SQLite + FTS5) and the per-severity folder tree from findings.jsonl.

Layout produced:
    solodit/<IMPACT>/<first-tag>/<id>-<slug>.md
Severity order on disk is GAS -> LOW -> MEDIUM -> HIGH (low-to-high as requested).
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

SRC = Path("_raw/findings.jsonl")
DB = Path("solodit.db")
ROOT = Path("solodit")

SEV_ORDER = {"GAS": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3}

BAD_FS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
MAX_PATH = 180


def safe_name(text: str, fallback: str) -> str:
    text = BAD_FS.sub("_", (text or "").strip())
    text = re.sub(r"\s+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-._ ")
    if not text:
        text = fallback
    return text[:MAX_PATH]


def first_tag(tags: str) -> str:
    if not tags:
        return "untagged"
    first = tags.split(",")[0].strip()
    return safe_name(first, "untagged") if first else "untagged"


def build_db(rows: list[dict]) -> None:
    if DB.exists():
        DB.unlink()
    conn = sqlite3.connect(DB)
    conn.executescript(
        """
        PRAGMA journal_mode = OFF;
        PRAGMA synchronous = OFF;
        PRAGMA temp_store = MEMORY;

        CREATE TABLE findings (
            id                INTEGER PRIMARY KEY,
            slug              TEXT,
            title             TEXT,
            impact            TEXT,
            impact_rank       INTEGER,
            quality_score     REAL,
            general_score     REAL,
            firm_name         TEXT,
            protocol_name     TEXT,
            content           TEXT,
            summary           TEXT,
            tags              TEXT,
            finders           TEXT,
            finders_count     INTEGER,
            source_link       TEXT,
            github_link       TEXT,
            pdf_link          TEXT,
            contest_link      TEXT,
            contest_prize_txt TEXT,
            report_date       TEXT,
            origin            TEXT,
            md_path           TEXT
        );

        CREATE INDEX idx_findings_impact ON findings(impact);
        CREATE INDEX idx_findings_firm   ON findings(firm_name);
        CREATE INDEX idx_findings_proto  ON findings(protocol_name);
        CREATE INDEX idx_findings_date   ON findings(report_date);
        CREATE INDEX idx_findings_rank   ON findings(impact_rank);

        CREATE VIRTUAL TABLE findings_fts USING fts5(
            title, content, tags, protocol_name, firm_name,
            content='findings', content_rowid='id',
            tokenize='porter unicode61'
        );
        """
    )

    insert = """
        INSERT INTO findings (
            id, slug, title, impact, impact_rank, quality_score, general_score,
            firm_name, protocol_name, content, summary, tags, finders, finders_count,
            source_link, github_link, pdf_link, contest_link, contest_prize_txt,
            report_date, origin, md_path
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """
    payload = []
    for r in rows:
        def num(v, cast=float):
            try:
                return cast(v)
            except (TypeError, ValueError):
                return None

        payload.append((
            r["id"], r["slug"], r["title"], r["impact"],
            SEV_ORDER.get(r["impact"], 9),
            num(r["quality_score"]), num(r["general_score"]),
            r["firm_name"], r["protocol_name"], r["content"], r["summary"],
            r["tags"], r["finders"], num(r["finders_count"], int),
            r["source_link"], r["github_link"], r["pdf_link"],
            r["contest_link"], r["contest_prize_txt"], r["report_date"],
            r["origin"], r["md_path"],
        ))
    conn.executemany(insert, payload)

    conn.execute(
        """
        INSERT INTO findings_fts(rowid, title, content, tags, protocol_name, firm_name)
        SELECT id, title, content, tags, protocol_name, firm_name FROM findings
        """
    )
    conn.commit()

    counts = conn.execute(
        "SELECT impact, COUNT(*) FROM findings GROUP BY impact ORDER BY impact_rank"
    ).fetchall()
    total = conn.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    conn.execute("ANALYZE")
    conn.commit()
    conn.close()
    return counts, total


def build_tree(rows: list[dict]) -> tuple[int, int]:
    ROOT.mkdir(exist_ok=True)
    written = 0
    skipped = 0
    for r in rows:
        sev = r["impact"] if r["impact"] in SEV_ORDER else "UNKNOWN"
        tag = first_tag(r["tags"])
        stem = f'{r["id"]}-{safe_name(r["slug"], "finding-" + str(r["id"]))}'
        folder = ROOT / sev / tag
        path = folder / f"{stem}.md"
        r["md_path"] = str(path)

        finders = ", ".join(x for x in (r["finders"] or "").split(",") if x.strip())
        header = [
            f"# {r['title']}".strip(),
            "",
            f"- **ID:** {r['id']}",
            f"- **Severity:** {r['impact']}",
            f"- **Protocol:** {r['protocol_name'] or '-'}",
            f"- **Audit firm:** {r['firm_name'] or '-'}",
            f"- **Report date:** {r['report_date'] or '-'}",
            f"- **Finders:** {finders or '-'}",
            f"- **Tags:** {r['tags'] or '-'}",
        ]
        if r["pdf_link"]:
            header.append(f"- **PDF:** {r['pdf_link']}")
        if r["source_link"]:
            header.append(f"- **Source:** {r['source_link']}")
        if r["github_link"]:
            header.append(f"- **GitHub:** {r['github_link']}")
        header += ["", "---", "", r["content"] or "", ""]

        try:
            folder.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(header), encoding="utf-8")
            written += 1
        except OSError:
            skipped += 1
    return written, skipped


def main() -> int:
    rows = []
    with SRC.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))

    print(f"loaded {len(rows)} findings")
    written, skipped = build_tree(rows)
    print(f"markdown files written: {written} (skipped {skipped})")

    counts, total = build_db(rows)
    print("solodit.db created")
    for impact, n in counts:
        print(f"  {impact:7s} {n:>6,}")
    print(f"  {'TOTAL':7s} {total:>6,}")

    manifest = {
        "source": str(SRC),
        "db": str(DB),
        "root": str(ROOT),
        "total": total,
        "md_written": written,
        "severity": {i: n for i, n in counts},
        "severity_order_on_disk": ["GAS", "LOW", "MEDIUM", "HIGH"],
    }
    Path("manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("manifest.json written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
