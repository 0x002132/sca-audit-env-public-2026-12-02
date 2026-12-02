#!/usr/bin/env python3
"""Search for primary sources for the two gaps that remain unfilled.

Twenty-seven documents closed most of the measured deficit, but CosmWasm is
still at zero files and differential fuzzing at two. Both were left empty on
purpose rather than filled with commentary, so this searches again with
queries aimed at the ecosystem's own security material -- audit firms,
framework maintainers and attack-vulnerability registries -- and prints stars
so the pick can be justified instead of taken by convenience.
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}

QUERIES = {
    "cosmwasm_security": "cosmwasm security audit smart contract",
    "cosmwasm_attacks": "cosmwas attacks vulnerability",
    "cw_plus": "cw-plus cosmwasm standard contracts",
    "cosmos_audit": "cosmos sdk security audit findings",
    "diff_fuzz": "differential fuzzing smart contract",
    "state_diff": "state differencing evm fork testing",
    "shadow_fork": "shadow fork invariant differential",
    "echidna_advanced": "echidna tutorial properties invariant",
    "medusa_docs": "medusa fuzzer crytic documentation",
    "storage_layout": "storage layout collision erc7201 upgrade safe",
}


def search(q, limit=6):
    url = ("https://api.github.com/search/repositories?q="
           + urllib.parse.quote(q) + "&sort=stars&order=desc&per_page={limit}"
           .replace("{limit}", str(limit)))
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=35) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def main():
    picks = {}
    for key, q in QUERIES.items():
        try:
            d = search(q)
        except Exception as e:
            print(f"  GAGAL {key:18s} {str(e)[:44]}")
            continue
        items = d.get("items", [])
        print(f"\n=== {key}  ({q}) ===")
        for it in items[:5]:
            print(f"  {it['stargazers_count']:>7,}  {it['full_name']:48s} "
                  f"{it.get('default_branch','?'):8s} "
                  f"{(it.get('description') or '')[:56]}")
            picks.setdefault(key, []).append({
                "full_name": it["full_name"],
                "branch": it.get("default_branch"),
                "stars": it["stargazers_count"],
                "desc": it.get("description"),
            })
    Path("_raw/gap_search2.json").write_text(json.dumps(picks, indent=1),
                                             encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
