#!/usr/bin/env python3
"""Move HackenProof findings out of solodit/hackenproof/ into the severity tree.

Every other source stores findings at solodit/<SEVERITY>/<LANG>/<tag>/, but the
86 HackenProof rows live at solodit/hackenproof/<researcher>/<id>.md. A filter
that walks the tree therefore misses 35 CRITICAL, 15 HIGH and 17 MEDIUM findings
-- exactly the severities the corpus exists to surface -- so the severity
filter did not behave the same for HackenProof as for every other source.

This relocates the files, rewrites md_path, and leaves the DB row identity
(source + native_id + dedupe_key) untouched so nothing else shifts.
"""
import json
import shutil
import sqlite3
from pathlib import Path

DB = Path("solodit.db")
TREE = Path("solodit")
ARCHIVE = Path("_raw/layout_fix")


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    rows = cur.execute(
        "SELECT id, source, native_id, impact, md_path FROM findings "
        "WHERE md_path LIKE ? OR md_path LIKE ?",
        ("%/hackenproof/%", "%\\hackenproof\\%")).fetchall()
    print(f"baris HackenProof di lokasi lama: {len(rows)}")

    ARCHIVE.mkdir(parents=True, exist_ok=True)
    moved = missing = 0
    manifest = []

    for r in rows:
        old = Path(r["md_path"])
        if not old.exists():
            missing += 1
            continue
        sev = r["impact"] or "UNKNOWN"
        researcher = old.parent.name
        stem = old.stem
        new_dir = TREE / sev / "unknown" / "untagged"
        new_dir.mkdir(parents=True, exist_ok=True)
        new_name = f"hackenproof-{researcher}-{stem}.md"
        new = new_dir / new_name
        if new.exists() and new != old:
            shutil.copy2(old, ARCHIVE / new_name)
        else:
            shutil.move(str(old), str(new))
        manifest.append({"row": r["id"], "native_id": r["native_id"],
                         "impact": sev, "from": str(old), "to": str(new)})
        cur.execute("UPDATE findings SET md_path = ? WHERE id = ?",
                    (str(new).replace("/", "\\"), r["id"]))
        moved += 1

    conn.commit()
    (ARCHIVE / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    # Prune the now-empty legacy directories.
    legacy = TREE / "hackenproof"
    if legacy.exists():
        for p in sorted(legacy.rglob("*"), reverse=True):
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                try:
                    p.rmdir()
                except OSError:
                    pass
        try:
            legacy.rmdir()
        except OSError:
            pass

    print(f"dipindah              : {moved}")
    print(f"file hilang di disk   : {missing}")
    print(f"manifest              : {ARCHIVE / 'manifest.json'}")
    print(f"folder lama tersisa   : {legacy.exists()}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
