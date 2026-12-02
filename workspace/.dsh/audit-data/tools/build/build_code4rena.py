#!/usr/bin/env python3
"""Fold the downloaded Code4rena contests into solodit.db and the solodit/ tree.

Each contest report is split into its individual findings rather than stored as
one blob, because the corpus filter (severity / tag / language / protocol) has
to work on Code4rena exactly as it does on Solodit, Immunefi and Cantina.

Severity comes from the finding identifier, not from counting keywords:
  C-xx -> CRITICAL, H-xx -> HIGH, M-xx -> MEDIUM, L-xx -> LOW,
  G-xx / Q-xx -> GAS, I-xx -> INSIGHT
A consolidated report (one carrying "# <Severity> Risk Findings" sections) is
split on its "## [ID]" headings. A warden-submission era repo has no such
headings, so each submission file becomes one finding and its severity is the
highest the report claims.
"""
import hashlib
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

RAW = Path("_raw/c4")
TREE = Path("solodit")
DB = Path("solodit.db")

RANK = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "GAS": 4,
        "INSIGHT": 5, "UNKNOWN": 9}
ID_SEV = {"C": "CRITICAL", "H": "HIGH", "M": "MEDIUM", "L": "LOW",
          "G": "GAS", "Q": "GAS", "I": "INSIGHT"}
SECT_RE = re.compile(r"^#{1,4}\s*(Critical|High|Medium|Low|Gas|QA)\b", re.I | re.M)
# Era-2021 reports wrap the identifier in two brackets ("## [[H-01] title](url)")
# while later ones use one ("## [H-01] title"), so the opener is one-or-more.
FINDING_RE = re.compile(r"^##\s*\[+\s*([CHMLQGI]-\d{1,3})\s*\]?\s*(.*)$", re.M)
TRAILING_LINK = re.compile(r"\]\([^)]*\)")


def clean_title(t):
    return TRAILING_LINK.sub("", t).strip("[]` \t")
LANGS = [(r"\.sol\b", "Solidity"), (r"\.vy\b", "Vyper"), (r"\.rs\b", "Rust"),
         (r"\.move\b", "Move"), (r"\.cairo\b", "Cairo"), (r"\.ts\b|\.js\b", "TypeScript"),
         (r"\.go\b", "Go"), (r"\.clj\b", "Clojure"), (r"\.tact\b", "Tact"),
         (r"\.circom\b", "Circom"), (r"\.wal\b|\.func\b", "FunC")]


INS_COLS = ["source", "native_id", "slug", "title", "impact", "impact_rank",
            "firm_name", "protocol_name", "content", "summary", "tags", "finders",
            "finders_count", "source_link", "github_link", "contest_link",
            "report_date", "origin", "dedupe_key", "md_path", "languages",
            "content_hash", "title_norm"]


def norm_title(s):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split())


def norm_proto(s):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split())


def dedupe_key(title, proto):
    return hashlib.sha256((norm_title(title) + "|" + norm_proto(proto)).encode()).hexdigest()


def detect_lang(text):
    for pat, name in LANGS:
        if re.search(pat, text):
            return name
    return "unknown"


def highest_severity(text):
    low = text.lower()
    for k in ("critical", "high", "medium", "low", "gas", "informational"):
        if k in low:
            return {"critical": "CRITICAL", "high": "HIGH", "medium": "MEDIUM",
                    "low": "LOW", "gas": "GAS", "informational": "INSIGHT"}[k]
    return "UNKNOWN"


def split_report(md):
    """Split a consolidated report into (id, title, body) findings."""
    heads = list(FINDING_RE.finditer(md))
    if not heads:
        return []
    out = []
    for i, m in enumerate(heads):
        fid, title = m.group(1), (m.group(2) or "").strip()
        start = m.end()
        end = heads[i + 1].start() if i + 1 < len(heads) else len(md)
        body = md[start:end].strip()
        title = clean_title(title)
        out.append((fid, title or fid, body))
    return out


