#!/usr/bin/env python3
"""Fix checklist reference classification and execute the real search URLs.

Correction: an earlier pass labelled 78 references as "unresolved searches".
That was wrong. Only 2 are Solodit search URLs; the other 76 are external
reading (blog.soliditylang.org, github.com, docs.chain.link, EIPs, SWC, ...),
which are references by design and should never be counted as failures.

  /issues/<slug>            -> resolve against our corpus by slug
  solodit.cyfrin.io/?...s=  -> execute the search (done by checklist_search.mjs)
  anything else             -> EXTERNAL reference, kept as a link on purpose
"""
import json
import re
import shutil
import sqlite3
import urllib.parse as up
from pathlib import Path

RAW = Path("_raw/checklist.json")
DB = Path("solodit.db")
OUT = Path("checklist")
URL_RE = re.compile(r"https?://[^\s\"'\\,\]]+")


def walk(items, out, depth=1):
    for n in items or []:
        out.append({
            "id": str(n.get("id")), "parent_id": str(n.get("parent_item_id") or ""),
            "code": (n.get("category") or "").strip(), "is_leaf": bool(n.get("is_leaf")),
            "depth": depth, "question": (n.get("question") or "").strip(),
            "description": (n.get("description") or "").strip(),
            "remediation": (n.get("remediation") or "").strip(),
            "references": (n.get("references") or "").strip(),
        })
        walk(n.get("other_checklists_checkitem"), out, depth + 1)


def extract_urls(field):
    if not field:
        return []
    try:
        v = json.loads(field)
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
        if isinstance(v, str):
            return [v.strip()] if v.strip() else []
    except json.JSONDecodeError:
        pass
    return [u.strip() for u in URL_RE.findall(field)]


def classify(url):
    if "/issues/" in url:
        return "solodit_finding"
    host = up.urlparse(url).netloc
    if host.endswith("solodit.cyfrin.io") or host.endswith("solodit.xyz"):
        q = up.parse_qs(up.urlparse(url).query)
        return "solodit_search" if q.get("s") else "solodit_other"
    return "external"


def main():
    nodes = []
    walk(json.loads(RAW.read_text(encoding="utf-8"))["checkTreeItems"], nodes)
    leaves = [n for n in nodes if n["is_leaf"]]

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    by_slug = {r["slug"]: dict(r) for r in cur.execute(
        "SELECT id, slug, title, impact, firm_name, protocol_name, content, report_date "
        "FROM findings") if r["slug"]}

    # search results fetched by checklist_search.mjs land here
    search_hits = {}
    sp = Path("_raw/checklist_search_hits.json")
    if sp.exists():
        search_hits = json.loads(sp.read_text(encoding="utf-8"))

    cur.executescript("""
        DROP TABLE IF EXISTS checklist_references;
        CREATE TABLE checklist_references (
            checklist_id TEXT, url TEXT, kind TEXT, slug TEXT, finding_id INTEGER,
            title TEXT, impact TEXT, protocol TEXT, resolved INTEGER,
            PRIMARY KEY(checklist_id, url));
        CREATE INDEX ix_clr_kind ON checklist_references(kind);
        CREATE INDEX ix_clr_fid ON checklist_references(finding_id);
    """)

    per_item, counts = {}, {}
    for n in leaves:
        per_item[n["id"]] = []
        for u in extract_urls(n["references"]):
            kind = classify(u)
            counts[kind] = counts.get(kind, 0) + 1
            slug = u.split("/issues/", 1)[1].strip("/") if kind == "solodit_finding" else None
            hit = by_slug.get(slug) if slug else None
            if hit is None and kind == "solodit_search":
                for h in search_hits.get(u, []):
                    hit = by_slug.get(h)
                    if hit:
                        per_item[n["id"]].append(hit)
                        cur.execute(
                            "INSERT OR REPLACE INTO checklist_references VALUES (?,?,?,?,?,?,?,?,1)",
                            (n["id"], u, kind, h, hit["id"], hit["title"], hit["impact"], hit["protocol_name"]))
                        break
            if hit and kind == "solodit_finding":
                per_item[n["id"]].append(hit)
                cur.execute(
                    "INSERT OR REPLACE INTO checklist_references VALUES (?,?,?,?,?,?,?,?,1)",
                    (n["id"], u, kind, slug, hit["id"], hit["title"], hit["impact"], hit["protocol_name"]))
            else:
                cur.execute(
                    "INSERT OR REPLACE INTO checklist_references VALUES (?,?,?,?,?,?,?,?,0)",
                    (n["id"], u, kind, slug, None, None, None, None))
    conn.commit()

    by_id = {n["id"]: n for n in nodes}
    def top(n):
        seen = set()
        while n and n.get("parent_id") and n["id"] not in seen:
            seen.add(n["id"]); n = by_id.get(n["parent_id"])
        return (n or {}).get("code") or "General"

    def safe(s):
        s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (s or "").strip())
        return re.sub(r"-{2,}", "-", re.sub(r"\s+", "-", s)).strip("-._ ")[:110] or "untitled"

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(exist_ok=True)

    with_full = written = 0
    for n in leaves:
        d = OUT / safe(top(n)); d.mkdir(exist_ok=True)
        body = [f"# {n['code']} — {n['question']}".strip(), "",
                f"- **Category:** {top(n)}", f"- **Check ID:** {n['id']}", "",
                "## Description", n["description"] or "—", "",
                "## Remediation", n["remediation"] or "—", ""]
        refs = per_item.get(n["id"], [])
        if refs:
            with_full += 1
            body += ["## Referenced Findings (full content)", ""]
            for h in refs:
                body += [f"### [{h['impact']}] {h['title']}", "",
                         f"- **Protocol:** {h['protocol_name'] or '-'}",
                         f"- **Audit firm:** {h['firm_name'] or '-'}",
                         f"- **Report date:** {h['report_date'] or '-'}",
                         f"- **Source:** https://solodit.cyfrin.io/issues/{h['slug']}",
                         "", "---", "", (h["content"] or "").strip(), "", "---", ""]
        ext = [u for u in extract_urls(n["references"]) if classify(u) == "external"]
        if ext:
            body += ["## Further reading", ""]
            body += [f"- {u}" for u in ext]
            body.append("")
        (d / f"{safe(n['code'])}.md").write_text("\n".join(body), encoding="utf-8")
        written += 1

    print("=== REFERENSI, DIKLASIFIKASI ULANG ===")
    for k, v in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"  {k:16s} {v:>4}")
    print(f"\nitem dengan konten penuh : {with_full}/{written}")
    print(f"total markdown           : {sum(p.stat().st_size for p in OUT.rglob('*.md'))/1048576:.2f} MB")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
