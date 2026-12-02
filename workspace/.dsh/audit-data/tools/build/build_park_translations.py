#!/usr/bin/bin/env python3
"""Scan the whole corpus for non-English text and park translations outside it.

`knowledge/` is meant to be the English methodology layer. A Vietnamese and a
Chinese translation of the ConsenSys guide (97 KB and 58 KB) had been ingested
as if they were the guide itself, so ~89% of that flagship entry was not
English. They were first demoted to knowledge/methodology/_i18n/, but that is
still inside the corpus, so this moves them to _raw/translations/ instead --
kept for audit, out of the knowledge tree.

The scan is Unicode-block based (Vietnamese, CJK, Cyrillic, Korean, Arabic,
Thai, Hebrew, Greek, Devanagari) and reports every file over a 0.4% non-Latin
threshold so nothing is removed on a hunch.
"""
import collections
import shutil
import sqlite3
from pathlib import Path

DB = Path("solodit.db")
I18N_SRC = Path("knowledge/methodology/_i18n")
I18N_DST = Path("_raw/translations")

BLOCKS = {
    "vietnamese": (0x1EA0, 0x1EF9),
    "cyrillic": (0x0400, 0x04FF),
    "cjk": (0x4E00, 0x9FFF),
    "korean": (0xAC00, 0xD7AF),
    "arabic": (0x0600, 0x06FF),
    "thai": (0x0E00, 0x0EFF),
    "hebrew": (0x0590, 0x05FF),
    "greek": (0x0370, 0x03FF),
    "devanagari": (0x0900, 0x097F),
}
# Trail of Bits letters of attestation carry signatory names in Greek/Cyrillic
# and Cardano CIPs quote Greek letters in formulas. Those are correct as-is and
# are reported by the scan but never moved.


def sniff(text):
    n = len(text)
    out = {}
    for name, (lo, hi) in BLOCKS.items():
        c = sum(1 for ch in text if lo <= ord(ch) <= hi)
        if n and c / n > 0.004:
            out[name] = round(c * 100 / n, 2)
    return out


def scan():
    hits = []
    for root in ("knowledge", "solodit", "_raw"):
        base = Path(root)
        if not base.exists():
            continue
        for p in base.rglob("*.md"):
            try:
                t = p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            if len(t) < 300:
                continue
            s = sniff(t)
            if s:
                hits.append((s, str(p).replace("\\", "/")))
    return hits


def main():
    print("=== PINDAHKAN TERJEMAHAN KELUAR DARI knowledge/ ===")
    conn = sqlite3.connect(DB)
    if I18N_SRC.exists():
        I18N_DST.mkdir(parents=True, exist_ok=True)
        for f in sorted(I18N_SRC.iterdir()):
            dst = I18N_DST / f.name
            if dst.exists():
                f.unlink()
            else:
                shutil.move(str(f), str(dst))
            print(f"  {f.name}  ->  _raw/translations/")
        shutil.rmtree(I18N_SRC, ignore_errors=True)

        before = conn.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
        conn.execute("""DELETE FROM knowledge_docs
                        WHERE rel_path LIKE 'methodology/_i18n/%'
                           OR path LIKE '%_i18n/%'
                           OR path LIKE '%README-vi.md%'
                           OR path LIKE '%README-zh.md%'
                           OR path LIKE '%README_KR.md%'""")
        conn.commit()
        after = conn.execute("SELECT COUNT(*) FROM knowledge_docs").fetchone()[0]
        print(f"  baris knowledge_docs dibuang: {before - after}")
    else:
        print("  (folder _i18n sudah tidak ada)")

    print("\n=== SCAN BAHASA SELURUH PROYEK ===")
    hits = scan()
    agg = collections.Counter()
    for s, _ in hits:
        for k in s:
            agg[k] += 1
    print(f"  {len(hits)} file non-Latin terdeteksi")
    print(f"  blok: {dict(agg)}")
    for s, p in sorted(hits, key=lambda r: r[1]):
        print(f"    {s}  {p}")

    tot = conn.execute("SELECT COUNT(*), SUM(chars) FROM knowledge_docs").fetchone()
    print(f"\nknowledge_docs akhir: {tot[0]:,} baris / {tot[1] or 0:,} char")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
