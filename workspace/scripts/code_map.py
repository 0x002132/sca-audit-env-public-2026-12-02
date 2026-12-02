#!/usr/bin/env python3
"""code_map — build the maps an auditor must read before a hypothesis.

  code_map.py --root targets/<repo> --out maps/<name>
  code_map.py --root targets/<repo> --out maps/<name> --check

Writes:
  MAP.md        one row per file: purpose, contracts, entrypoints, views, writes
  PATHS.tsv     one row per function: visibility, params, modifiers, external calls, writes
  VIEWS.tsv     every view/pure function and the state it reads
  PARAMS.tsv    every public/external parameter, its type and where it is used unchecked

This is a regex map, not a compiler: it finds shapes and forces a human/agent
decision. It never claims completeness. `--check` exits 1 on a source file with
no MAP row, or a function with no PATHS row, so a shard cannot skip a file.
"""
from __future__ import annotations

import argparse
import posixpath
import re
import sys
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from langmap import LANG, parse_any, match_body

SKIP_DIRS = {".git", "node_modules", "lib", "test", "tests", "script", "scripts",
             "out", "cache", "artifacts", "broadcast", "target", "vendor", "build"}

SOURCE_EXTS = {".sol", ".move", ".rs", ".go", ".ts", ".tsx", ".js", ".jsx", ".py"}
# The default is every language the mapper parses: a target whose scope is TypeScript,
# JavaScript or Python is mapped by default instead of being refused for a language set
# chosen for EVM targets. Measured on the relay oracle checkout (114 .ts in scope): the
# old default refused the root outright, so no PATHS.tsv existed and the downstream
# slice/slice_packet/atlas tools had nothing to read.
DEFAULT_LANGS = {"solidity", "move", "rust", "go", "typescript", "javascript", "python"}

CONTRACT = re.compile(r"^\s*(?:abstract\s+)?(contract|interface|library)\s+(\w+)([^{]*)", re.M)
FUNC = re.compile(
    r"^\s*function\s+(\w+)\s*\(([^)]*)\)\s*((?:\[[^\]]*\]|[^;{])*)", re.M)
MODIFIER_DEF = re.compile(r"^\s*modifier\s+(\w+)", re.M)
STATE = re.compile(r"^\s*(?!function|modifier|event|error|using|import|pragma|constructor)"
                   r"(?:mapping\s*\([^)]*\)|[\w.\[\]]+)\s+(?:(?:public|private|internal|constant|immutable)\s+)*"
                   r"(\w+)\s*(?:=|;)", re.M)
CALL = re.compile(r"\b(\w+(?:\.\w+)?)\s*\(")
WRITE = re.compile(r"^\s*([\w.\[\]]+)\s*(?:=|\+=|-=|\*=|/=|\+\+|--)", re.M)
EVENT = re.compile(r"^\s*event\s+(\w+)", re.M)
REQUIRE = re.compile(r"\b(require|revert|assert)\s*\(([^;]{0,120})")
TITLE = re.compile(r"@title\s+(.+)")
IMPORT = re.compile(r"^\s*import\s+(?:[^\"']*from\s+)?[\"']([^\"']+)[\"']", re.M)
NATSPEC = re.compile(r"///\s*(.+)")

VIEW_KW = ("view", "pure")
VIS = ("external", "public", "internal", "private")


def source_files(root: Path, langs: set[str], scope: set[str] | None = None) -> list[Path]:
    """Map every source file the language set parses, minus generated/vendored trees.

    A directory name is not a scope decision: `scripts/`, `script/`, `test/` and `tests/`
    are skipped only when the run's IN-SCOPE list does not name a file under them. Measured
    on targets/ember 2026-11-23: the whole off-chain lane (75 .ts deploy/interact/upgrade
    scripts) is the product surface, and the name-based skip left the run's map with no
    scripts and an arm reading files one by one.
    """
    scope = scope or set()
    in_scope = any(any(s.startswith(prefix) for s in scope) for prefix in ("scripts/", "script/", "test/", "tests/"))
    out = []
    for p in root.rglob("*"):
        if p.suffix.lower() not in SOURCE_EXTS or not p.is_file():
            continue
        if LANG.get(p.suffix.lower()) not in langs:
            continue
        rel = p.relative_to(root).as_posix()
        if any(part in SKIP_DIRS for part in p.parts):
            listed = any(s == rel or s.endswith("/" + rel) or rel.endswith("/" + s) for s in scope)
            if not listed and not in_scope:
                continue
        out.append(p)
    return sorted(out)


