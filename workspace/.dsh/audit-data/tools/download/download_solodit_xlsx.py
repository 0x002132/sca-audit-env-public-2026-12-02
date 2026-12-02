#!/usr/bin/env python3
"""Parse Solodit crawler .xlsx exports into normalised JSONL (stdlib only, no openpyxl).

xlsx = ZIP of XML. We stream sheet1.xml with iterparse so the 25 MB sharedStrings
table plus large `content` cells never all sit in memory at once.
"""
import json
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

# Column letters -> logical field names (matches the crawler's HEADERS order A..S)
FIELDS = {
    "A": "id", "B": "slug", "C": "title", "D": "impact", "E": "quality_score",
    "F": "general_score", "G": "firm_name", "H": "protocol_name", "I": "content",
    "J": "summary", "K": "tags", "L": "finders", "M": "finders_count",
    "N": "source_link", "O": "github_link", "P": "pdf_link", "Q": "contest_link",
    "R": "contest_prize_txt", "S": "report_date",
}


def col_letters(ref: str) -> str:
    return "".join(ch for ch in ref if ch.isalpha())


def load_shared_strings(z: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    out: list[str] = []
    with z.open("xl/sharedStrings.xml") as fh:
        for _event, el in ET.iterparse(fh, events=("end",)):
            if el.tag == NS + "si":
                out.append("".join(t.text or "" for t in el.iter(NS + "t")))
                el.clear()
    return out


def iter_rows(z: zipfile.ZipFile, sst: list[str]):
    sheet = "xl/worksheets/sheet1.xml"
    if sheet not in z.namelist():
        sheet = next(n for n in z.namelist() if n.startswith("xl/worksheets/"))
    with z.open(sheet) as fh:
        for _event, el in ET.iterparse(fh, events=("end",)):
            if el.tag != NS + "row":
                continue
            rec: dict[str, str] = {}
            for cell in el.findall(NS + "c"):
                col = col_letters(cell.get("r", ""))
                if col not in FIELDS:
                    continue
                ctype = cell.get("t")
                v = cell.find(NS + "v")
                if ctype == "s" and v is not None and v.text is not None:
                    idx = int(v.text)
                    val = sst[idx] if 0 <= idx < len(sst) else ""
                elif ctype == "inlineStr":
                    is_el = cell.find(NS + "is")
                    val = "".join(x.text or "" for x in is_el.iter(NS + "t")) if is_el is not None else ""
                else:
                    val = v.text if (v is not None and v.text is not None) else ""
                rec[FIELDS[col]] = val
            yield rec
            el.clear()


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: parse_xlsx.py OUT.jsonl IN.xlsx [IN.xlsx ...]", file=sys.stderr)
        return 2
    out_path = Path(sys.argv[1])
    inputs = [Path(p) for p in sys.argv[2:]]

    total = 0
    seen: set[str] = set()
    impact_counts: dict[str, int] = {}
    bad = 0

    with out_path.open("w", encoding="utf-8") as out:
        for src in inputs:
            with zipfile.ZipFile(src) as z:
                sst = load_shared_strings(z)
                n_src = 0
                for rec in iter_rows(z, sst):
                    fid = (rec.get("id") or "").strip()
                    content = rec.get("content") or ""
                    # skip header row / empty rows
                    if not fid or not fid.isdigit():
                        continue
                    if fid in seen:
                        continue
                    seen.add(fid)
                    n_src += 1
                    total += 1
                    impact = (rec.get("impact") or "").strip() or "UNKNOWN"
                    impact_counts[impact] = impact_counts.get(impact, 0) + 1
                    if not (rec.get("slug") or "").strip():
                        bad += 1
                    out.write(json.dumps({
                        "id": int(fid),
                        "slug": rec.get("slug", ""),
                        "title": rec.get("title", ""),
                        "impact": impact,
                        "quality_score": rec.get("quality_score", ""),
                        "general_score": rec.get("general_score", ""),
                        "firm_name": rec.get("firm_name", ""),
                        "protocol_name": rec.get("protocol_name", ""),
                        "content": content,
                        "summary": rec.get("summary", ""),
                        "tags": rec.get("tags", ""),
                        "finders": rec.get("finders", ""),
                        "finders_count": rec.get("finders_count", ""),
                        "source_link": rec.get("source_link", ""),
                        "github_link": rec.get("github_link", ""),
                        "pdf_link": rec.get("pdf_link", ""),
                        "contest_link": rec.get("contest_link", ""),
                        "contest_prize_txt": rec.get("contest_prize_txt", ""),
                        "report_date": rec.get("report_date", ""),
                        "origin": src.name,
                    }, ensure_ascii=False) + "\n")
                print(f"  {src.name}: {n_src} rows (sharedStrings={len(sst)})")

    print(json.dumps({
        "output": str(out_path),
        "total_unique": total,
        "missing_slug": bad,
        "impact_counts": impact_counts,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
