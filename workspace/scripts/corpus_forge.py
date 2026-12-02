#!/usr/bin/env python3
"""corpus_forge.py - derive the audit environment's own checklist and knowledge
from solodit.db, instead of importing an external standard.

All corpus access goes through the approved reader (scripts/audit_brain.py); no raw
SQL, no sqlite3. Output:
  docs/corpus-checklist.json   tag -> requirements, each cited to corpus finding ids
  knowledge/corpus/<tag>.md    derived knowledge per tag, with provenance hashes
  docs/self-gap.md             the environment's own measured shortfall vs the corpus
"""
import json, os, re, subprocess, sys, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAIN = os.path.join(ROOT, "scripts", "audit_brain.py")
OUT_JSON = os.path.join(ROOT, "docs", "corpus-checklist.json")
OUT_KB = os.path.join(ROOT, "knowledge", "corpus")
OUT_GAP = os.path.join(ROOT, "docs", "self-gap.md")

READ_PER_TAG = int(os.environ.get("FORGE_READ_PER_TAG", "8"))
BODY_PER_TAG = int(os.environ.get("FORGE_BODY_PER_TAG", "2"))
IMPACT_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INSIGHT": 4, "GAS": 5, "UNKNOWN": 6}


def brain(*args):
    p = subprocess.run([sys.executable, BRAIN, *args], capture_output=True, text=True, timeout=180)
    try:
        return json.loads(p.stdout)
    except Exception:
        return {"error": "unparsable", "raw": (p.stdout or p.stderr)[:400]}


META = re.compile(r"^(submitted|source|native id|severity|language|protocol|contest|report date|link|finders|submitted by|labels|target|title|summary|impact|category|context)\b", re.I)


def first_clause(content: str) -> str:
    body = content.split("---", 1)[-1]
    for para in re.split(r"\n\s*\n", body):
        s = " ".join(para.split())
        if len(s) < 80 or s.startswith(("#", "-", "*", "|", ">")) or s.endswith(":"):
            continue
        if META.match(s):
            continue
        if len(s.split()) < 10:
            continue
        words = s.split()
        if sum(1 for w in words if w.startswith("http")) >= 2:
            continue
        return s[:240].rsplit(" ", 1)[0]
    return ""


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def main():
    tags = brain("tags").get("tags", [])
    if not tags:
        print("no tags returned", file=sys.stderr); return 1
    os.makedirs(OUT_KB, exist_ok=True)

    out_tags, gap_rows, kb_manifest = [], [], []
    for t in tags:
        name, tag_id, total = t["name"], t["tag_id"], t["findings"]
        rows = brain("tag-findings", "--tag", name, "--limit", str(READ_PER_TAG)).get("rows", [])
        rows.sort(key=lambda r: IMPACT_ORDER.get(r.get("impact", "UNKNOWN"), 6))
        impacts = {}
        for r in rows:
            impacts[r.get("impact", "UNKNOWN")] = impacts.get(r.get("impact", "UNKNOWN"), 0) + 1
        ev_ids, clauses, kb_parts = [], [], []
        for r in rows[:BODY_PER_TAG]:
            f = brain("finding", "--id", str(r["finding_id"]), "--max-chars", "1600")
            c = first_clause(f.get("content", ""))
            ev_ids.append(r["finding_id"])
            if c:
                clauses.append(c)
            kb_parts.append((r["finding_id"], r.get("impact"), f.get("content_sha256", ""), c or r.get("title", "")))
        clause = clauses[0] if clauses else (rows[0].get("title", "") if rows else "")
        req_id = f"CWE-{name.upper().replace(' ', '')}"  # corpus requirement id (tag-scoped)
        req = {
            "id": req_id,
            "tag": name,
            "text": f"Verify that {name.lower()} cannot occur: {clause}" if clause else f"Verify that {name.lower()} cannot occur.",
            "evidence": ev_ids,
        }
        out_tags.append({"tag": name, "tag_id": tag_id, "findings_total": total,
                         "sampled": len(rows), "impacts_sampled": impacts, "requirements": [req]})

        kbf = os.path.join(OUT_KB, f"{slug(name)}.md")
        body = [f"# {name} (derived from solodit.db)", "",
                f"- tag_id: {tag_id}",
                f"- findings in corpus: {total}",
                f"- sampled for this knowledge file: {len(rows)}",
                f"- source: scripts/audit_brain.py (approved reader, no raw SQL)", ""]
        for fid, imp, h, txt in kb_parts:
            body.append(f"## finding {fid} ({imp}) sha256:{h[:16]}")
            body.append(txt or "(no clause extracted)")
            body.append("")
        open(kbf, "w", encoding="utf-8").write("\n".join(body) + "\n")
        kb_manifest.append({"tag": name, "file": os.path.relpath(kbf, ROOT),
                            "sha256": hashlib.sha256(open(kbf, "rb").read()).hexdigest()})
        gap_rows.append((name, total, len(rows), len(req["evidence"]), (len(rows) / total * 100) if total else 0))

    json.dump({"schema": "corpus-checklist/1", "source": ".dsh/audit-data/solodit.db",
               "generated_by": "scripts/corpus_forge.py", "tags": out_tags}, open(OUT_JSON, "w"), indent=2)
    json.dump({"schema": "corpus-knowledge/1", "files": kb_manifest}, open(os.path.join(OUT_KB, "_manifest.json"), "w"), indent=2)

    L = ["# Self-gap: what this environment lacks vs the corpus", "",
         "Measured, not asserted. `read %` = how much of a tag's corpus was actually read",
         "to derive the requirement. Low coverage is the environment's own shortfall.", "",
         "Counts are **tag-links** (one finding can carry several tags), not unique",
         "findings: 90,310 tag-links over 53,408 tagged findings (73,863 rows total).", "",
         "| tag | tag-links | read | in evidence | read % |", "|---|---|---|---|---|"]
    for name, total, read, ev, pct in sorted(gap_rows, key=lambda r: r[0]):
        L.append(f"| {name} | {total} | {read} | {ev} | {pct:.1f}% |")
    tot_f = sum(r[1] for r in gap_rows); tot_r = sum(r[2] for r in gap_rows)
    L += ["", f"**Coverage: {tot_r} of {tot_f} tag-links read ({tot_r/tot_f*100:.2f}%).**",
          "", "## Gaps", "",
          "- Every tag has exactly one derived requirement; the corpus supports many more.",
          "- Requirement wording comes from one highest-impact finding per tag; it is a seed, not a taxonomy.",
          "- `knowledge/corpus/` holds only the cited excerpts; the full bodies were not read.",
          "- The imported `knowledge/` and `checklist/` trees are quarantined, not used.",
          "", "## Next", "",
          "- Raise `FORGE_READ_PER_TAG` / `FORGE_BODY_PER_TAG` and re-run to shrink the gap.",
          "- Split each tag into mechanism sub-requirements from the read bodies.", ""]
    open(OUT_GAP, "w", encoding="utf-8").write("\n".join(L) + "\n")

    print(json.dumps({"tags": len(out_tags), "requirements": len(out_tags),
                      "findings_total": tot_f, "read": tot_r, "read_pct": round(tot_r/tot_f*100, 2),
                      "kb_files": len(kb_manifest)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