HINTS = [("vault", "vault / share accounting"), ("parking", "async deposit parking"),
         ("oracle", "price source"), ("adapter", "external integration adapter"),
         ("factory", "deployment factory"), ("router", "routing / swap entry"),
         ("token", "token behaviour"), ("config", "protocol configuration"),
         ("validator", "validation / limits"), ("liquidity", "liquidity accounting"),
         ("strategy", "yield strategy"), ("bridge", "cross-chain bridge"),
         ("proxy", "upgrade proxy"), ("auction", "auction / bidding")]


def clean(s: str, width: int = 160) -> str:
    return " ".join(s.replace("\t", " ").replace("\n", " ").split())[:width]


def purpose(text: str, rel: str) -> str:
    m = TITLE.search(text)
    if m:
        return clean(m.group(1))
    raw = [x.group(1).strip() for x in NATSPEC.finditer(text)]
    raw = [x for x in raw if not x.startswith(("@custom", "@param", "@return", "@inheritdoc", "@dev"))]
    raw = [re.sub(r"^@\w+\s+", "", x) for x in raw]
    if raw:
        return clean(" ".join(raw[:2]))
    plain = [l.strip().lstrip("/").strip() for l in text.splitlines()
             if l.strip().startswith("//") and not l.strip().startswith("///")]
    drop = ("SPDX", "pragma", "import", "@custom", "@title", "Copyright", "(c)", "©")
    plain = [x for x in plain if x and not x.lower().startswith(tuple(d.lower() for d in drop))]
    if plain:
        return clean(" ".join(plain[:2]))
    low = rel.lower()
    for key, label in HINTS:
        if key in low:
            return f"{label} (hint from filename; verify)"
    return "purpose not stated (write it before auditing)"


def parse(path: Path, root: Path) -> dict:
    text = path.read_text(errors="replace")
    rel = str(path.relative_to(root))
    contracts = [(m.group(1), m.group(2)) for m in CONTRACT.finditer(text)]
    funcs = []
    for m in FUNC.finditer(text):
        name, params, tail = m.group(1), m.group(2), m.group(3)
        words = tail.split()
        vis = next((w for w in words if w in VIS), "internal")
        mut = "pure" if "pure" in words else "view" if "view" in words else "nonpayable"
        mods = [w for w in words if w not in VIS and w not in
                ("view", "pure", "payable", "virtual", "override", "returns", "external",
                 "public", "internal", "private")]
        _, body = match_body(text, m.end())
        calls = sorted({c.group(1) for c in CALL.finditer(body)
                        if c.group(1) not in {"if", "for", "while", "require", "assert",
                                              "revert", "return", "emit", "delete", "new"}})[:8]
        writes = sorted({w.group(1) for w in WRITE.finditer(body)})[:8]
        guard_hits = [g.group(2).strip() for g in REQUIRE.finditer(body)]
        guards = [g[:80] for g in guard_hits][:4]
        cond_hits = [m.group(1).strip() for m in re.finditer(r"\bif\s*\(([^)]{0,120})\)", body)]
        guards_all = " | ".join(guard_hits + cond_hits)[:4000]
        branches = len(REQUIRE.findall(body)) + len(re.findall(r"\bif\s*\(", body))
        funcs.append({"name": name, "params": clean(params), "vis": vis, "mut": mut,
                      "mods": clean(",".join(mods[:5]), 60), "line": text.count("\n", 0, m.start()) + 1,
                      "calls": clean(",".join(calls), 80), "writes": clean(",".join(writes), 80),
                      "guards": clean(" | ".join(guards), 120),
                      "guards_all": guards_all, "branches": str(branches),
                      "body_lines": str(body.count("\n") + 1) if body else "0"})
    states = sorted({m.group(1) for m in STATE.finditer(text)})
    events = sorted({m.group(1) for m in EVENT.finditer(text)})
    imports = sorted({m.group(1) for m in IMPORT.finditer(text)})
    return {"rel": rel, "purpose": purpose(text, rel), "contracts": contracts,
            "funcs": funcs, "states": states, "events": events, "imports": imports}


