#!/usr/bin/env python3
"""Find the correct repository for each tooling source that 404'd.

Eight candidates still resolve to nothing, and guessing owner/repo again would
repeat the failure. GitHub's search endpoint returns the canonical full name,
default branch and star count, which is enough to pick the right repository
rather than the first plausible guess. Search is rate-limited separately from
the content API, so this stays well inside budget.
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}

QUERIES = {
    "medusa": "medusa fuzzer smart contract language:Go",
    "heimdall": "heimdall-rs disassembler evm",
    "cosmwasm": "cosmwasm security best practices",
    "slowmist": "slowmist security guidelines",
    "secureum": "secureum race ethereum",
    "ackee": "Ackee-Blockchain hardhat foundry",
    "minaminao": "outline-of-blockchain-security",
    "certora": "certora prover examples",
    "echidna_book": "echidna book crytic",
    "foundry_fuzz": "foundry fuzz invariant testing",
}


def search(q, limit=6):
    url = ("https://api.github.com/search/repositories?q="
           + urllib.parse.quote(q) + f"&sort=stars&order=desc&per_page={limit}")
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=35) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def main():
    out = {}
    for key, q in QUERIES.items():
        try:
            d = search(q)
        except Exception as e:
            print(f"  GAGAL {key:16s} {str(e)[:50]}")
            continue
        items = d.get("items", [])
        print(f"\n=== {key}  ({q}) ===")
        for it in items[:5]:
            full = it["full_name"]
            print(f"  {it['stargazers_count']:>7,}★  {full:46s} "
                  f"{it.get('default_branch','?'):8s} {(it.get('description') or '')[:58]}")
            out.setdefault(key, []).append({
                "full_name": full,
                "default_branch": it.get("default_branch"),
                "stars": it["stargazers_count"],
                "description": it.get("description"),
            })
    Path("_raw/gap_search.json").write_text(json.dumps(out, indent=1),
                                            encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
