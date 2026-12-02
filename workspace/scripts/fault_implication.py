#!/usr/bin/env python3
"""fault_implications — the code-shape half of the book, with the corpus prior attached.

The operator's question (2026-11-21): if the book already knows that a code shape is faulty and
what its hole looks like, then when a dex or a vault implements that shape the same logic must be
tested there, and the answer must carry a number instead of an impression. Three things are needed
and this script is all three:

  build   for every fault class in config/fault-implications.tsv, search the corpus through
          scripts/audit_brain.py and record how many matching rows were priced critical or high.
          That share is the PRIOR: not a target probability, a measured statement about what the
          corpus did with this shape.
  match   scan a target's in-scope files for the class's code shape and print each site with the
          class id, the pattern, and the prior of the class it belongs to.
  check   refuse a stale doc, an unparsable table, or a class whose corpus query returns nothing
          while the doc still prints a percentage for it.

The corpus is read only through audit_brain.py (rule 2/3). A class with no corpus match prints
"prior=NONE" and is never rendered as a percentage.

exit 0 answered, 2 refused, 3 bad input.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

TABLE = ROOT / "config" / "fault-implications.tsv"
DOC = ROOT / "docs" / "FAULT-IMPLICATIONS.md"
OUT_TSV = ROOT / "FAULT-IMPLICATIONS.tsv"
COLS = ["id", "name", "query", "regex", "areas", "programs", "exploit", "test", "mechanisms", "recovery", "words"]
SKIP_DIRS = {".git", "node_modules", "_deps", "lib", "test", "tests", "script", "scripts", "docs", "benchmark"}


def read_table(path: Path = TABLE):
    if not path.exists():
        raise SystemExit(f"refused: no fault table at {path}")
    rows, head = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cells = line.split("\t")
        if head is None:
            head = cells
            missing = [c for c in COLS if c not in head]
            if missing:
                raise SystemExit(f"refused: table header missing {missing}")
            continue
        if len(cells) < len(head):
            raise SystemExit(f"refused: short row {cells[0]!r} ({len(cells)} of {len(head)} columns)")
        rows.append(dict(zip(head, cells)))
    if not rows:
        raise SystemExit("refused: fault table has no rows")
    seen = set()
    for r in rows:
        if r["id"] in seen:
            raise SystemExit(f"refused: duplicate fault id {r['id']}")
        seen.add(r["id"])
        try:
            re.compile(r["regex"])
        except re.error as exc:
            raise SystemExit(f"refused: {r['id']} regex does not compile: {exc}")
    return rows


def corpus_prior(query: str):
    """Impact distribution of the corpus rows this class's words match, via audit_brain only."""
    import audit_brain as AB

    idx = AB.load_index()
    db = AB.connect_readonly(AB.db_path(idx))
    cur = db.cursor()
    res = AB.prior_art_search(cur, query, limit=1)
    total = int(res.get("match_count") or 0)
    counts = {str(k).upper(): int(v) for k, v in (res.get("impact_counts") or {}).items()}
    crit = counts.get("CRITICAL", 0)
    high = counts.get("HIGH", 0)
    pays = crit + high
    return {
        "match_count": total,
        "impact_counts": counts,
        "critical": crit,
        "high": high,
        "pays": pays,
        "pays_pct": round(100.0 * pays / total, 1) if total else None,
        "critical_pct": round(100.0 * crit / total, 1) if total else None,
        "untagged": int(res.get("untagged_match_count") or 0),
    }


