#!/usr/bin/env python3
"""Measure real overlap between Code4rena GitHub issues and the Solodit corpus.

The earlier Node attempt indexed only 1 title (node:sqlite returned a bad result
set), so its 0% figure was meaningless. This version uses Python's sqlite3, which
is already proven against this database.
"""
import json
import sqlite3
import time
import urllib.request

GH = {"Accept": "application/vnd.github+json", "User-Agent": "solodit-research"}


def gh(url):
    req = urllib.request.Request(url, headers=GH)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8")), dict(r.headers)
    except urllib.error.HTTPError as e:
        return {"__status": e.code}, dict(e.headers)


def main():
    conn = sqlite3.connect("solodit.db")
    titles = {
        (r[0] or "").strip().lower()
        for r in conn.execute("SELECT title FROM findings WHERE source='solodit'")
    }
    titles.discard("")
    print(f"solodit titles indexed: {len(titles):,}")

    c4 = conn.execute(
        "SELECT COUNT(*) FROM findings WHERE lower(firm_name) LIKE '%code4rena%'"
    ).fetchone()[0]
    print(f"code4rena already in corpus: {c4:,}")

    repos, hdr = gh("https://api.github.com/orgs/code-423n4/repos?sort=updated&per_page=40&type=public")
    if isinstance(repos, dict):
        print("repo listing failed:", repos)
        return 1
    remaining = hdr.get("x-ratelimit-remaining")
    print(f"github rate remaining: {remaining}")

    checked = issues_seen = matched = 0
    detail = []
    for repo in repos:
        if checked >= 10:
            break
        name = repo["full_name"]
        data, h = gh(f"https://api.github.com/repos/{name}/issues?state=all&per_page=100")
        if h.get("x-ratelimit-remaining") == "0":
            print("RATE LIMIT EXHAUSTED - stopping")
            break
        if isinstance(data, dict):
            continue
        hit = 0
        for it in data:
            t = (it.get("title") or "").strip().lower()
            if not t:
                continue
            issues_seen += 1
            if t in titles:
                hit += 1
                matched += 1
        detail.append((name.split("/")[1], len(data), hit))
        checked += 1
        print(f"  {name}: {len(data)} issues, {hit} already present")
        time.sleep(0.5)

    pct = round(matched * 100 / issues_seen) if issues_seen else 0
    print(f"\nsampled issues : {issues_seen}")
    print(f"already in corpus: {matched} ({pct}%)")
    print(f"NEW findings available (estimated): {issues_seen - matched}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
