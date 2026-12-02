#!/usr/bin/env python3
"""Add Solodit-style filter facets to solodit.db, working across BOTH sources.

The upstream xlsx export only carries 19 columns, so `languages` and
`protocol_category` were never captured. We rebuild them here:

  languages         - parsed from fenced code blocks (```solidity ...) in content,
                      so it works for Solodit, Immunefi and any future repo.
  protocol_category - taken when a finding's tags intersect Solodit's 33 known
                      protocol categories.
  tags / finders    - normalised into junction tables so they are filterable.
"""
import re
import sqlite3
from pathlib import Path

DB = Path("solodit.db")

LANGS = {
    "solidity": "Solidity", "sol": "Solidity", "vyper": "Vyper", "yul": "Yul",
    "huff": "Huff", "rust": "Rust", "rs": "Rust", "cairo": "Cairo", "cairo1": "Cairo",
    "move": "Move", "typescript": "TypeScript", "ts": "TypeScript",
    "javascript": "JavaScript", "js": "JavaScript", "python": "Python", "py": "Python",
    "go": "Go", "golang": "Go", "circom": "Circom", "circom2": "Circom",
    "cosmos": "Cosmos", "cosmwasm": "Cosmos", "dart": "Dart", "func": "FunC",
    "noir": "Noir", "sway": "Sway", "tact": "Tact",
}
FENCE = re.compile(r"```([A-Za-z0-9+#_-]*)")

CATEGORIES = [
    "Algo-Stables", "Bridge", "CDP", "Cross Chain", "Decentralized Stablecoin",
    "Derivatives", "Dexes", "Farm", "Gaming", "Indexes", "Insurance", "Launchpad",
    "Lending", "Leveraged Farming", "Liquid Staking", "Liquidity manager",
    "NFT Lending", "NFT Marketplace", "Options", "Options Vault", "Oracle",
    "Payments", "Prediction Market", "Privacy", "RWA", "RWA Lending",
    "Reserve Currency", "Services", "SoFi", "Staking Pool", "Synthetics",
    "Uncollateralized Lending", "Yield", "Yield Aggregator",
]
LOOK = {c.lower(): c for c in CATEGORIES}


def detect_languages(content):
    found = set()
    for m in FENCE.finditer(content or ""):
        k = m.group(1).strip().lower()
        if k in LANGS:
            found.add(LANGS[k])
    if not found:
        b = content or ""
        if "pragma solidity" in b or ("contract " in b and "function " in b) or "msg.sender" in b:
            found.add("Solidity")
    return sorted(found)


def detect_category(tags, proto):
    for p in (tags or "").split(","):
        h = LOOK.get(p.strip().lower())
        if h:
            return h
    return LOOK.get((proto or "").strip().lower(), "")


