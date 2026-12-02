#!/usr/bin/env python3
"""Repair Cardano CIPs: the real spec lives in CIP-NNNN/README.md.

CIP-NNNN/CIP-NNNN.md is often just a 44-char redirect stub
("Moved to [CIP-0001/README.md](./README.md)."). The earlier pass stopped at
that stub, so some entries were 44 bytes of nothing.

This re-fetches using README.md first, discards any stub, and reports exactly
how many files were repaired.
"""
import hashlib
import json
import re
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path

DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (standards-collector)"}
ECO, REPO, BR = "Cardano-CIP", "cardano-foundation/CIPs", "master"
STUB = re.compile(r"^\s*Moved to\s*\[", re.I)


def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def safe(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (s or "").strip())
    return re.sub(r"-{2,}", "-", re.sub(r"\s+", "-", s)).strip("-._ ")[:100] or "untitled"


def main():
    conn = sqlite3.connect(DB)
    dirs = sorted({r[0].split("/")[0] for r in conn.execute(
        "SELECT path FROM knowledge_docs WHERE repo=?", (REPO,))})
    print(f"Cardano CIP directories known: {len(dirs)}")

    repaired = dropped = 0
    for d in dirs:
        num = d.split("-")[1].lstrip("0") or "0"
        best = None
        for fname in (f"{d}.mediawiki", "README.md", f"{d}.md"):
            path = f"{d}/{fname}"
            url = f"https://raw.githubusercontent.com/{REPO}/{BR}/{urllib.parse.quote(path)}"
            try:
                data = fetch(url)
            except Exception:
                continue
            text = data.decode("utf-8", errors="replace")
            if STUB.match(text.strip()):        # redirect stub -> keep looking
                continue
            if best is None or len(text) > len(best[2]):
                best = (path, url, text, data)
            if fname == "README.md":
                break                            # README is the real spec
        if not best:
            dropped += 1
            conn.execute("DELETE FROM knowledge_docs WHERE path LIKE ?", (d + "/%",))
            p = Path("knowledge/standards") / ECO
            for f in p.glob(f"{ECO}-{int(num):05d}-*.md"):
                f.unlink()
            continue

        path, url, text, data = best
        rel = f"standards/{ECO}/{ECO}-{int(num):05d}-{safe(d)}.md"
        dest = Path("knowledge") / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        conn.execute("DELETE FROM knowledge_docs WHERE path LIKE ?", (d + "/%",))
        conn.execute(
            "INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (REPO, path, url, f"{ECO} standard", "standard",
             len(text), hashlib.sha256(data).hexdigest(), rel))
        repaired += 1

    conn.commit()
    sizes = sorted(p.stat().st_size for p in Path("knowledge/standards/Cardano-CIP").glob("*.md"))
    n_stub = sum(1 for s in sizes if s < 900)
    print(f"repaired: {repaired}   dropped(no content): {dropped}")
    if sizes:
        print(f"ukuran Cardano: min {sizes[0]:,}  median {sizes[len(sizes)//2]:,}  max {sizes[-1]:,}")
    print(f"file <900 char tersisa: {n_stub}  (harus 0)")

    tot = conn.execute("SELECT COUNT(*) FROM knowledge_docs WHERE kind='standard'").fetchone()[0]
    ch = conn.execute("SELECT SUM(chars) FROM knowledge_docs WHERE kind='standard'").fetchone()[0] or 0
    thin = 0
    for rel, in conn.execute("SELECT rel_path FROM knowledge_docs WHERE kind='standard'"):
        p = Path("knowledge") / rel
        if p.exists() and p.stat().st_size < 900:
            thin += 1
    print(f"\nstandards total: {tot:,} dokumen  {ch:,} karakter")
    print(f"standards berukuran <900 char (seluruh keluarga): {thin}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
