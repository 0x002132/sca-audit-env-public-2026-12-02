#!/usr/bin/env python3
"""Extract the Solodit Blockchain Security Audit Checklist into solodit.db.

The checklist is METHODOLOGY, not findings: it says what an auditor must check,
whereas findings say what actually went wrong. Mixing them into `findings` would
corrupt both, so they get their own tables.

  checklist_categories   14 top-level groups
  checklist_items        every node; is_leaf marks the 370 real checks
  checklist_links        bridge to vuln_tags so a check can be tied to real bugs

Source: checkListRouter.getCheckTree on solodit.cyfrin.io/checklist
(dumped to _raw/checklist.json by tools/checklist_dump.mjs).
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

RAW = Path("_raw/checklist.json")
DB = Path("solodit.db")
OUT = Path("checklist")

# checklist question text -> vuln_tags name, where the correspondence is direct
TAG_BRIDGE = {
    "reentrancy": "Reentrancy",
    "donation attack": "First Depositor",
    "front-running": "Front-Running",
    "front running": "Front-Running",
    "sandwich": "Front-Running",
    "grief": "Denial of Service",
    "denial of service": "Denial of Service",
    "dos": "Denial of Service",
    "oracle": "Oracle Manipulation",
    "price manipulation": "Oracle Manipulation",
    "replay": "Replay Attack",
    "signature": "Signature Verification",
    "ecrecover": "Signature Verification",
    "centralization": "Centralization",
    "delegatecall": "Proxy / Upgrade",
    "selfdestruct": "Selfdestruct",
    "initializer": "Initialization",
    "overflow": "Integer Overflow",
    "underflow": "Integer Overflow",
    "rounding": "Precision Loss",
    "precision": "Precision Loss",
    "liquidation": "Liquidation",
    "flash loan": "Flash Loan",
    "governance": "Governance",
    "quorum": "Governance",
    "timelock": "Governance",
    "cross-chain": "Cross Chain",
    "bridge": "Cross Chain",
    "slippage": "Slippage",
    "access control": "Access Control",
}


def bridge_tag(*parts):
    hay = " ".join(p or "" for p in parts).lower()
    for key, tag in TAG_BRIDGE.items():
        if key in hay:
            return tag
    return ""


def safe(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (s or "").strip())
    s = re.sub(r"\s+", "-", s)
    return re.sub(r"-{2,}", "-", s).strip("-._ ")[:120] or "untitled"


def walk(items, out, parent=None, depth=1):
    for n in items or []:
        out.append({
            "id": n.get("id"),
            "parent_id": n.get("parent_item_id") or (parent and parent.get("id")),
            "category_code": n.get("category") or "",
            "is_leaf": bool(n.get("is_leaf")),
            "depth": depth,
            "question": (n.get("question") or "").strip(),
            "description": (n.get("description") or "").strip(),
            "remediation": (n.get("remediation") or "").strip(),
            "references": (n.get("references") or "").strip(),
        })
        walk(n.get("other_checklists_checkitem"), out, n, depth + 1)


def main():
    if not RAW.exists():
        print(f"missing {RAW} - run tools/checklist_dump.mjs first")
        return 1
    tree = json.loads(RAW.read_text(encoding="utf-8"))["checkTreeItems"]

    nodes = []
    walk(tree, nodes)
    categories = [n for n in nodes if n["depth"] == 1]
    leaves = [n for n in nodes if n["is_leaf"]]

    conn = sqlite3.connect(DB)
    conn.executescript("""
        DROP TABLE IF EXISTS checklist_links;
        DROP TABLE IF EXISTS checklist_items;
        DROP TABLE IF EXISTS checklist_categories;
        CREATE TABLE checklist_categories (
            code TEXT PRIMARY KEY, title TEXT, description TEXT);
        CREATE TABLE checklist_items (
            id TEXT PRIMARY KEY, category_code TEXT, parent_id TEXT,
            depth INTEGER, is_leaf INTEGER, question TEXT, description TEXT,
            remediation TEXT, refs TEXT, tag_hint TEXT);
        CREATE INDEX ix_cl_leaf ON checklist_items(is_leaf);
        CREATE INDEX ix_cl_cat ON checklist_items(category_code);
        CREATE INDEX ix_cl_tag ON checklist_items(tag_hint);
        CREATE TABLE checklist_links (
            checklist_id TEXT, vuln_tag TEXT, PRIMARY KEY(checklist_id, vuln_tag));
    """)
    cur = conn.cursor()

    for n in categories:
        # top-level node: category is the human title, code derived from children
        cur.execute("INSERT OR REPLACE INTO checklist_categories VALUES (?,?,?)",
                    (n["category_code"], n["category_code"], n["description"]))

    tag_ids = {r[1]: r[0] for r in conn.execute("SELECT id, name FROM vuln_tags")}
    linked = 0
    for n in leaves:
        tag = bridge_tag(n["question"], n["description"], n["category_code"])
        n["tag_hint"] = tag
        cur.execute("INSERT OR REPLACE INTO checklist_items VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (str(n["id"]), n["category_code"], str(n["parent_id"] or ""),
                     n["depth"], 1 if n["is_leaf"] else 0, n["question"],
                     n["description"], n["remediation"], n["references"], tag))
        if tag and tag in tag_ids:
            cur.execute("INSERT OR IGNORE INTO checklist_links VALUES (?,?)",
                        (str(n["id"]), tag))
            linked += 1
    conn.commit()

    # ---- markdown export, kept OUT of solodit/ so it can never mix with findings
    if OUT.exists():
        import shutil
        shutil.rmtree(OUT)
    (OUT).mkdir(exist_ok=True)
    # map every item up to its top-level category title
    by_id = {n["id"]: n for n in nodes}
    def top(n):
        seen = set()
        while n and n.get("parent_id") and n["id"] not in seen:
            seen.add(n["id"])
            n = by_id.get(n["parent_id"])
        return (n or {}).get("category_code") or "General"
    written = 0
    for n in leaves:
        cat = safe(top(n))
        code = safe(n["category_code"]) or "item"
        d = OUT / cat
        d.mkdir(exist_ok=True)
        body = [
            f"# {n['category_code']} — {n['question']}".strip(), "",
            f"- **Category:** {top(n)}", f"- **Check ID:** {n['id']}",
        ]
        if n["tag_hint"]:
            body.append(f"- **Related vuln tag:** {n['tag_hint']}")
        body += ["", "## Description", n["description"] or "—", "",
                 "## Remediation", n["remediation"] or "—", "",
                 "## References", n["references"] or "—", ""]
        (d / f"{code}.md").write_text("\n".join(body), encoding="utf-8")
        written += 1

    tot = cur.execute("SELECT COUNT(*) FROM checklist_items").fetchone()[0]
    lf = cur.execute("SELECT COUNT(*) FROM checklist_items WHERE is_leaf=1").fetchone()[0]
    cats = cur.execute("SELECT COUNT(*) FROM checklist_categories").fetchone()[0]
    print(f"categories : {cats}")
    print(f"nodes      : {tot}")
    print(f"leaf checks: {lf}")
    print(f"linked to vuln_tags: {linked}")
    print(f"markdown written    : {written} -> checklist/")
    print("\n=== PER CATEGORY ===")
    for code, n in cur.execute(
            "SELECT category_code, COUNT(*) FROM checklist_items WHERE is_leaf=1 "
            "GROUP BY 1 ORDER BY 2 DESC"):
        print(f"  {n:>4}  {code}")
    print("\n=== LINKED CHECKS (checklist <-> temuan nyata) ===")
    for tag, n in cur.execute(
            "SELECT vuln_tag, COUNT(*) FROM checklist_links GROUP BY 1 ORDER BY 2 DESC LIMIT 10"):
        findings = conn.execute(
            "SELECT COUNT(*) FROM finding_vuln_tags WHERE vuln_tag_id=?",
            (tag_ids.get(tag),)).fetchone()[0]
        print(f"  {tag:22s} checks={n:>3}  real_findings={findings:,}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