def main():
    conn = sqlite3.connect(DB)
    conn.executescript("""
        ALTER TABLE findings ADD COLUMN languages TEXT DEFAULT '';
        ALTER TABLE findings ADD COLUMN protocol_category TEXT DEFAULT '';
        CREATE TABLE IF NOT EXISTS tags      (id INTEGER PRIMARY KEY, name TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS languages (id INTEGER PRIMARY KEY, name TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS finders   (id INTEGER PRIMARY KEY, name TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS finding_tags      (finding_id INTEGER, tag_id INTEGER,      PRIMARY KEY(finding_id,tag_id));
        CREATE TABLE IF NOT EXISTS finding_languages (finding_id INTEGER, language_id INTEGER, PRIMARY KEY(finding_id,language_id));
        CREATE TABLE IF NOT EXISTS finding_finders   (finding_id INTEGER, finder_id INTEGER,   PRIMARY KEY(finding_id,finder_id));
    """)
    cur = conn.cursor()

    def ensure(t, n):
        cur.execute(f"INSERT INTO {t}(name) VALUES (?) ON CONFLICT(name) DO NOTHING", (n,))
        cur.execute(f"SELECT id FROM {t} WHERE name=?", (n,))
        return cur.fetchone()[0]

    rows = cur.execute("SELECT id,tags,content,protocol_name,finders FROM findings").fetchall()
    L, T, F = [], [], []
    wl = wc = 0
    for fid, tags, content, proto, finders in rows:
        ls = detect_languages(content)
        c = detect_category(tags, proto)
        cur.execute("UPDATE findings SET languages=?, protocol_category=? WHERE id=?",
                    (",".join(ls), c, fid))
        if ls:
            wl += 1
            L += [(fid, x) for x in ls]
        if c:
            wc += 1
        T += [(fid, x.strip()) for x in (tags or "").split(",") if x.strip()]
        F += [(fid, x.strip()) for x in (finders or "").split(",") if x.strip()]

    def junction(tbl, pairs):
        ids = {}
        for _, n in pairs:
            if n not in ids:
                ids[n] = ensure(tbl, n)
        return [(f, ids[n]) for f, n in pairs]

    cur.executemany("INSERT OR IGNORE INTO finding_tags(finding_id,tag_id) VALUES (?,?)",
                    junction("tags", T))
    cur.executemany("INSERT OR IGNORE INTO finding_languages(finding_id,language_id) VALUES (?,?)",
                    junction("languages", L))
    cur.executemany("INSERT OR IGNORE INTO finding_finders(finding_id,finder_id) VALUES (?,?)",
                    junction("finders", F))

    for i in ("CREATE INDEX IF NOT EXISTS idx_lang_col ON findings(languages)",
              "CREATE INDEX IF NOT EXISTS idx_cat_col ON findings(protocol_category)",
              "CREATE INDEX IF NOT EXISTS idx_ft_tag ON finding_tags(tag_id)",
              "CREATE INDEX IF NOT EXISTS idx_ft_lang ON finding_languages(language_id)",
              "CREATE INDEX IF NOT EXISTS idx_ft_finder ON finding_finders(finder_id)"):
        conn.execute(i)
    conn.execute("ANALYZE")
    conn.commit()

    tot = cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    print(f"findings: {tot:,}")
    print(f"  with languages        : {wl:,} ({wl*100//tot}%)")
    print(f"  with protocol_category: {wc:,} ({wc*100//tot}%)")
    print(f"  distinct tags / finders: "
          f"{cur.execute('SELECT COUNT(*) FROM tags').fetchone()[0]:,} / "
          f"{cur.execute('SELECT COUNT(*) FROM finders').fetchone()[0]:,}")

    print("\n=== COVERAGE PER SOURCE ===")
    for src in ("solodit", "immunefi"):
        n, l, c = cur.execute(
            "SELECT COUNT(*), SUM(languages<>''), SUM(protocol_category<>'') "
            "FROM findings WHERE source=?", (src,)).fetchone()
        print(f"  {src:10s} n={n:>6,}  lang={l or 0:>6,}  cat={c or 0:>6,}")

    print("\n=== TOP LANGUAGES (cross-source) ===")
    for n, c in cur.execute(
            "SELECT l.name, COUNT(*) c FROM finding_languages fl JOIN languages l ON l.id=fl.language_id "
            "GROUP BY 1 ORDER BY c DESC LIMIT 8"):
        print(f"  {c:>6,}  {n}")

    print("\n=== TOP CATEGORIES ===")
    for n, c in cur.execute(
            "SELECT protocol_category, COUNT(*) c FROM findings WHERE protocol_category<>'' "
            "GROUP BY 1 ORDER BY c DESC LIMIT 8"):
        print(f"  {c:>6,}  {n}")

    print("\n=== FILTER SAMA, DUA SUMBER ===")
    for q in ("Reentrancy", "Flash Loan", "Oracle", "Access Control"):
        s, i = cur.execute(
            "SELECT SUM(f.source='solodit'), SUM(f.source='immunefi') FROM findings f "
            "JOIN finding_tags ft ON ft.finding_id=f.id JOIN tags t ON t.id=ft.tag_id "
            "WHERE t.name=?", (q,)).fetchone()
        print(f"  '{q}': solodit={s or 0:,}  immunefi={i or 0:,}")

    print("\n=== FTS + FILTER ===")
    n = cur.execute(
        "SELECT COUNT(*) FROM findings_fts JOIN findings f ON f.id=findings_fts.rowid "
        "WHERE findings_fts MATCH 'reentrancy' AND f.impact='CRITICAL'").fetchone()[0]
    print(f"  MATCH 'reentrancy' AND impact=CRITICAL -> {n:,}")

    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