def main():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    known = {r[0] for r in cur.execute("SELECT dedupe_key FROM findings")}
    known_native = {r[0] for r in cur.execute(
        "SELECT source||':'||native_id FROM findings")}

    contests = []
    for marker in sorted(RAW.glob("*/_done.json")):
        meta = json.loads(marker.read_text(encoding="utf-8"))
        contests.append((marker.parent, meta))

    added = dup = 0
    fallback_rows = 0
    sev_count = Counter()
    langs = Counter()
    files_written = 0
    no_findings = []

    for folder, meta in contests:
        slug = meta["slug"]
        title_seed = meta.get("title") or meta.get("sponsor") or slug
        date = str(meta.get("date") or "")[:10]
        link = meta.get("route") or meta.get("tarball") or meta.get("source_url") or ""

        md_files = sorted(folder.glob("*.md"))
        if not md_files:
            continue
        consolidated = [f for f in md_files
                        if SECT_RE.search(f.read_text(encoding="utf-8", errors="replace"))]

        items = []
        if consolidated:
            for f in consolidated:
                text = f.read_text(encoding="utf-8", errors="replace")
                split = split_report(text)
                if split:
                    for fid, ftitle, body in split:
                        items.append((fid, ftitle, body))
                elif len(text) >= 400:
                    # A file can carry severity words without carrying "[H-01]"
                    # identifiers (2021-era warden writeups). Treating the whole
                    # file as one finding beats silently dropping the contest.
                    items.append((f.stem, f.stem.replace("-", " ").replace("_", " "),
                                  text))
        else:
            for f in md_files:
                body = f.read_text(encoding="utf-8", errors="replace")
                if len(body) < 400:
                    continue
                items.append((f.stem, f.stem.replace("-", " ").replace("_", " "), body))

        if not items:
            no_findings.append(slug)
            continue

        for fid, ftitle, body in items:
            if len(body) < 200:
                continue
            if re.match(r"^[CHMLQGI]-\d", fid):
                sev = ID_SEV[fid[0].upper()]
            else:
                # Whole-file fallback: the report's own preamble always mentions
                # "critical" while describing the severity criteria, so guessing
                # from that word labelled 1613 unrelated files as CRITICAL.
                # Keep them searchable but honestly unranked.
                sev = "UNKNOWN"
                fallback_rows += 1
            native = f"{slug}#{fid}"
            dk = dedupe_key(ftitle, title_seed)
            if dk in known or f"code4rena:{native}" in known_native:
                dup += 1
                continue
            known.add(dk)
            known_native.add(f"code4rena:{native}")

            lang = detect_lang(body)
            tag = "untagged"
            rel = f"{TREE}/{sev}/{lang}/{tag}/code4rena-{slug}-{re.sub(r'[^A-Za-z0-9]+','-',fid)}.md"
            out = Path(rel)
            out.parent.mkdir(parents=True, exist_ok=True)
            head = (
                f"# {fid} - {ftitle}\n\n"
                f"- **Source:** Code4rena\n"
                f"- **Native ID:** {native}\n"
                f"- **Severity:** {sev}\n"
                f"- **Language:** {lang}\n"
                f"- **Protocol:** {title_seed}\n"
                f"- **Contest:** {slug}\n"
                f"- **Report date:** {date}\n"
                f"- **Link:** {link}\n\n---\n\n"
            )
            out.write_text(head + body + "\n", encoding="utf-8")
            files_written += 1

            content = head + body
            cur.execute(
                "INSERT OR IGNORE INTO findings (" + ",".join(INS_COLS)
                + ") VALUES (" + ",".join("?" * len(INS_COLS)) + ")",
                ("code4rena", native, f"{slug}-{fid}", ftitle, sev, RANK.get(sev, 9),
                 "Code4rena", title_seed, content, "", "code4rena", "", 0,
                 link, meta.get("source_url") or "", meta.get("route") or "", date,
                 "code4rena-" + ("site" if meta.get("route") else "github"),
                 dk, str(out).replace("/", "\\"), lang,
                 hashlib.sha256(content.encode()).hexdigest(), norm_title(ftitle)))
            added += 1
            sev_count[sev] += 1
            langs[lang] += 1

    conn.commit()
    cur.execute("""INSERT OR IGNORE INTO findings_fts(rowid,title,content,tags,protocol_name,firm_name)
                   SELECT id,title,content,tags,protocol_name,firm_name FROM findings""")
    conn.execute("ANALYZE")
    conn.commit()

    print(f"kontes diproses   : {len(contests)}")
    print(f"temuan ditambahkan: {added}")
    print(f"tertahan duplikat : {dup}")
    print(f"seluruh-file (severity UNKNOWN): {fallback_rows}")
    print(f"file .md ditulis  : {files_written}")
    if no_findings:
        print(f"tanpa temuan      : {len(no_findings)} -> {no_findings[:8]}")
    print("\nseverity:", dict(sev_count.most_common()))
    print("bahasa  :", dict(langs.most_common(8)))
    tot = cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
    print(f"\nTOTAL findings    : {tot:,}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
