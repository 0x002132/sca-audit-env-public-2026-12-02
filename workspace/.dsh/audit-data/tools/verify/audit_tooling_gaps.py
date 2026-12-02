#!/usr/bin/env python3
"""Measure which audit tooling the methodology layer actually teaches.

The corpus holds 2,956 markdown files under knowledge/, but counting tool
mentions across all of them is meaningless: EIP specifications and Trail of
Bits reports mention everything. Only the methodology and checklist layer is
meant to tell an auditor what to run, so this restricts to it and counts each
tool by name, reporting which are absent rather than which are merely rare.
"""
import re
from collections import Counter
from pathlib import Path

ROOT = Path("knowledge")
SCOPE_DIRS = ("knowledge/methodology",)
SCOPE_FILES = ("checklist", "advanced-checklists")

TOOLS = {
    "fuzzing stateful": ["echidna", "medusa", "foundry fuzz", "hypothesis", "proptest"],
    "fuzzing stateless": ["foundry", "forge test", "fuzz", "fuzzer"],
    "invariant": ["invariant test", "invariant testing", "invariant("],
    "formal": ["certora", "kontrol", "k framework", "move prover", "halmos", "dafny"],
    "symbolic": ["manticore", "mythril", "heimdall", "osiris", "symbolic execution"],
    "static": ["slither", "semgrep", "aderyn", "solhint", "wake", "mythx"],
    "diff-fuzz": ["diff fuzz", "differential fuzz", "state differenc"],
    "storage-layout": ["storage layout", "openzeppelin upgrades", "varlock", "erc-?7201"],
    "mev": ["mev", "flashbots", "frontrun", "front-run", "sandwich"],
    "monitoring": ["forta", "defender", "tenderly", "openzeppelin defender"],
    "non-evm solana": ["anchor", "solana program", "cargo build-sbf", "sealevel"],
    "non-evm move": ["move prover", "aptos", "sui framework", "move lint"],
    "non-evm cairo": ["cairo", "starknet", "scarb"],
    "non-evm cosmwasm": ["cosmwasm", "cosmos sdk", "cw2"],
}


def scope_files():
    out = []
    for d in SCOPE_DIRS:
        p = Path(d)
        if p.exists():
            out += [f for f in p.rglob("*.md") if f.is_file()]
    for p in ROOT.rglob("*.md"):
        if any(s in str(p).lower() for s in SCOPE_FILES):
            out.append(p)
    return sorted(set(out))


def main():
    files = scope_files()
    print(f"file dalam lingkup methodology/checklist: {len(files):,}")
    corpus = []
    for f in files:
        try:
            corpus.append((f, f.read_text(encoding="utf-8", errors="replace").lower()))
        except Exception:
            pass
    print(f"berhasil dibaca: {len(corpus):,}\n")

    print(f"{'alat / praktik':26s} {'file':>6} {'sebutan':>8}  status")
    missing = []
    for cat, kws in TOOLS.items():
        n_files = 0
        n_hits = 0
        for f, t in corpus:
            c = sum(t.count(k) for k in kws)
            if c:
                n_files += 1
                n_hits += c
        status = "ADA" if n_files >= 20 else ("MINIM" if n_files else "TIDAK ADA")
        if n_files < 20:
            missing.append((cat, n_files, n_hits))
        print(f"{cat:26s} {n_files:>6,} {n_hits:>8,}  {status}")

    print(f"\n=== YANG KURANG / TIDAK ADA ({len(missing)}) ===")
    for cat, nf, nh in missing:
        print(f"  {cat:26s} {nf:>4} file  {nh:>5} sebutan")

    # Which methodology files are the big ones, so gaps can be filled where
    # an auditor would actually look.
    sizes = sorted(((f.stat().st_size, f) for f, _ in corpus), reverse=True)
    print("\n=== file methodology terbesar ===")
    for s, f in sizes[:12]:
        print(f"  {s:>9,}B  {str(f)[:74]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
