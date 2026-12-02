#!/usr/bin/env python3
"""Replace the knownsec Chinese README stub with the real English checklist.

The ingested file was knowledge/knownsec__Ethereum-Smart-Contracts-Security-
CheckList/README.md: 2,028 bytes, 15.9% CJK — a short Chinese pointer page.
The actual content lives one level up in the same repo as
"Ethereum Smart Contract Audit CheckList.md" (39,735 bytes, 0.68% CJK, English,
dated 2018-12-05, 29 issues in five categories).

The Chinese stub is parked in _raw/translations/ rather than deleted.
"""
import hashlib
import shutil
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path

REPO = "knownsec/Ethereum-Smart-Contracts-Security-CheckList"
DEST = Path("knowledge/knownsec__Ethereum-Smart-Contracts-Security-CheckList")
STUB = DEST / "README.md"
PARK = Path("_raw/translations/knownsec__README_zh-stub.md")
DB = Path("solodit.db")
UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}
SRC = ("https://raw.githubusercontent.com/" + REPO
       + "/master/" + urllib.parse.quote("Ethereum Smart Contract Audit CheckList.md"))


def main():
    req = urllib.request.Request(SRC, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read()
    text = body.decode("utf-8", "replace")

    cjk = sum(1 for ch in text if 0x4E00 <= ord(ch) <= 0x9FFF)
    ratio = cjk * 100 / max(len(text), 1)
    if ratio > 3:
        raise SystemExit(f"ABORT: file still {ratio:.2f}% CJK — bukan versi Inggris")

    if STUB.exists():
        PARK.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(STUB), str(PARK))
        print(f"stub Tionghoa dipindah -> {PARK}")

    DEST.mkdir(parents=True, exist_ok=True)
    target = DEST / "Ethereum-Smart-Contract-Audit-CheckList.md"
    target.write_bytes(body)
    print(f"isi asli ditulis -> {target}  ({len(body):,}B, CJK {ratio:.2f}%)")

    conn = sqlite3.connect(DB)
    conn.execute("""DELETE FROM knowledge_docs
                    WHERE repo = ? AND (path LIKE '%README.md' OR rel_path LIKE '%README.md')""",
                 (REPO,))
    rel = f"knownsec__Ethereum-Smart-Contracts-Security-CheckList/{target.name}"
    conn.execute(
        """INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path)
           VALUES (?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING""",
        (REPO, rel, SRC, "checklist audit 29 isu, 5 kategori, bahasa Inggris",
         "methodology", len(text), hashlib.sha256(body).hexdigest(), rel))
    conn.commit()
    tot = conn.execute("SELECT COUNT(*), SUM(chars) FROM knowledge_docs").fetchone()
    print(f"knowledge_docs: {tot[0]:,} baris / {tot[1] or 0:,} char")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
