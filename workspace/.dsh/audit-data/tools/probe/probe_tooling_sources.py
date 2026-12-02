#!/usr/bin/env python3
"""Probe authoritative sources for the tooling the methodology layer lacks.

The audit measured the gap (stateful fuzzing, invariant testing, diff fuzzing,
formal verification, symbolic execution, static analysis, storage-layout
validation, monitoring, CosmWasm) but a gap is only worth filling if the
primary documentation is actually reachable without an API key. This checks
each candidate and reports size and content type, so the downloader targets
sources that returned real material rather than landing pages.
"""
import urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}
OUT = Path("_raw/probe")
OUT.mkdir(parents=True, exist_ok=True)

CANDIDATES = {
    # stateful fuzzing
    "echidna_readme": "https://raw.githubusercontent.com/crytic/echidna/master/README.md",
    "echidna_book": "https://crytic.github.io/echidna/",
    "medusa_readme": "https://raw.githubusercontent.com/medusa-fuzzer/medusa/master/README.md",
    # invariant / foundry
    "foundry_book_invariant": "https://raw.githubusercontent.com/foundry-rs/book/master/src/forge/invariant-testing.md",
    "foundry_book_fuzz": "https://raw.githubusercontent.com/foundry-rs/book/master/src/forge/fuzz-testing.md",
    # formal
    "kontrol_readme": "https://raw.githubusercontent.com/runtimeverification/kontrol/master/README.md",
    "halmos_readme": "https://raw.githubusercontent.com/a16z/halmos/main/README.md",
    "certora_docs": "https://docs.certora.com/en/latest/docs/prover/index.html",
    # symbolic
    "mythril_readme": "https://raw.githubusercontent.com/ConsenSys/mythril/master/README.md",
    "manticore_readme": "https://raw.githubusercontent.com/crytic/manticore/master/README.md",
    "heimdall_readme": "https://raw.githubusercontent.com/joernio/heimdall-rs/main/README.md",
    # static
    "slither_readme": "https://raw.githubusercontent.com/crytic/slither/master/README.md",
    "aderyn_readme": "https://raw.githubusercontent.com/Cyfrin/aderyn/dev/README.md",
    "semgrep_rules": "https://raw.githubusercontent.com/returntocorp/semgrep-rules/develop/solidity/lang/security/README.md",
    # storage layout
    "oz_upgrades_readme": "https://raw.githubusercontent.com/OpenZeppelin/openzeppelin-upgrades/master/README.md",
    # monitoring
    "forta_docs": "https://docs.forta.network/en/latest/",
    # non-evm
    "cosmwasm_best": "https://raw.githubusercontent.com/CosmWasm/best-practices/main/README.md",
    "slowmist_move": "https://raw.githubusercontent.com/slowmist/SlowMist-Security-Guidelines/main/README.md",
    # cross-cutting advanced practice
    "secureum_race": "https://raw.githubusercontent.com/Secureum/Race-4-200k/master/README.md",
    "ackee_foundry": "https://raw.githubusercontent.com/Ackee-Blockchain/tools/master/README.md",
    "minaminao_sec": "https://raw.githubusercontent.com/minaminao/outline-of-blockchain-security/main/README.md",
}


def main():
    alive = {}
    for name, url in CANDIDATES.items():
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=35) as r:
                body = r.read()
                ctype = r.headers.get("content-type", "")
        except Exception as e:
            print(f"  MATI  {name:26s} {str(e)[:44]}")
            continue
        alive[name] = (url, len(body), ctype)
        print(f"  OK    {name:26s} {len(body):>9,}B  {ctype[:28]}")
        (OUT / f"gap_{name}.raw").write_bytes(body)

    Path("_raw/gap_sources.json").write_text(
        json.dumps({k: {"url": v[0], "bytes": v[1]} for k, v in alive.items()},
                   indent=1), encoding="utf-8")
    print(f"\nhidup: {len(alive)} / {len(CANDIDATES)}")
    return 0


if __name__ == "__main__":
    import json
    raise SystemExit(main())