def write_maps(parsed: list[dict], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    md = ["# Code map", "",
          "Generated by `scripts/code_map.py`. Purpose is a heuristic (NatSpec title,",
          "first doc line, or directory); verify it before trusting it.", "",
          "| file | lang | purpose | contracts | entrypoints | views | state vars | events |",
          "|---|---|---|---|---|---|---|---|"]
    paths = ["file\tline\tcontract\tfunction\tvisibility\tmutability\tparams\tmodifiers\tcalls\twrites\tguards\tbranches\tbody_lines"]
    views = ["file\tline\tfunction\treads"]
    imports = ["from_file\timport\tkind\tresolved"]
    params = ["file\tfunction\tparam\ttype\tguard_in_body"]
    for d in parsed:
        ext = [f for f in d["funcs"] if f["vis"] in ("external", "public")]
        vw = [f for f in d["funcs"] if f["mut"] in VIEW_KW]
        md.append(f"| `{d['rel']}` | {d.get('lang', 'solidity')} | {d['purpose'] or 'purpose not stated (write it before auditing)'} | "
                  f"{', '.join(c for _, c in d['contracts']) or '—'} | "
                  f"{', '.join(f['name'] for f in ext) or '—'} | "
                  f"{', '.join(f['name'] for f in vw) or '—'} | "
                  f"{', '.join(d['states'][:8]) or '—'} | {len(d['events'])} |")
        for f in d["funcs"]:
            paths.append("\t".join([d["rel"], str(f["line"]),
                                    ",".join(c for _, c in d["contracts"]),
                                    f["name"], f["vis"], f["mut"], f["params"],
                                    f["mods"], f["calls"], f["writes"], f["guards"],
                                    f.get("branches", "0"), f.get("body_lines", "0")]))
            if f["mut"] in VIEW_KW:
                views.append("\t".join([d["rel"], str(f["line"]), f["name"], f["writes"] or "state reads"]))
            for p in split_params(f["params"]):
                ptype, pname = p
                hay = f.get("guards_all", "") + " " + f.get("mods", "")
                guard = "yes" if pname and re.search(r"\b" + re.escape(pname) + r"\b", hay) else "no"
                params.append("\t".join([d["rel"], f["name"], f"{ptype} {pname}".strip(),
                                         ptype, guard]))
    (out / "MAP.md").write_text("\n".join(md) + "\n")
    (out / "PATHS.tsv").write_text("\n".join(paths) + "\n")
    (out / "VIEWS.tsv").write_text("\n".join(views) + "\n")
    for d in parsed:
        lang = d.get("lang", "solidity")
        for imp in d.get("imports", []):
            resolved, kind = classify_import(lang, d["rel"], imp, {x["rel"] for x in parsed})
            imports.append("\t".join([d["rel"], imp, kind, resolved]))
    (out / "PARAMS.tsv").write_text("\n".join(params) + "\n")
    (out / "IMPORTS.tsv").write_text("\n".join(imports) + "\n")
    counts: dict[str, int] = {}
    for d in parsed:
        counts[d.get("lang", "solidity")] = counts.get(d.get("lang", "solidity"), 0) + 1
    (out / "LANGUAGES.tsv").write_text(
        "lang\tfiles\n" + "\n".join(f"{k}\t{v}" for k, v in sorted(counts.items())) + "\n")


def classify_import(lang: str, rel: str, imp: str, known: set[str] | None = None) -> tuple[str, str]:
    """Local means a file this scan was supposed to map. Package imports are not.

    Solidity/TS/Python use relative paths; Rust uses crate/super/self; Go module
    paths are bare; Move and Cairo import package::module, which needs Move.toml
    or Scarb.toml to resolve, so they are never claimed as local here.
    """
    if lang in ("move", "cairo"):
        return imp, "package"
    if lang == "rust":
        head = imp.split("::")[0]
        if head in ("crate", "super", "self"):
            # A Rust module path is not a file path: resolve crate::a::b to a parsed file when the
            # module has one, otherwise the edge cannot be mapped and is not a local file claim.
            if head == "crate" and known:
                parts = [x for x in imp.split("::")[1:] if x and x != "*"]
                for n in range(len(parts), 0, -1):
                    stem = "/".join(parts[:n])
                    for cand in (f"src/{stem}.rs", f"src/{stem}/mod.rs"):
                        if cand in known:
                            return cand, "local"
            return imp, "external"
        return imp, "external"
    if lang == "go":
        first = imp.split("/")[0]
        return imp, ("external" if "." in first else "local")
    if imp.startswith("."):
        base = posixpath.normpath(posixpath.join(posixpath.dirname(rel), imp))
        if known:
            for cand in (base, base + ".ts", base + ".tsx", base + "/index.ts",
                         base + "/index.tsx", base + ".js", base + ".json", base + ".sol"):
                if cand in known:
                    return cand, "local"
            return imp, "external"
        return base, "local"
    if imp.startswith("@"):
        return imp, "external"
    if "/" in imp:
        # a path alias such as src/utils is a repo path; anything else with a slash is a package
        if known:
            for cand in (imp, imp + ".ts", imp + ".tsx", imp + "/index.ts", imp + "/index.tsx"):
                if cand in known:
                    return cand, "local"
        return imp, "external"
    return imp, "external"


def split_params(s: str) -> list[tuple[str, str]]:
    out = []
    for raw in s.split(","):
        raw = raw.strip()
        if not raw:
            continue
        bits = raw.split()
        if len(bits) >= 2:
            out.append((" ".join(bits[:-1]), bits[-1]))
        else:
            out.append((raw, ""))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--langs", default=",".join(sorted(DEFAULT_LANGS)),
                    help="comma list: solidity,move,rust,go,typescript,javascript,python; 'all' for every")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--scope", default="", help="IN-SCOPE.txt path (or comma list): a file it names is mapped even inside a skipped directory")
    a = ap.parse_args()
    root, out = Path(a.root), Path(a.out)
    if not root.is_dir():
        print(f"REFUSED: no root {root}", file=sys.stderr)
        return 2
    _requested = {x.strip() for x in a.langs.split(",") if x.strip()}
    langs = set(LANG.values()) if (a.all or "all" in _requested) else _requested
    scope = set()
    if a.scope:
        sp = Path(a.scope)
        if sp.is_file():
            scope = {line.strip() for line in sp.read_text().splitlines() if line.strip() and not line.startswith("#")}
        else:
            scope = {x.strip() for x in a.scope.split(",") if x.strip()}
    files = source_files(root, langs, scope)
    if not files:
        print(f"REFUSED: no source for langs={','.join(sorted(langs))} under {root}", file=sys.stderr)
        return 2
    parsed = []
    for p in files:
        d = parse_any(p, root, parse)
        if d is not None:
            parsed.append(d)
        elif p.is_file() and p.stat().st_size == 0:
            # A walked source file with no bytes still belongs in the map: the gate asks for a row
            # for every source file, and a generated placeholder is a file, not a parse failure.
            parsed.append({"rel": str(p.relative_to(root)), "lang": LANG.get(p.suffix, "unknown"),
                           "purpose": "empty placeholder (0 bytes)", "contracts": [], "funcs": [],
                           "states": [], "events": [], "imports": []})
    overrides = {}
    op = out / "PURPOSE.tsv"
    if op.is_file():
        for line in op.read_text().splitlines():
            if "\t" in line and not line.startswith("#"):
                rel, text = line.split("\t", 1)
                if text.strip():
                    overrides[rel.strip()] = text.strip()
    for d in parsed:
        if d["rel"] in overrides:
            d["purpose"] = overrides[d["rel"]]
    nf = sum(len(d["funcs"]) for d in parsed)
    existing = (out / "MAP.md").is_file() and (out / "PATHS.tsv").is_file()
    if a.check and existing:
        print(f"files={len(parsed)} functions={nf} verifying existing map in {out}")
    else:
        write_maps(parsed, out)
        print(f"files={len(parsed)} functions={nf} wrote {out}/MAP.md PATHS.tsv VIEWS.tsv PARAMS.tsv")
        if not a.check:
            return 0
    problems = []
    md = (out / "MAP.md").read_text()
    rows = (out / "PATHS.tsv").read_text().splitlines()[1:]
    for d in parsed:
        if d["rel"] not in md:
            problems.append(f"{d['rel']}: no MAP row")
        have = {r.split("\t")[3] for r in rows if r.split("\t")[0] == d["rel"]}
        for f in d["funcs"]:
            if f["name"] not in have:
                problems.append(f"{d['rel']}:{f['line']}: {f['name']} not in PATHS.tsv")
    print(f"check: files={len(parsed)} problems={len(problems)}")
    for p in problems[:20]:
        print("  FAIL", p)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
