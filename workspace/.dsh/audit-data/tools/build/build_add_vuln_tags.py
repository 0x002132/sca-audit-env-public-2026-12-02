#!/usr/bin/env python3
"""Derive vulnerability-class tags from finding CONTENT so the tag facet works for
every source (Solodit, Immunefi, and any future repo), not only Solodit's own tag
taxonomy, which Immunefi reports do not carry.

Single-pass: all patterns are merged into one alternation with named groups and the
haystack is scanned once per finding, which is ~100x faster than per-tag searches.
Heuristic by design and documented as such.
"""
import re
import sqlite3
from collections import Counter
from pathlib import Path

DB = Path("solodit.db")

TAGS = {
    "Reentrancy": r"\bre-?entranc\w*",
    "Access Control": r"\baccess control\b|\bmissing (?:access|permission) check|\bunprotected (?:function|call|initializer)\b",
    "Centralization": r"\bcentraliz\w+|\bsingle (?:owner|admin|signer)\b|\bprivileged (?:role|account|user)s?\b",
    "Oracle Manipulation": r"\boracle (?:manipulation|manipulat\w+|attack|price)|\bstale price\b|\bprice manipulat\w+|\btwap\b",
    "Flash Loan": r"\bflash[- ]loan\b",
    "Front-Running": r"\bfront[- ]?runn\w+|\bsandwich attack\b|\bmev\b",
    "Integer Overflow": r"\binteger overflow\b|\boverflow/underflow\b|\bunderflow\b",
    "Precision Loss": r"\bprecision loss\b|\bdivision before multiplication\b|\bround(?:ing|ed)\b",
    "Denial of Service": r"\bdenial[- ]of[- ]service\b|\bdos\b|\bgrief(?:ing)?\b|\bunbounded loop\b",
    "Unchecked Return Value": r"\bunchecked (?:return|call)\b|\bfails? to check (?:the )?return\b|\bignores? the return value\b",
    "Signature Verification": r"\becrecover\b|\bsignature (?:malleability|verification|validity)\b|\bmissing (?:signature|nonce) (?:check|validation)\b",
    "Initialization": r"\buninitialized (?:storage pointer|proxy|implementation)\b|\binitializ\w+ (?:not|missing|double)|\binitializer modifier\b",
    "Proxy / Upgrade": r"\bdelegatecall\b|\bproxy (?:slot|collision|upgrade)\b|\bstorage collision\b|\buups\b|\btransparent proxy\b",
    "Selfdestruct": r"\bselfdestruct\b|\bself-?destruct\b",
    "Slippage": r"\bslippage\b|\bmin(?:imum)?out\b",
    "First Depositor": r"\bfirst depositor\b|\bshare inflation\b|\bdonation attack\b",
    "Liquidation": r"\bliquidat\w+|\bhealth factor\b",
    "Governance": r"\bgovernance\b|\bvoting power\b|\bquorum\b|\btimelock\b",
    "Fee Manipulation": r"\bfee (?:manipulation|accounting|transfer)|\bprotocol fee\b",
    "Cross Chain": r"\bcross[- ]chain\b|\bbridge (?:message|attack|vulnerability)|\blayerzero\b|\bwormhole\b",
    "Replay Attack": r"\breplay attack\b|\bnonce (?:reuse|replay)\b",
    "Race Condition": r"\brace condition\b|\btoctou\b",
    "Storage Collision": r"\bstorage collision\b|\bstorage gap\b",
    "Hardcoded Address": r"\bhard-?coded\b",
    "Missing Check": r"\bmissing (?:check|validation|verification)\b|\bfails? to (?:validate|check|verify)\b",
    "Wrong Math": r"\bwrong (?:math|calculation|formula)|\bincorrect (?:calculation|math)\b",
    "Type Casting": r"\btype casting\b|\btruncation\b|\bnarrowing conversion\b",
    "Weird ERC20": r"\bweird erc20\b|\bfee[- ]on[- ]transfer\b|\bnon-?standard (?:erc20|token)\b",
    "Event / Logging": r"\bmissing event\b|\bnot emit(?:ting|s)?\b|\bincorrect event\b",
}