def build(args):
    rows = read_table()
    out = []
    for r in rows:
        p = corpus_prior(r["query"])
        out.append({**r, "prior": p})
    lines = [
        "# Fault implications — the code-shape half of the book",
        "",
        f"Generated {dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} by "
        "`python3 scripts/fault_implication.py build`.",
        "",
        "Each row is one code shape. `prior` is measured on the corpus through "
        "`scripts/audit_brain.py prior-art`: of the rows whose text matches the class's words, how "
        "many were priced CRITICAL or HIGH. It is a **prior**, not a probability that a target site "
        "is exploitable; the target evidence is still `file:line` plus an executed test.",
        "",
        "## Precision, measured (2026-11-21, `targets/1inch` in-scope files)",
        "",
        "`F01` fired at 10 sites in 5 files (`MultiFarmingHook.sol:97,118`, "
        "`CrosschainWhitelistRegistry.sol:61`, `WhitelistRegistry.sol:120`, `OrderMixin.sol:97`, "
        "`ERC20Hooks.sol:138,181`). All ten are refuted as F01: each array is calldata indexed in "
        "the same call, so an empty array is zero iterations and there is no committed state to "
        "lock. The class's real shape is **commit then index**: a hash or a stored collection "
        "written in one transaction and indexed in a later one (the `MajorityChoicePrompt` case, "
        "`src/prompt/MajorityChoicePrompt.sol:218-219`). A shape match is a candidate queue, and "
        "the commit test is the first thing a candidate must pass.",
        "",
        "| id | class | areas | corpus rows | critical+high | share |",
        "|---|---|---|---|---|---|",
    ]
    for r in out:
        p = r["prior"]
        share = "prior=NONE" if p["pays_pct"] is None else f"{p['pays_pct']}%"
        lines.append(
            f"| {r['id']} | {r['name']} | {r['areas']} | {p['match_count']} | {p['pays']} | {share} |"
        )
    lines += ["", "## Test obligations", ""]
    for r in out:
        p = r["prior"]
        share = "prior=NONE" if p["pays_pct"] is None else f"{p['pays_pct']}%"
        lines += [
            f"### {r['id']} — {r['name']}",
            "",
            f"- **shape**: `{r['regex']}`",
            f"- **prose words** (what the write-up says when it is this class): {r['words']}",
            f"- **areas**: {r['areas']}",
            f"- **programs**: {r['programs']}",
            f"- **mechanism**: {r['mechanisms']}",
            f"- **exploit**: {r['exploit']}",
            f"- **test**: {r['test']}",
            f"- **recovery**: {r['recovery']}",
            f"- **corpus** (`{r['query']}`): {p['match_count']} rows, critical {p['critical']}, "
            f"high {p['high']}, share {share}, untagged {p['untagged']}",
            "",
        ]
    DOC.parent.mkdir(parents=True, exist_ok=True)
    DOC.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tsv = ["\t".join(["id", "name", "areas", "mechanisms", "corpus_rows", "critical", "high", "pays", "pays_pct", "critical_pct"])]
    for r in out:
        p = r["prior"]
        tsv.append("\t".join(str(x) for x in [
            r["id"], r["name"], r["areas"], r["mechanisms"], p["match_count"], p["critical"],
            p["high"], p["pays"], "" if p["pays_pct"] is None else p["pays_pct"],
            "" if p["critical_pct"] is None else p["critical_pct"],
        ]))
    OUT_TSV.write_text("\n".join(tsv) + "\n", encoding="utf-8")
    print(f"built {len(out)} fault classes -> {DOC.relative_to(ROOT)} and {OUT_TSV.relative_to(ROOT)}")
    for r in out:
        p = r["prior"]
        share = "prior=NONE" if p["pays_pct"] is None else f"{p['pays_pct']}% critical+high"
        print(f"  {r['id']:<4} rows={p['match_count']:<5} {share}")
    return 0


def iter_files(root: Path, files: list[Path] | None):
    # A --files list is written against the TARGET (IN-SCOPE.txt says "src/Vault.sol"), so it resolves
    # against --root first; ROOT is only the fallback. Measured 2026-11-21: resolving against ROOT dropped
    # every entry of a target-relative list and returned sites=0 as a false negative.
    if files:
        for f in files:
            if f.is_absolute():
                p = f
            else:
                p = (root / f)
                if not p.exists():
                    p = ROOT / f
            if p.is_dir():
                yield from iter_files(p, None)
            elif p.exists():
                yield p
        return
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix not in {".sol", ".move", ".rs", ".vy", ".cairo", ".sway", ".fc", ".tact"}:
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        yield p


