#!/usr/bin/env python3
"""Refuse a coverage row whose citations do not resolve to real, in-scope code.

Two defects are invisible to eval.py and close_guard.py because both compare text:
a phantom path (the file does not exist, e.g. a library written one directory up)
and a phantom line (the citation names `file.sol:124` while the file has 62 lines,
usually because the row was read from a newer vendored copy). A judge cannot
reproduce either.

Target-agnostic: needs only <run>/IN-SCOPE.txt and the ledger, so it works for
every program and every language (Solidity, Rust, Move, Cairo, TypeScript, ...).

Refuses (exit 1):
  * `surface` that is not a real in-scope file;
  * a `path/file.ext:line` citation inside claim/attempt/invariant/impact whose
    file cannot be found, or whose line is past the end of the resolved file;
  * a `surface` without a line for a code file.
Reports as ambiguity, not as a failure: a short citation such as `src/utils.rs:20`
that matches several in-scope files (the row is still readable, the reader knows
the lane).
"""
import argparse
import csv
import json
import pathlib
import re
import sys

LEDGERS = ("COVERAGE.tsv", "ROWS.tsv")
TEXT_FIELDS = ("surface", "claim", "attempt", "invariant", "impact", "asset", "boundary")
CITE = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:sol|rs|js|ts|tsx|move|vy|cairo|sway|go|py)):(\d+)(?:-(\d+))?")


def norm(p):
    p = p.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p


def load_scope(run):
    p = run / "IN-SCOPE.txt"
    if not p.exists():
        return None
    out = []
    for line in p.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(norm(line))
    return out


def in_scope(cite, entries):
    """True when the cited path is one of the program's own listed files."""
    c = norm(cite)
    return any(c == e or c.endswith("/" + e) or e.endswith("/" + c) for e in entries)


def candidates(cite, entries):
    """Every in-scope file a cited path could mean (direct path first)."""
    c = norm(cite)
    direct = pathlib.Path(c)
    if direct.is_file() and in_scope(c, entries):
        return [direct]
    cparts = c.split("/")
    hits = []
    for e in entries:
        ep = e.split("/")
        if e == c or e.endswith("/" + c) or c.endswith("/" + e):
            hits.append(pathlib.Path(e))
        elif len(cparts) > 1 and ep[-len(cparts):] == cparts:
            hits.append(pathlib.Path(e))
    hits = [h for h in hits if h.is_file()]
    seen, out = set(), []
    for h in hits:
        k = h.as_posix()
        if k not in seen:
            seen.add(k)
            out.append(h)
    return out


def resolve(cite, entries):
    """(path, ambiguity) for a cited path; first candidate wins when ambiguous."""
    cands = candidates(cite, entries)
    if not cands:
        return None, 0
    return cands[0], len(cands)


def lines_of(path):
    try:
        return sum(1 for _ in open(path, "rb"))
    except OSError:
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=None)
    ap.add_argument("--auto", action="store_true", help="use the newest run under audits/ that has a ledger (keeps the gate target-agnostic)")
    ap.add_argument("--ledger", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-citations", action="store_true", help="check surfaces only")
    a = ap.parse_args()

    if a.auto and not a.run:
        cands = sorted(pathlib.Path("audits").glob("*/COVERAGE.tsv")) + sorted(pathlib.Path("audits").glob("*/ROWS.tsv"))
        cands = [c for c in cands if c.is_file()]
        if not cands:
            print("surface_check: --auto found no run ledger under audits/")
            return 2
        run = max(cands, key=lambda c: c.stat().st_mtime).parent
    elif a.run:
        run = pathlib.Path(a.run)
    else:
        print("surface_check: give --run <dir> or --auto")
        return 2
    entries = load_scope(run)
    if entries is None:
        print(f"surface_check: {run}/IN-SCOPE.txt missing -> REFUSED (no scope list, no check)")
        return 2
    ledger = pathlib.Path(a.ledger) if a.ledger else next((run / n for n in LEDGERS if (run / n).exists()), None)
    if ledger is None:
        print(f"surface_check: no ledger under {run}")
        return 2
    rows = list(csv.DictReader(ledger.open(), delimiter="\t"))
    unresolved, out_of_scope, no_line, bad_citation, ambiguous = [], [], [], [], []
    ncite = 0
    for r in rows:
        rid = r.get("id", "?")
        surf = (r.get("surface") or "").strip()
        if not surf:
            unresolved.append((rid, ""))
        else:
            path = surf.split(":")[0]
            if ":" not in surf and pathlib.Path(path).suffix in (".sol", ".rs", ".js", ".ts", ".move", ".vy"):
                no_line.append((rid, surf))
            resolved, amb = resolve(path, entries)
            if resolved is None:
                (out_of_scope if pathlib.Path(path).is_file() else unresolved).append((rid, surf))
            elif not pathlib.Path(resolved).is_file():
                unresolved.append((rid, f"{surf} (scope entry {resolved} missing on disk)"))
        if a.no_citations:
            continue
        for field in TEXT_FIELDS[1:]:
            for m in CITE.finditer(r.get(field) or ""):
                ncite += 1
                raw = m.group(1)
                if "_deps/" in raw or "/node_modules/" in raw:
                    continue  # a dependency cited as context, never a finding surface
                cands = candidates(raw, entries)
                if not cands:
                    if pathlib.Path(raw).is_file():
                        continue  # a workspace file outside the program list, cited as context
                    tail = norm(raw)
                    ctx = [q for q in pathlib.Path("targets").glob("*/" + tail) if q.is_file()]
                    if ctx or "_deps/" in tail or "/mocks/" in tail:
                        continue  # dependency/mock/deploy context, never a finding surface
                    bad_citation.append((rid, m.group(0), "file not found or not in scope"))
                    continue
                end = int(m.group(3) or m.group(2))
                if len(cands) > 1:
                    ambiguous.append((rid, m.group(0), f"{len(cands)} in-scope files match"))
                if int(m.group(2)) < 1 or not any(end <= lines_of(c) for c in cands):
                    longest = max((lines_of(c), c) for c in cands)
                    bad_citation.append((rid, m.group(0), f"line {end} past the end of every match (longest {longest[0]} lines: {longest[1]})"))
    result = {
        "ledger": str(ledger),
        "rows": len(rows),
        "in_scope_files": len(entries),
        "citations_checked": ncite,
        "unresolved_surface": unresolved,
        "out_of_scope_surface": out_of_scope,
        "surface_without_line": no_line,
        "bad_citation": bad_citation,
        "ambiguous_citation": ambiguous,
    }
    if a.json:
        print(json.dumps(result, indent=1))
    else:
        print(f"surface_check: {ledger} rows={len(rows)} in_scope={len(entries)} citations={ncite}")
        for key in ("unresolved_surface", "out_of_scope_surface", "surface_without_line", "bad_citation", "ambiguous_citation"):
            bad = result[key]
            label = "reported, not refused" if key == "ambiguous_citation" else "refused"
            print(f"  {key}: {len(bad)}" + ("" if key == "ambiguous_citation" else f" ({label})"))
            for item in bad[:12]:
                print("    " + "  ".join(str(x) for x in item))
    if a.check and (unresolved or out_of_scope or no_line or bad_citation):
        if not a.json:
            print("REFUSED: a row cites a surface or a line that does not resolve to in-scope code")
        return 1
    if not a.json:
        print("OK: every cited surface and line resolves to in-scope code")
    return 0


if __name__ == "__main__":
    sys.exit(main())
