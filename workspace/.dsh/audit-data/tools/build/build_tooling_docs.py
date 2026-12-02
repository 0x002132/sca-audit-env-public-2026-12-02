#!/usr/bin/env python3
"""Download authoritative tooling documentation into the methodology layer.

The gap audit measured eight categories as MINIM and one as entirely absent:
stateful fuzzing, invariant testing, diff fuzzing, formal verification,
symbolic execution, static analysis, storage-layout validation, monitoring and
CosmWasm. Every URL here was resolved by probe rather than guessed -- repos
were located through GitHub search after the first guesses 404'd, and the
Foundry book's fuzz and invariant chapters are found by walking the repository
tree instead of assuming a path.

Each document lands under knowledge/methodology/_tooling/ with its source URL
recorded, so a reader can separate primary documentation from commentary, and
the folder can be removed wholesale if the addition is ever withdrawn.
"""
import hashlib
import json
import re
import sqlite3
import urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (corpus-builder)"}
DEST = Path("knowledge/methodology/_tooling")
DB = Path("solodit.db")
RAW = "https://raw.githubusercontent.com/"

SOURCES = [
    ("echidna-stateful-fuzzing", "crytic/echidna/master/README.md",
     "Echidna: stateful fuzzing, property definition, corpus management"),
    ("medusa-stateful-fuzzing", "crytic/medusa/master/README.md",
     "Medusa: parallelized coverage-guided mutational fuzzing"),
    ("foundry-book", "foundry-rs/book/master/README.md",
     "Foundry book root: forge test, fuzz and invariant entry points"),
    ("kontrol-formal-k", "runtimeverification/kontrol/master/README.md",
     "Kontrol: formal verification of Solidity on the K framework"),
    ("halmos-symbolic", "a16z/halmos/main/README.md",
     "Halmos: symbolic execution and formal testing for EVM"),
    ("mythril-symbolic", "ConsenSys/mythril/master/README.md",
     "Mythril: symbolic analysis and SWC detection"),
    ("manticore-symbolic", "trailofbits/manticore/master/README.md",
     "Manticore: symbolic execution for smart contracts and binaries"),
    ("slither-static", "crytic/slither/master/README.md",
     "Slither: static analysis framework, detectors and printers"),
    ("aderyn-static", "Cyfrin/aderyn/dev/README.md",
     "Aderyn: Rust-native static analyzer for Solidity"),
    ("semgrep-rules", "semgrep/semgrep-rules/develop/README.md",
     "Semgrep community rules including the Solidity security pack"),
    ("openzeppelin-upgrades", "OpenZeppelin/openzeppelin-upgrades/master/README.md",
     "Upgrade validation and storage layout checking"),
    ("heimdall-disassembly", "Jon-Becker/heimdall-rs/main/README.md",
     "Heimdall: EVM disassembly, decompilation and control flow"),
    ("cyfrin-fuzz-foundry", "Cyfrin/fuzz-testing-on-foundry/main/README.md",
     "Fuzz and invariant testing worked examples on Foundry"),
    ("foundry-invariant-guide", "bluntbrain/invariant-testing-foundry/main/README.md",
     "Comprehensive guide to Foundry invariant testing"),
    ("cosmwasm-audit-roadmap", "jcsec-security/CosmWasm-audit-roadmap/main/README.md",
     "CosmWasm security: audit roadmap, the ecosystem's first real coverage"),
    ("cosmwasm-security-spotlight",
     "jcsec-security/cosmwasm-security-spotlight/main/README.md",
     "CosmWasm labs and walkthroughs of contract vulnerabilities"),
    ("neodiff-differential-fuzzing", "fgsect/NeoDiff/main/README.md",
     "Differential fuzzing across smart contract VMs"),
]

BOOK_TREE = "https://api.github.com/repos/foundry-rs/book/git/trees/master?recursive=1"


def get(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get("content-type", "")


def to_md(raw, ctype, url):
    text = raw.decode("utf-8", "replace")
    if "html" not in (ctype or ""):
        return text
    import html as _h
    t = re.sub(r"<(script|style|svg|nav|header|footer|aside|form)[\s\S]*?</\1>", " ",
               text, flags=re.I)
    for tag, mark in (("h1", "# "), ("h2", "## "), ("h3", "### "), ("h4", "#### ")):
        t = re.sub(rf"<{tag}[^>]*>", f"\n\n{mark}", t, flags=re.I)
    t = re.sub(r"<li[^>]*>", "\n- ", t, flags=re.I)
    t = re.sub(r"<(p|div|tr|section|ul|ol|pre|blockquote|table)[^>]*>", "\n", t,
               flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = _h.unescape(t)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", t)).strip()


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    items = list(SOURCES)

    # The Foundry book stores its chapters as .mdx under src/pages/, not .md;
    # matching only .md silently retrieved nothing but the README.
    try:
        tree_raw, _ = get(BOOK_TREE)
        tree = json.loads(tree_raw.decode("utf-8", "replace"))
        want = re.compile(r"src/pages/.*(fuzz|invariant|cheatcodes|testing|gas)\w*"
                          r"\.(mdx|md)$", re.I)
        picked = sorted({e["path"] for e in tree.get("tree", [])
                         if e["type"] == "blob" and want.search(e["path"])})
        print(f"bab buku Foundry cocok pola fuzz/invariant: {len(picked)}")
        for p in picked[:24]:
            # Basename alone collides (guides/testing.mdx and
            # reference/forge/testing.mdx), and the last write silently won,
            # so the parent directory has to be part of the slug.
            parts = p.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            parent = p.rsplit("/", 1)[0].rsplit("/", 1)[-1]
            slug = "foundry-book-" + re.sub(
                r"[^a-z0-9]+", "-", f"{parent}-{parts}".lower()).strip("-")
            items.append((slug, f"foundry-rs/book/master/{p}",
                          f"Foundry book chapter: {p}"))
    except Exception as e:
        print(f"gagal membaca pohon buku Foundry: {str(e)[:60]}")

    conn = sqlite3.connect(DB)
    ok = 0
    total = 0
    for slug, path, note in items:
        url = RAW + path
        try:
            raw, ctype = get(url)
        except Exception as e:
            print(f"  GAGAL {slug:36s} {str(e)[:40]}")
            continue
        md = to_md(raw, ctype, url)
        if len(md) < 400:
            print(f"  TIPIS {slug:36s} {len(md)}B")
            continue
        owner_repo = "/".join(path.split("/")[:2])
        body = (f"# {slug.replace('-', ' ').title()}\n\n"
                f"- **Sumber:** https://github.com/{owner_repo}\n"
                f"- **URL:** {url}\n"
                f"- **Catatan:** {note}\n\n---\n\n{md}\n")
        (DEST / f"{slug}.md").write_text(body, encoding="utf-8")
        rel = f"knowledge/methodology/_tooling/{slug}.md"
        conn.execute(
            """INSERT INTO knowledge_docs(repo,path,url,note,kind,chars,sha256,rel_path)
               VALUES (?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING""",
            ("tooling-docs", rel, url, note, "methodology", len(body),
             hashlib.sha256(body.encode()).hexdigest(), rel))
        ok += 1
        total += len(body)
        print(f"  OK    {slug:36s} {len(body):>8,}B")

    conn.commit()
    row = conn.execute(
        "SELECT COUNT(*), SUM(chars) FROM knowledge_docs WHERE repo='tooling-docs'"
    ).fetchone()
    print(f"\nfile tooling   : {ok}  ({total:,} char)")
    print(f"knowledge_docs : {row[0]} baris / {row[1] or 0:,} char")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
