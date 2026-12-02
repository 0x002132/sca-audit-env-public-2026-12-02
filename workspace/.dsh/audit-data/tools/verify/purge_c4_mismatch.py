#!/usr/bin/env python3
"""Remove Code4rena folders whose downloaded repo does not match the contest.

The first GitHub run unpacked `cands` to the name `repo` at
download_code4rena.py:93 while line 102 read the leaked `cands` variable, so
every contest fetched the same tarball (2022-06-putty). 349 of 409 folders
therefore hold identical content. This deletes exactly those whose recorded
repo disagrees with the folder's own slug, and leaves the site-downloaded
contests (which carry no `repo` key) untouched.
"""
import json
from pathlib import Path

RAW = Path("_raw/c4")
KEEP_NOTE = Path("_raw/c4_purged.json")


def main():
    purged, kept = [], 0
    for marker in sorted(RAW.glob("*/_done.json")):
        slug = marker.parent.name
        try:
            d = json.loads(marker.read_text(encoding="utf-8"))
        except Exception:
            continue
        repo = d.get("repo")
        if repo is None:
            # Site-routed contest: no repo field, verified separately.
            kept += 1
            continue
        if slug in repo:
            kept += 1
            continue
        purged.append({"slug": slug, "repo": repo, "chars": d.get("chars")})
        for f in marker.parent.iterdir():
            f.unlink()
        marker.parent.rmdir()

    KEEP_NOTE.write_text(json.dumps(purged, ensure_ascii=False, indent=1),
                         encoding="utf-8")
    print(f"folder dibuang : {len(purged)}  -> _raw/c4_purged.json")
    print(f"folder dipertahankan: {kept}")
    if purged:
        print(f"  contoh: {purged[0]['slug']} -> {purged[0]['repo']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