# Numbered alternatives (not named groups): Python 3.12+ rejects group names that
# are not strict identifiers, and several tag names sanitise badly.
ORDER = list(TAGS.keys())
COMBINED = re.compile("|".join(f"({p})" for p in TAGS.values()), re.I)


def main():
    conn = sqlite3.connect(DB)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS vuln_tags (id INTEGER PRIMARY KEY, name TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS finding_vuln_tags (
            finding_id INTEGER, vuln_tag_id INTEGER, PRIMARY KEY(finding_id,vuln_tag_id));
    """)
    cur = conn.cursor()

    def ensure(name):
        cur.execute("INSERT INTO vuln_tags(name) VALUES (?) ON CONFLICT(name) DO NOTHING", (name,))
        cur.execute("SELECT id FROM vuln_tags WHERE name=?", (name,))
        return cur.fetchone()[0]

    # TAGS maps name -> pattern, so iterate KEYS. (Values are regexes.)
    cur.execute("DELETE FROM finding_vuln_tags")
    cur.execute("DELETE FROM vuln_tags")
    ids = {name: ensure(name) for name in TAGS}

    pairs, per_src, per_tag = [], Counter(), Counter()
    buf = []

    for fid, src, hay in cur.execute(
            "SELECT id, source, lower(coalesce(title,'')||' '||coalesce(summary,'')||' '||coalesce(content,'')) "
            "FROM findings"):
        found = {ORDER[m.lastindex - 1] for m in COMBINED.finditer(hay)}
        for t in found:
            buf.append((fid, ids[t]))
            per_src[(t, src)] += 1
            per_tag[t] += 1
        if len(buf) >= 20000:
            cur.executemany(
                "INSERT OR IGNORE INTO finding_vuln_tags(finding_id,vuln_tag_id) VALUES (?,?)", buf)
            buf.clear()

    if buf:
        cur.executemany(
            "INSERT OR IGNORE INTO finding_vuln_tags(finding_id,vuln_tag_id) VALUES (?,?)", buf)

    conn.execute("CREATE INDEX IF NOT EXISTS idx_fvt_tag ON finding_vuln_tags(vuln_tag_id)")
    conn.execute("ANALYZE")
    conn.commit()

    total = cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    tagged = cur.execute("SELECT COUNT(DISTINCT finding_id) FROM finding_vuln_tags").fetchone()[0]
    print(f"findings: {total:,}   tagged: {tagged:,} ({tagged*100//total}%)")

    print("\n=== TOP VULN TAGS (cross-source) ===")
    for name, n in per_tag.most_common(12):
        print(f"  {n:>6,}  {name:22s} solodit={per_src[(name,'solodit')]:>6,}  immunefi={per_src[(name,'immunefi')]:>5,}")

    print("\n=== FILTER LINTAS SUMBER ===")
    q = """SELECT f.impact, COUNT(*) FROM findings f
           JOIN finding_vuln_tags vt ON vt.finding_id=f.id
           JOIN vuln_tags t ON t.id=vt.vuln_tag_id
           WHERE t.name=? AND f.impact IN ('CRITICAL','HIGH') GROUP BY 1 ORDER BY f.impact_rank"""
    for name in ("Reentrancy", "Access Control", "Oracle Manipulation", "Centralization"):
        rs = cur.execute(q, (name,)).fetchall()
        print(f"  {name:20s} " + ("  ".join(f"{s}={n:,}" for s, n in rs) or "(none)"))

    print("\n=== IMMUNEFI CRITICAL, TERFILTER TAG ===")
    for name, n in cur.execute("""
        SELECT t.name, COUNT(*) FROM findings f
        JOIN finding_vuln_tags vt ON vt.finding_id=f.id
        JOIN vuln_tags t ON t.id=vt.vuln_tag_id
        WHERE f.source='immunefi' AND f.impact='CRITICAL'
        GROUP BY 1 ORDER BY 2 DESC LIMIT 6"""):
        print(f"  {n:>4,}  {name}")

    print("\n=== CONTOH QUERY PENGGUNA ===")
    print("""  SELECT f.id, f.source, f.impact, f.title
  FROM findings f
  JOIN finding_vuln_tags vt ON vt.finding_id=f.id
  JOIN vuln_tags t ON t.id=vt.vuln_tag_id
  WHERE t.name='Reentrancy' AND f.impact='CRITICAL';""")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