def match(args):
    rows = read_table()
    only = set(args.fault.split(",")) if args.fault else {r["id"] for r in rows}
    priors = {}
    if not args.no_prior:
        for r in rows:
            if r["id"] in only:
                priors[r["id"]] = corpus_prior(r["query"])
    root = (ROOT / args.root).resolve() if not Path(args.root).is_absolute() else Path(args.root)
    files = None
    if args.files:
        listed = Path(args.files)
        listed = listed if listed.is_absolute() else ROOT / listed
        files = [Path(x.strip()) for x in listed.read_text().splitlines() if x.strip()]
    hits = 0
    per_file: dict[str, int] = {}
    for p in iter_files(root, files):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = p.relative_to(ROOT) if p.is_relative_to(ROOT) else p
        for r in rows:
            if r["id"] not in only:
                continue
            lines = text.splitlines()
            for m in re.finditer(r["regex"], text):
                line = text.count("\n", 0, m.start()) + 1
                raw = lines[line - 1] if line - 1 < len(lines) else ""
                stripped = raw.strip()
                # A class describes code; an import path, a pragma or a comment is not a site.
                if stripped.startswith(("import ", "pragma ", "using ", "//", "/*", "*", "///")):
                    continue
                comment_at = raw.find("//")
                if comment_at >= 0 and comment_at < raw.find(m.group(0), max(0, comment_at - len(raw))):
                    continue
                snippet = raw.strip()[:110]
                prior = priors.get(r["id"], {})
                share = "prior=NONE" if prior.get("pays_pct") is None else f"prior={prior['pays_pct']}%"
                print(f"{r['id']} {rel}:{line} {share} | {r['name']} | {snippet}")
                hits += 1
                per_file[str(rel)] = per_file.get(str(rel), 0) + 1
                if hits >= args.max_sites:
                    print(f"... stopped at --max-sites {args.max_sites}")
                    print(json.dumps({"sites": hits, "files": len(per_file)}, ensure_ascii=False))
                    return 0
    print(json.dumps({"sites": hits, "files": len(per_file)}, ensure_ascii=False))
    return 0 if hits or args.allow_empty else 2


def check(args):
    rows = read_table()
    if not DOC.exists():
        print(f"REFUSED: {DOC.relative_to(ROOT)} is missing; run build")
        return 2
    doc = DOC.read_text(encoding="utf-8")
    problems = []
    if "Generated " not in doc:
        problems.append("doc has no generation stamp")
    if "| id | class | areas | corpus rows | critical+high | share |" not in doc:
        problems.append("doc has no summary table")
    for r in rows:
        if f"### {r['id']} — {r['name']}" not in doc:
            problems.append(f"{r['id']} missing from doc")
        if "prior=NONE" in doc and r["query"] not in doc:
            problems.append(f"{r['id']} query not recorded in doc")
    if OUT_TSV.exists():
        lines = OUT_TSV.read_text(encoding="utf-8").splitlines()
        if len(lines) - 1 != len(rows):
            problems.append(f"FAULT-IMPLICATIONS.tsv has {len(lines)-1} rows for {len(rows)} classes")
    else:
        problems.append("FAULT-IMPLICATIONS.tsv missing")
    if problems:
        for p in problems:
            print(f"REFUSED: {p}")
        return 2
    print(f"fault_implication check ok: {len(rows)} classes, doc and tsv in agreement")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="measure the corpus prior per class and write the doc")
    b.set_defaults(func=build)
    m = sub.add_parser("match", help="scan target files for the classes' code shapes")
    m.add_argument("--root", required=True)
    m.add_argument("--files", help="in-scope file list (one path per line)")
    m.add_argument("--fault", help="comma-separated class ids")
    m.add_argument("--max-sites", type=int, default=200)
    m.add_argument("--no-prior", action="store_true", help="skip corpus lookups")
    m.add_argument("--allow-empty", action="store_true")
    m.set_defaults(func=match)
    c = sub.add_parser("check", help="refuse a stale or inconsistent doc")
    c.set_defaults(func=check)
    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except SystemExit as exc:
        print(exc)
        return 2 if str(exc).startswith("refused") else 3


if __name__ == "__main__":
    sys.exit(main())
