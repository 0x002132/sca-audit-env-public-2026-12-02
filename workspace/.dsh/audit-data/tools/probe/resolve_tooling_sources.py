#!/usr/bin/env python3
"""Resolve the dead tooling sources and fetch their README at the right branch.

Nine of twenty-one candidates returned material; the rest 404'd because the
branch or path was guessed. Guessing again would repeat the same error, so
this asks GitHub for each repository's default branch first, then pulls the
README from it. Rate limit is unauthenticated (60/hour), which is enough for
the handful of repos left, and any that still fail is reported rather than
retried blindly.
"""
import json
import urllib.error
import urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}
OUT = Path("_raw/probe")
OUT.mkdir(parents=True, exist_ok=True)

REPOS = {
    "medusa": "medusa-fuzzer/medusa",
    "foundry_book": "foundry-rs/book",
    "manticore": "trailofbits/manticore",
    "heimdall": "z0ym4n/heimdall-rs",
    "semgrep_rules": "semgrep/semgrep-rules",
    "cosmwasm_best": "CosmWasm/best-practices",
    "slowmist_move": "slowmist/SlowMist-Security-Guidelines",
    "secureum_race": "Secureum/Race-4-200k",
    "ackee_tools": "Ackee-Blockchain/tools",
    "minaminao_sec": "minaminao/outline-of-blockchain-security",
    "echidna_book_src": "crytic/echidna",
    "certora_samples": "Certora/Systematic-Verification-of-Smart-Contracts",
}


def get(url, timeout=35):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get("content-type", "")


def main():
    saved = {}
    for name, repo in REPOS.items():
        api = f"https://api.github.com/repos/{repo}"
        try:
            meta_raw, _ = get(api)
            meta = json.loads(meta_raw.decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            print(f"  MATI  {name:18s} repo {repo} -> HTTP {e.code}")
            continue
        except Exception as e:
            print(f"  MATI  {name:18s} {str(e)[:40]}")
            continue

        branch = meta.get("default_branch") or "main"
        desc = (meta.get("description") or "")[:70]
        ok = None
        for cand in ("README.md", "readme.md", "Readme.md", "docs/README.md"):
            url = f"https://raw.githubusercontent.com/{repo}/{branch}/{cand}"
            try:
                body, ctype = get(url)
                if len(body) > 300:
                    ok = (url, len(body), cand)
                    break
            except Exception:
                continue
        if ok:
            (OUT / f"gap2_{name}.raw").write_bytes(get(ok[0])[0])
            saved[name] = {"url": ok[0], "bytes": ok[1], "branch": branch,
                           "desc": desc}
            print(f"  OK    {name:18s} {ok[1]:>8,}B  {branch:8s} {ok[2]:14s} {desc}")
        else:
            print(f"  TANPA README  {name:18s} {repo} @{branch}  {desc}")

    Path("_raw/gap_sources2.json").write_text(json.dumps(saved, indent=1),
                                              encoding="utf-8")
    print(f"\nberhasil: {len(saved)} / {len(REPOS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
