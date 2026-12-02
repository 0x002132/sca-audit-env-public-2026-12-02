#!/usr/bin/env python3
"""Link findings to the standards they violate or depend on.

The standards corpus is specification; the findings corpus is evidence. This
cross-references them by scanning every finding for explicit standard mentions
(ERC-20, EIP-712, BIP-39, ...), so a spec comes with the real bugs filed
against it instead of standing alone.

Output:  ai/STANDARDS_FINDINGS.md  +  standard_refs table in solodit.db
"""
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

DB = Path("solodit.db")
STD = Path("knowledge/standards")

# Which number formats actually appear in the standards corpus we downloaded
FAMILIES = {
    "EIP": r"\bEIP[-\s]?(\d{1,5})\b",
    "ERC": r"\bERC[-\s]?(\d{1,5})\b",
    "RIP": r"\bRIP[-\s]?(\d{1,5})\b",
    "BIP": r"\bBIP[-\s]?(\d{1,5})\b",
    "CIP": r"\bCIP[-\s]?(\d{1,5})\b",
    "TEP": r"\bTEP[-\s]?(\d{1,4})\b",
    "AIP": r"\bAIP[-\s]?(\d{1,4})\b",
    "NEP": r"\bNEP[-\s]?(\d{1,4})\b",
    "RFC": r"\bRFC[-\s]?(\d{1,4})\b",
}
COMPILED = {k: re.compile(v, re.I) for k, v in FAMILIES.items()}


def load_standards():
    """std_key -> (ecosystem, number, title, rel_path)"""
    out = {}
    for p in STD.rglob("*.md"):
        eco = p.parent.name
        m = re.match(r"([A-Za-z]+)-([A-Za-z]+)-(\d+)-(.+)\.md$", p.name)
        if not m:
            continue
        _eco, fam, num, slug = m.groups()
        fam = fam.upper()
        if fam not in COMPILED:
            continue
        head = p.read_text(encoding="utf-8", errors="replace")[:400]
        tm = re.search(r"^title:\s*(.+)$", head, re.M) or re.search(r"^#\s+(.+)$", head, re.M)
        title = tm.group(1).strip().strip('"') if tm else slug
        out[(fam, int(num))] = (eco, int(num), title, str(p.relative_to(STD)))
    return out


def main():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    cur.executescript("""
        DROP TABLE IF EXISTS standard_refs;
        CREATE TABLE standard_refs (
            family TEXT, number INTEGER, finding_id INTEGER,
            PRIMARY KEY(family, number, finding_id));
        CREATE INDEX ix_sref_std ON standard_refs(family, number);
        CREATE INDEX ix_sref_f ON standard_refs(finding_id);
    """)

    standards = load_standards()
    print(f"standards terindeks: {len(standards):,}")

    per_std = defaultdict(list)
    per_finding = Counter()
    rows = cur.execute("SELECT id, title, content, impact FROM findings").fetchall()
    scanned = 0
    batch = []
    for fid, title, content, impact in rows:
        scanned += 1
        hay = (title or "") + "\n" + (content or "")[:20000]
        found = set()
        for fam, rx in COMPILED.items():
            for m in rx.finditer(hay):
                key = (fam, int(m.group(1)))
                if key in standards:
                    found.add(key)
        for key in found:
            batch.append((key[0], key[1], fid))
            per_std[key].append(fid)
            per_finding[fid] += 1
        if len(batch) >= 50000:
            cur.executemany("INSERT OR IGNORE INTO standard_refs VALUES (?,?,?)", batch)
            batch.clear()
    if batch:
        cur.executemany("INSERT OR IGNORE INTO standard_refs VALUES (?,?,?)", batch)
    conn.commit()

    linked = len(per_finding)
    refs = cur.execute("SELECT COUNT(*) FROM standard_refs").fetchone()[0]
    print(f"temuan dianalisis      : {scanned:,}")
    print(f"temuan menyebut standar: {linked:,} ({linked*100//max(scanned,1)}%)")
    print(f"pasangan temuan-standar: {refs:,}")

    print("\n=== STANDAR PALING SERING DITUJU TEMUAN ===")
    for (fam, num), fids in sorted(per_std.items(), key=lambda x: -len(x[1]))[:18]:
        eco, _n, title, _rel = standards[(fam, num)]
        print(f"  {len(fids):>5}  {fam}-{num:<5} {title[:58]}")

    print("\n=== PER KELUARGA ===")
    famcount = Counter(f for (f, _n) in per_std)
    for fam, n in famcount.most_common():
        tot_refs = sum(len(v) for (f, _n), v in per_std.items() if f == fam)
        print(f"  {fam:5s} {n:>4} standar terpengaruh  {tot_refs:>6} rujukan temuan")

    lines = ["# Standards x Findings", "",
             "_Every standard we hold, with the real findings that mention it._", "",
             "| Std | Findings | Title |", "|---|---|---|"]
    for (fam, num), fids in sorted(per_std.items(), key=lambda x: -len(x[1]))[:120]:
        eco, _n, title, _rel = standards[(fam, num)]
        lines.append(f"| {fam}-{num} | {len(fids)} | {title[:80]} |")
    Path("ai").mkdir(exist_ok=True)
    Path("ai/STANDARDS_FINDINGS.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n-> ai/STANDARDS_FINDINGS.md ({len(per_std)} baris standar terpengaruh)")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
