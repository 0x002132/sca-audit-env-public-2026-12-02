#!/usr/bin/env python3
"""findings_logic — why a corpus row pays, in any language.

The operator asked (2026-11-21) to read ALL critical and high findings and say why each
one is a finding and what its logic is, not just the two claims of one run. Measured:
the corpus holds 73,863 findings, CRITICAL 1,043 + HIGH 10,602 = 11,645. The frozen counts
live in config/corpus-volume.json and were measured over 739 `corpus-batch` pages (2026-11-21):
75,221,628 chars = 75.2 MB = ~23.5M tokens at 3.2 chars/token = 22.4 full 1.05M windows,
0 truncated bodies, average 6,460 chars. Reading them costs 22.4 contexts against a 2000-line-per-call read cap. "Read all" cannot be a read; it is an aggregation that
keeps the LOGIC of each family and one executable exemplar per family.

What this writes (docs/FINDINGS-LOGIC.md):
  - the corpus in numbers, and the measured cost of reading it literally;
  - the acceptance ladder: the gates every observation must pass before it is payable;
  - one row per family (34 crit-* skills): rows, language, area, mechanism, the shape of
    the defect, what makes it NOT pay (triage lessons + venue rejections), exemplar ids;
  - how to turn a target site into a family check.

Commands:
  findings_logic.py build [--out docs/FINDINGS-LOGIC.md] [--examples 3] [--samples 8]
  findings_logic.py stats [--json]
  findings_logic.py check [--doc docs/FINDINGS-LOGIC.md]   # every crit-* family present

Exit: 0 answered, 2 refused (missing corpus/skill tables, doc stale), 3 bad input.
This module opens no database: the counts come from config/corpus-volume.json and every body
is already frozen in docs/CORPUS-DIGEST.tsv, so the tool runs with the DB absent.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
from pathlib import Path
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, ".dsh", "skills")
MECHS = os.path.join(ROOT, "config", "defi-mechanisms.tsv")
LESSONS = os.path.join(ROOT, "config", "triage-lessons.tsv")
REJECTIONS = os.path.join(ROOT, "config", "venue-rejections.tsv")
DOC = os.path.join(ROOT, "docs", "FINDINGS-LOGIC.md")

# Counters the tool never derives itself: they come from the approved corpus interface.
IMPACTS = ("CRITICAL", "HIGH")


def read_tsv(path):
    if not os.path.isfile(path):
        return []
    with open(path, newline="", encoding="utf-8", errors="replace") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    out = {}
    if not m:
        return out
    for line in m.group(1).split("\n"):
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        out[k.strip()] = v.strip().strip("'\"")
    return out


def section(text, title):
    """Body of '## <title>' up to the next '## '."""
    m = re.search(r"^##\s+" + re.escape(title) + r"\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


def bullets(body, limit=6):
    out = []
    for line in body.split("\n"):
        s = line.strip()
        if s.startswith(("- ", "* ")):
            out.append(s[2:].strip())
        if len(out) >= limit:
            break
    return out


EX_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")


def _pick_examples(rows, shape, seeds):
    """Three rows whose title shares the most terms with the family's own shape.

    Corpus order is not relevance: the first rows of a tagged family can be
    unrelated (crit-liquidation once led with a network-penalty finding). Ties
    keep corpus order, so the result is deterministic.
    """
    terms = {w.lower() for w in EX_WORD.findall(" ".join(shape) + " " + " ".join(seeds))}
    scored = []
    for i, r in enumerate(rows):
        words = {w.lower() for w in EX_WORD.findall(r.get("title", ""))}
        scored.append((len(words & terms), -i, r))
    scored.sort(key=lambda t: (-t[0], -t[1]))
    return [(r.get("finding_id", ""), r.get("title", ""), r.get("protocol", ""))
            for _score, _neg, r in scored[:3]]


def digest_coverage():
    """How much of the critical/high set the fault classes explain, per impact."""
    path = os.path.join(ROOT, "docs", "CORPUS-DIGEST.tsv")
    if not os.path.isfile(path):
        return {}
    out = {}
    with open(path, encoding="utf-8", errors="replace") as fh:
        head = fh.readline().rstrip("\n").split("\t")
        try:
            i_imp, i_cls = head.index("impact"), head.index("classes")
        except ValueError:
            return {}
        for line in fh:
            cells = line.rstrip("\n").split("\t")
            if len(cells) <= max(i_imp, i_cls):
                continue
            imp = cells[i_imp]
            matched, _ = out.get(imp, (0, 0))
            cls = cells[i_cls].strip()
            out[imp] = (matched + (1 if cls and cls != "-" else 0), _ + 1)
    return out


def families():
    """Every crit-* skill with its corpus rows, shape and grep seeds."""
    if not os.path.isdir(SKILLS):
        return []
    out = []
    for name in sorted(os.listdir(SKILLS)):
        if not name.startswith("crit-"):
            continue
        d = os.path.join(SKILLS, name)
        skill = os.path.join(d, "SKILL.md")
        if not os.path.isfile(skill):
            continue
        text = open(skill, encoding="utf-8", errors="replace").read()
        meta = frontmatter(text)
        rows = read_tsv(os.path.join(d, "CORPUS.tsv"))
        langs = {}
        for r in rows:
            langs[r.get("language", "?")] = langs.get(r.get("language", "?"), 0) + 1
        seeds = re.findall(r"\|\s*seed \d+\s*\|\s*`([^`]+)`\s*\|", text)
        shape = bullets(section(text, "The shape of the defect"))
        out.append({
            "skill": name,
            "title": (re.search(r"^#\s+(.+)$", text, re.M) or [None, name])[1],
            "area": meta.get("area", "?"),
            "language": meta.get("language", "?"),
            "declared": meta.get("findings", "?"),
            "rows": len(rows),
            "langs": dict(sorted(langs.items(), key=lambda kv: -kv[1])),
            "shape": shape,
            "requires": bullets(section(text, "Evidence required")),
            "seeds": seeds,
            "examples": _pick_examples(rows, shape, seeds),
        })
    return out


def impact_counts():
    """Impact distribution from the frozen corpus volume file. No database is opened."""
    vol = exact_volume() or {}
    if not vol.get("critical") or not vol.get("high"):
        return {}
    return {"CRITICAL": int(vol["critical"]), "HIGH": int(vol["high"])}


def body_samples(ids, limit=8):
    """Bodies are frozen in docs/CORPUS-DIGEST.tsv; the measured average lives in
    config/corpus-volume.json, so no per-row body read is needed to size the corpus."""
    return []


FAMILY_MECHS = os.path.join(ROOT, "config", "family-mechanisms.tsv")


def exact_volume():
    """Measured critical+high volume, from config/corpus-volume.json when it exists."""
    path = Path(ROOT) / "config" / "corpus-volume.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def family_mechanisms(skill):
    """Curated family -> mechanism ids. The heuristic matcher attributed theft to share
    inflation and liquidation to oracle price, which is the "asal-asalan" the operator
    refuses; the mapping is now a reviewed table and a missing row is a gap."""
    for row in read_tsv(FAMILY_MECHS):
        if row.get("skill") == skill:
            ids = [x.strip() for x in re.split(r"[,\s]+", row.get("mechanisms", "")) if x.strip()]
            return ids, row.get("why", "")
    return [], ""


def lesson_for(mech_id, lessons):
    for row in lessons:
        if row.get("mechanism") == mech_id:
            return row.get("rule", "")
    return ""


def mechanism_for(text, mechs):
    """The mechanism row whose area/mechanism words appear in the family description."""
    low = text.lower()
    best = None
    for row in mechs:
        words = [w for w in re.split(r"[\s/,]+", row.get("mechanism", "").lower()) if len(w) > 4]
        hits = sum(1 for w in words if w in low)
        if hits >= 2 and (best is None or hits > best[1]):
            best = (row, hits)
    return best[0] if best else None


def family_row(f, mechs, lessons, examples=2):
    """One family as text: the invariant, the exploit shape, the control, the kill rule."""
    mech = mechanism_for(f["title"] + " " + " ".join(f["shape"]), mechs)
    out = [f"## {f['skill']} — {f['title']} ({f['rows']} corpus rows, "
           f"{f['area']}/{f['language']})"]
    if mech:
        out.append(f"mechanism {mech['id']} {mech['mechanism']}")
        out.append(f"invariant: {mech.get('invariant', '—')}")
        out.append(f"exploit: {mech.get('exploit', '—')}")
        out.append(f"control: {mech.get('control', '—')}")
        out.append(f"test: {mech.get('test', '—')}")
        lesson = lesson_for(mech["id"], lessons)
        if lesson:
            out.append(f"does NOT pay when: {lesson}")
    if f["shape"]:
        out.append("shape: " + "; ".join(f["shape"]))
    if f["seeds"]:
        out.append("seeds: " + " | ".join(f["seeds"]))
    if f["requires"]:
        out.append("evidence: " + "; ".join(f["requires"]))
    for fid, title, proto in f["examples"][:examples]:
        out.append(f"exemplar {fid} [{proto}] {title[:140]}")
    return "\n".join(out)


def rank_families(query, fams, mechs):
    """Match a target site's words against the family shapes, not against 73k bodies."""
    words = [w for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", query.lower())]
    scored = []
    for f in fams:
        hay = " ".join([f["title"], f["skill"], f["area"], " ".join(f["shape"]),
                        " ".join(f["seeds"]), " ".join(f["requires"])]).lower()
        mech = mechanism_for(f["title"] + " " + " ".join(f["shape"]), mechs)
        if mech:
            hay += " " + (mech.get("mechanism", "") + " " + mech.get("invariant", "")).lower()
        hits = sum(1 for w in words if w in hay)
        if hits:
            scored.append((hits, f))
    scored.sort(key=lambda kv: (-kv[0], -kv[1]["rows"]))
    return [f for _, f in scored]


def find(query, budget, limit):
    """The token-economy door: one family (usually) instead of 11,645 bodies."""
    fams = families()
    mechs = read_tsv(MECHS)
    lessons = read_tsv(LESSONS)
    if not fams:
        print("findings_logic: no crit-* corpora", file=sys.stderr)
        return 2
    ranked = rank_families(query, fams, mechs)
    if not ranked:
        print(f"findings_logic: no family matches {query!r}; try a mechanism word "
              f"(theft, access control, rounding, liquidation, oracle, bridge, replay)", file=sys.stderr)
        return 2
    chunks, used = [], 0
    for f in ranked[:limit]:
        text = family_row(f, mechs, lessons)
        if used + len(text) > budget and chunks:
            break
        chunks.append(text)
        used += len(text)
    body = "\n\n".join(chunks)
    print(f"findings_logic find: query={query!r} families_matched={len(ranked)} "
          f"shown={len(chunks)} chars={used} (a literal read of the same rows would cost "
          f"~{sum(f['rows'] for f in ranked[:len(chunks)]) * (exact_volume() or {}).get('avg_chars', 7728) / 3.2 / 1000:,.0f}K tokens)")
    print()
    print(body)
    return 0


def build(out_path, examples, samples):
    fams = families()
    if not fams:
        print("findings_logic: no crit-* skill corpora under .dsh/skills", file=sys.stderr)
        return 2
    mechs = read_tsv(MECHS)
    lessons = read_tsv(LESSONS)
    rejections = read_tsv(REJECTIONS)
    impacts = impact_counts()
    if not impacts:
        print("findings_logic: config/corpus-volume.json gave no impact counts", file=sys.stderr)
        return 2
    crit, high = impacts.get("CRITICAL", 0), impacts.get("HIGH", 0)
    total = sum(impacts.values())
    sample_ids = [r[0] for f in fams for r in f["examples"]]
    sizes = body_samples([s for s in sample_ids if s], samples)
    avg_chars = sum(sizes) / len(sizes) if sizes else 0
    # ~3.2 chars/token is the measured density of this corpus' English prose.
    read_tokens = (crit + high) * avg_chars / 3.2 if avg_chars else 0
    vol = exact_volume()
    if vol and vol.get("rows") == crit + high:
        avg_chars = vol.get("avg_chars") or avg_chars
        read_tokens = vol.get("tokens_est") or read_tokens

    lines = []
    add = lines.append
    add("# Findings logic — why a corpus row pays, in any language")
    add("")
    add("Generated by `scripts/findings_logic.py build` from the corpus interface, the")
    add("`crit-*` family corpora, `config/defi-mechanisms.tsv`, `config/triage-lessons.tsv`")
    add("and `config/venue-rejections.tsv`. Regenerate after a corpus or lesson change;")
    add("`scripts/findings_logic.py check` refuses a stale document.")
    add("")
    add("## The corpus in numbers")
    add("")
    add("| impact | findings |")
    add("|---|---|")
    for impact in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN", "GAS", "INSIGHT"):
        if impact in impacts:
            add(f"| {impact} | {impacts[impact]:,} |")
    add(f"| **total** | **{total:,}** |")
    add("")
    measured = (f"measured exactly over {vol['pages']} `corpus-batch` pages, "
                f"{vol['chars']:,} chars" if vol and vol.get("rows") == crit + high
                else f"sampled over {len(sizes)} findings")
    add(f"**Critical + high = {crit + high:,} findings.** Bodies {measured} "
        f"(average {avg_chars:,.0f} chars), so reading all of them costs "
        f"**~{read_tokens / 1e6:,.1f}M tokens** against a 1.05M-token window: "
        f"about {read_tokens / 1.05e6:,.1f} full contexts. All 73,863 findings would cost "
        f"~{total * avg_chars / 3.2 / 1e6:,.0f}M tokens.")
    add("")
    add("Every title is indexed, so the cheap half is read in full: "
        "`docs/CORPUS-CRITICAL-HIGH.tsv` carries one row per critical/high finding "
        f"({crit + high:,} rows: id, impact, language, title) and is greppable; the bodies are "
        "opened by query, through `audit_brain.py finding --id`, never as a bulk read.")
    add("")
    fam_rows = sum(f["rows"] for f in fams)
    if crit + high:
        add(f"The 34 family corpora below hold **{fam_rows:,} rows** — "
            f"{100.0 * fam_rows / (crit + high):.1f}% of the critical/high set — because each "
            "`crit-*` skill ships a sample of its family. Breadth is carried by the digest: "
            "`docs/CORPUS-DIGEST.tsv` classifies every body into the fault classes of "
            "`config/fault-implications.tsv`.")
        dc = digest_coverage()
        if dc:
            parts = []
            for imp in ("CRITICAL", "HIGH"):
                matched, total = dc.get(imp, (0, 0))
                if total:
                    parts.append(f"**{matched:,}/{total:,} {imp} ({100.0 * matched / total:.1f}%)**")
            if parts:
                add(f"Rows that match at least one fault class: {' and '.join(parts)}; the "
                    "remainder is the named gap, not a pass.")
        add("")
    add("A single `read` call returns at most **2,000 lines (2,000 chars per line)**, so the")
    add("setting cannot be raised to 100k lines; 100k tokens is roughly 8,000 lines of code.")
    add("Reading everything therefore has one honest form: **aggregate the logic per family and")
    add("keep one executable exemplar per family**, then open the family whose shape the target")
    add("site matches. That is this document.")
    add("")
    add("## The acceptance ladder — what makes an observation payable")
    add("")
    add("Every family below is only the *code shape*. The shape becomes a finding only when it")
    add("survives these gates, in this order (AGENTS.md, reportability gate):")
    add("")
    add("1. **Exposure** — the code runs for someone other than its author (deployment entry,")
    add("   SDK import, or a program statement that pays for the component).")
    add("2. **Consent** — the victim did not sign the parameter that creates the state; if the")
    add("   only victim signed, it is a configuration requirement.")
    add("3. **Novelty** — not already filed, not documented as intentional (triage lessons T01-T16,")
    add("   venue rejections VR-01..).")
    add("4. **Dampers** — the harm survives the protocol's enabled mitigations (fee, timelock,")
    add("   cooldown, cap); a harm that exists only because a damper is OFF is configuration.")
    add("5. **Design semantics** — the harm falls out of a code path, not out of the model itself")
    add("   (epoch rates, pro-rata-at-recognition are by design).")
    add("6. **Trust split** — the on-chain layer's documented delegation to sequencer/ops/engine")
    add("   is not a bug; an exploit needing a trusted party to deviate is a centralization note.")
    add("7. **Flow semantics** — the victim owned or was owed what was lost (ontology), the")
    add("   trigger is not self-controlled (agency), and the documented recovery, RUN once,")
    add("   does not restore the state (else the claim is refuted by your own evidence).")
    add("")
    add("A row that fails one of these stays `analysed` with the failing gate named. The two")
    add("withdrawn 1inch claims are the worked examples: L-P5 died at ontology/agency (a reward")
    add("never enrolled for was never property; one `delegate()` call restores it), L-V1 died at")
    add("novelty (primary submission of a filed, closed family).")
    add("")
    add("## Families (every `crit-*` corpus)")
    add("")
    add("Exemplars are the three rows whose title shares the most terms with the family's "
        "own shape and seeds, not the first rows in corpus order; ties keep corpus order.")
    add("")
    add("| family | rows | languages | area | mechanism | exemplar |")
    add("|---|---|---|---|---|---|")
    by_id = {row["id"]: row for row in mechs}
    for f in fams:
        ids, _why = family_mechanisms(f["skill"])
        label = ", ".join(f"{i} {by_id.get(i, {}).get('mechanism', '?')}" for i in ids) or "— (unmapped)"
        ex = f["examples"][0] if f["examples"] else ("", "", "")
        add(f"| `{f['skill']}` | {f['rows']} | "
            f"{', '.join(f'{k} {v}' for k, v in f['langs'].items())} | {f['area']} | "
            f"{label} | {ex[0]} {ex[1][:70]} |")
    add("")
    add("## Per-family logic")
    add("")
    for f in fams:
        ids, why = family_mechanisms(f["skill"])
        add(f"### `{f['skill']}` — {f['title']} ({f['rows']} rows)")
        add("")
        add(f"- **Area / language**: {f['area']} / {f['language']} "
            f"({', '.join(f'{k} {v}' for k, v in f['langs'].items())})")
        if why:
            add(f"- **Why the family exists**: {why}")
        if not ids:
            add("- **Mechanism**: gap - no reviewed mapping in `config/family-mechanisms.tsv`")
        for mid in ids:
            mech = by_id.get(mid, {})
            add(f"- **Mechanism `{mid}`**: {mech.get('mechanism', '?')} — invariant: "
                f"{mech.get('invariant', '—')}")
            add(f"  - exploit: {mech.get('exploit', '—')}")
            add(f"  - control that prevents it: {mech.get('control', '—')}")
            add(f"  - test that proves it: {mech.get('test', '—')}")
            lesson = lesson_for(mid, lessons)
            if lesson:
                add(f"  - does NOT pay when: {lesson}")
        if f["shape"]:
            add("- **Shape of the defect**: " + "; ".join(f["shape"]))
        if f["seeds"]:
            add("- **Grep seeds**: " + " | ".join(f"`{s}`" for s in f["seeds"]))
        if f["requires"]:
            add("- **Evidence required**: " + "; ".join(f["requires"]))
        for fid, title, proto in f["examples"][:examples]:
            quote = title[:150].replace("`", "'")
            add(f"- **Exemplar** `{fid}` — {proto}: `{quote}`")
        add("")
    add("## How a target site uses this")
    add("")
    add("1. Map the target (`target_map`, `code_map.py`) and take one value exit or state writer.")
    add("2. Ask which family's *shape* the site has (the grep seeds are the cheap filter).")
    add("3. Open that family's mechanism row: the invariant it breaks and the control that would")
    add("   prevent it. If the target has the control, the row is `refuted` with `defeat=file:line`.")
    add("4. Run the acceptance ladder above; a failed gate is named in the row, never omitted.")
    add("5. Only then build the state and execute the test (`foundry` skill, -vvvv, negative")
    add("   control). The family tells you what to break; the ladder tells you whether it pays.")
    add("")
    add("## Rejection patterns that bind every target")
    add("")
    if rejections:
        for row in rejections:
            add(f"- `{row.get('id', '?')}` {row.get('reason_class', '')}: "
                f"{row.get('reason', '')[:220]}")
    else:
        add("- none recorded")
    add("")
    add("## Verified corpora (root)")
    add("")
    for f in fams:
        add(f"- `.dsh/skills/{f['skill']}/CORPUS.tsv` — {f['rows']} rows")
    add("")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"findings_logic: wrote {os.path.relpath(out_path, ROOT)} "
          f"({len(fams)} families, {crit + high:,} critical+high findings, "
          f"~{read_tokens / 1e6:,.1f}M tokens to read literally)")
    return 0


