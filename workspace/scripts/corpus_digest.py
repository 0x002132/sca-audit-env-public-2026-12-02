#!/usr/bin/env python3
"""corpus_digest — process every critical/high body into one logic line, without reading it here.

Measured 2026-11-21: the 11,645 critical/high bodies are 75,221,628 chars = ~23.5M tokens =
22.4 full 1.05M contexts. So "read all" cannot mean "print all": the machine reads every body,
extracts the fields that answer WHY it was paid, and writes one row per finding that the agent can
grep. The corpus is opened only through scripts/audit_brain.py corpus-batch (rule 2/3).

Per row it records: id, impact, language, the fault classes of config/fault-implications.tsv whose
shape the write-up describes, the mechanism ids reached through those classes, the impact section's
first 240 chars, and the title.

  build   write docs/CORPUS-DIGEST.tsv and print the distribution + lexicon coverage
  check   refuse a digest that does not cover every critical/high row
  show    print the digest row(s) for an id, a class, or a substring

exit 0 answered, 2 refused, 3 bad input.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import audit_brain as AB  # noqa: E402  the only door to the corpus

TABLE = ROOT / "config" / "fault-implications.tsv"
OUT = ROOT / "docs" / "CORPUS-DIGEST.tsv"
IMPACTS = {"CRITICAL", "HIGH"}
IMPACT_HEAD = re.compile(r"^\s*(?:#+\s*)?(impact|vulnerability details|root cause|risk)\b", re.I)


def fault_classes():
    rows = []
    for line in TABLE.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("id\t"):
            continue
        c = line.split("\t")
        if len(c) < 10:
            continue
        words = c[10].split("|") if len(c) > 10 and c[10] else []
        rows.append({"id": c[0], "name": c[1], "regex": re.compile(c[3]), "mech": c[8],
                     "words": [w.lower() for w in words if w]})
    return rows


def denoise(text: str) -> str:
    """Some corpus bodies were extracted character-by-character ("T h e   S t a k i n g").
    Collapse each such run so the digest line is readable and greppable."""
    out = []
    for part in re.split(r"\s{2,}", text):
        toks = part.split(" ")
        if len(toks) >= 3 and sum(1 for t in toks if len(t) <= 1) / len(toks) > 0.6:
            out.append("".join(toks))
        else:
            out.append(part)
    text = " ".join(x for x in out if x)
    for _ in range(3):
        text = re.sub(r"\b(\w) (?=\w\b)", r"\1", text)
    return text


def impact_snippet(body: str) -> str:
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if IMPACT_HEAD.match(line) and len(line.strip()) < 40:
            rest = [x.strip() for x in lines[i + 1:i + 8] if x.strip()]
            if rest:
                return denoise(" ".join(" ".join(rest)))[:240]
    para = [x.strip() for x in lines[:12] if x.strip()]
    return denoise(" ".join(" ".join(para)))[:240]


def classes_for(body: str, classes) -> list[str]:
    """Prose words, not code regexes: a body is a write-up, and a snippet's division would
    otherwise put every report in the rounding class (measured: F04 fired 10,272 of 11,645)."""
    low = body.lower()
    return [c["id"] for c in classes if any(w in low for w in c["words"])]


def build(args):
    classes = fault_classes()
    idx = AB.load_index()
    db = AB.connect_readonly(AB.db_path(idx))
    cur = db.cursor()
    max_id = int(cur.execute("SELECT COALESCE(MAX(id),0) FROM findings").fetchone()[0])
    after, rows, per_class, per_lang = 0, 0, {}, {}
    hits_by_impact = {"CRITICAL": [0, 0], "HIGH": [0, 0]}
    tmp = OUT.with_suffix(".tsv.tmp")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("id\timpact\tlanguage\tclasses\tmechanisms\timpact_line\ttitle\n")
        while True:
            page = AB.corpus_batch(cur, after_id=after, limit=100, max_id=max_id)
            recs = page.get("records") or []
            if not recs:
                break
            for r in recs:
                impact = str(r.get("impact") or "").upper()
                if impact not in IMPACTS:
                    continue
                body = r.get("content") or ""
                got = classes_for(body, classes)
                mech = sorted({m for c in classes if c["id"] in got for m in c["mech"].split(",") if m})
                lang = " ".join(str(r.get("languages") or "").split()) or "unknown"
                title = " ".join(str(r.get("title") or "").split())
                line = " ".join(impact_snippet(body).replace("\t", " ").replace("\n", " ").split())[:240]
                f.write("\t".join([str(r["finding_id"]), impact, lang, ",".join(got) or "-",
                                   ",".join(mech) or "-", line, title]) + "\n")
                rows += 1
                hits_by_impact[impact][1] += 1
                if got:
                    hits_by_impact[impact][0] += 1
                for g in got:
                    per_class[g] = per_class.get(g, 0) + 1
                per_lang[lang] = per_lang.get(lang, 0) + 1
            after = int(page.get("next_after_id") or 0)
            if not page.get("has_more"):
                break
    db.close()
    tmp.replace(OUT)
    summary = {
        "rows": rows,
        "classes": dict(sorted(per_class.items(), key=lambda kv: -kv[1])),
        "languages": dict(sorted(per_lang.items(), key=lambda kv: -kv[1])[:8]),
        "coverage": {k: v[0] for k, v in hits_by_impact.items()},
        "rate": {k: (round(100.0 * v[0] / v[1], 1) if v[1] else None) for k, v in hits_by_impact.items()},
    }
    (ROOT / "config" / "corpus-digest.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"corpus_digest: {rows} rows -> {OUT.relative_to(ROOT)}")
    print("class coverage: " + ", ".join(f"{k}={v}" for k, v in summary["classes"].items()))
    print("matched at least one class: " + ", ".join(
        f"{k} {hits_by_impact[k][0]}/{hits_by_impact[k][1]} ({summary['rate'][k]}%)" for k in hits_by_impact))
    return 0


def check(args):
    if not OUT.exists():
        print(f"REFUSED: {OUT.relative_to(ROOT)} missing; run build")
        return 2
    n = sum(1 for _ in OUT.open(encoding="utf-8")) - 1
    summary_path = ROOT / "config" / "corpus-digest.json"
    if not summary_path.exists():
        print("REFUSED: config/corpus-digest.json missing")
        return 2
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if n != summary.get("rows"):
        print(f"REFUSED: digest has {n} rows, summary says {summary.get('rows')}")
        return 2
    if n != 11645:
        print(f"REFUSED: digest covers {n} rows, corpus has 11,645 critical/high")
        return 2
    print(f"corpus_digest check ok: {n} rows, {len(summary.get('classes', {}))} fault classes seen")
    return 0


def show(args):
    if not OUT.exists():
        print("REFUSED: run build first")
        return 2
    pat = re.compile(args.match) if args.match else None
    shown = 0
    for line in OUT.open(encoding="utf-8"):
        if line.startswith("id\t"):
            continue
        c = line.rstrip("\n").split("\t")
        if args.id and c[0] != str(args.id):
            continue
        if args.fault and args.fault not in c[3].split(","):
            continue
        if pat and not pat.search(line):
            continue
        print(" | ".join([c[0], c[1], c[2], c[3], c[4], c[5][:150], c[6][:90]]))
        shown += 1
        if shown >= args.limit:
            break
    if not shown:
        seen = set()
        for line in OUT.open(encoding="utf-8"):
            if line.startswith("id\t"):
                continue
            cells = line.rstrip("\n").split("\t")
            if len(cells) > 3:
                seen.update(c for c in cells[3].split(",") if c)
        print(f"REFUSED exit=2: no digest row matches the filter; digest covers classes={','.join(sorted(seen)) or 'none'} "
              f"(docs/CORPUS-DIGEST.tsv); rebuild with `python3 scripts/corpus_digest.py build` after the fault table grows")
        return 2
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.set_defaults(func=build)
    c = sub.add_parser("check"); c.set_defaults(func=check)
    s = sub.add_parser("show")
    s.add_argument("--id", type=int)
    s.add_argument("--fault", help="e.g. F01")
    s.add_argument("--match", help="regex over the whole row")
    s.add_argument("--limit", type=int, default=10)
    s.set_defaults(func=show)
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