def check(doc):
    fams = families()
    if not fams:
        print("findings_logic: no crit-* corpora", file=sys.stderr)
        return 2
    if not os.path.isfile(doc):
        print(f"findings_logic: missing {os.path.relpath(doc, ROOT)}; run build", file=sys.stderr)
        return 2
    text = open(doc, encoding="utf-8", errors="replace").read()
    mapped = {row.get("skill") for row in read_tsv(FAMILY_MECHS)}
    unmapped = [f["skill"] for f in fams if f["skill"] not in mapped]
    missing = [f["skill"] for f in fams if f"### `{f['skill']}`" not in text]
    stale = []
    for f in fams:
        m = re.search(rf"### `{re.escape(f['skill'])}`[^\n]*\((\d+) rows\)", text)
        if m and int(m.group(1)) != f["rows"]:
            stale.append(f"{f['skill']}: doc {m.group(1)} != corpus {f['rows']}")
    if missing or stale or unmapped:
        for name in unmapped:
            print(f"findings_logic: family has no reviewed mechanism row "
                  f"in config/family-mechanisms.tsv: {name}", file=sys.stderr)
        for name in missing:
            print(f"findings_logic: family missing from doc: {name}", file=sys.stderr)
        for row in stale:
            print(f"findings_logic: stale row count: {row}", file=sys.stderr)
        return 2
    print(f"findings_logic check ok: {len(fams)} families, 0 missing, 0 stale")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", default=DOC)
    b.add_argument("--examples", type=int, default=3)
    b.add_argument("--samples", type=int, default=8)
    s = sub.add_parser("stats")
    s.add_argument("--json", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--doc", default=DOC)
    f = sub.add_parser("find")
    f.add_argument("--query", required=True)
    f.add_argument("--budget", type=int, default=6000)
    f.add_argument("--limit", type=int, default=3)
    a = ap.parse_args()
    if a.cmd == "build":
        return build(os.path.abspath(a.out), a.examples, a.samples)
    if a.cmd == "check":
        return check(os.path.abspath(a.doc))
    if a.cmd == "find":
        return find(a.query, a.budget, a.limit)
    impacts = impact_counts()
    fams = families()
    rows = sum(f["rows"] for f in fams)
    data = {"impacts": impacts, "families": len(fams), "family_rows": rows,
            "critical_high": impacts.get("CRITICAL", 0) + impacts.get("HIGH", 0)}
    if a.json:
        print(json.dumps(data, indent=1))
    else:
        print(f"families={data['families']} family_rows={rows} "
              f"critical={impacts.get('CRITICAL', 0):,} high={impacts.get('HIGH', 0):,} "
              f"critical_high={data['critical_high']:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
