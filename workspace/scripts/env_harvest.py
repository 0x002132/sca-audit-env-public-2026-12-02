#!/usr/bin/env python3
"""Harvest a frozen, severity-stratified case set from the read-only corpus.

The harvest never opens SQLite. It pages the corpus only through the approved
``scripts/audit_brain.py corpus-batch`` exporter, verifies the corpus pin from
``env/envspec.json``, and writes:

  bench/env-corpus/cases.jsonl      compact, committed case index
  bench/env-corpus/manifest.json    provenance, window hashes, counts
  .state/env-corpus/selected.jsonl  full bodies (local only, ignored)
  .state/env-corpus/pages/          raw exporter pages used for the sample

Selection is deterministic: fixed evenly spaced ID windows, then even spacing
inside each severity bucket. Running twice against the same corpus produces the
same case IDs and the same case index hash.

    python3 scripts/env_harvest.py --force
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
BRAIN = PROJECT / "scripts" / "audit_brain.py"
ENVSPEC = PROJECT / "env" / "envspec.json"
CASES = PROJECT / "bench" / "env-corpus" / "cases.jsonl"
MANIFEST = PROJECT / "bench" / "env-corpus" / "manifest.json"
DEFAULT_OUTDIR = PROJECT / ".state" / "env-corpus"
PAGE_LIMIT = 100
SCHEMA = "env-corpus/1"
BUCKETS = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "OTHER")
QUOTAS = {"CRITICAL": 50, "HIGH": 250, "MEDIUM": 300, "LOW": 300, "OTHER": 100}
SEVERITY_ORDER = {name: index for index, name in enumerate(BUCKETS)}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write_json_atomic(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)


def clean_title(title: str) -> str:
    text = re.sub(r"^\s*\d+\s*-\s*", "", title or "")
    text = re.sub(r"^\s*\[[^\]]{0,40}\]\s*", "", text)
    return re.sub(r"\s+", " ", text).strip()


def clean_symptom(content: str, limit: int = 240) -> str:
    """Reduce a report body to a short, code-free symptom string."""
    text = re.sub(r"```.*?```", " ", content or "", flags=re.S)
    kept = []
    total = 0
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("|") or line.startswith("---"):
            continue
        line = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", line)
        line = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", line)
        line = re.sub(r"[*_`>#]+", " ", line)
        line = re.sub(r"<([^>]*)>", r"\1", line)
        line = re.sub(r"\s+", " ", line).strip()
        lowered = line.lower()
        if not line or lowered.startswith("http"):
            continue
        if re.match(
            r"^(submitted on|report id|report type|report severity|target:|sponsor|timeline|link to|download|contest)",
            lowered,
        ):
            continue
        kept.append(line)
        total += len(line) + 1
        if total >= limit * 2:
            break
    return " ".join(kept)[:limit].strip()


def evenly_spaced(items, count: int):
    """Pick ``count`` items at even positions, deterministically."""
    if count <= 0 or not items:
        return []
    if len(items) <= count:
        return list(items)
    step = len(items) / count
    picked = []
    for index in range(count):
        position = min(len(items) - 1, int((index + 0.5) * step))
        while picked and position <= picked[-1][0]:
            position += 1
        if position >= len(items):
            break
        picked.append((position, items[position]))
    return [item for _, item in picked]


def bucket_of(impact: str) -> str:
    name = str(impact or "").strip().upper()
    return name if name in {"CRITICAL", "HIGH", "MEDIUM", "LOW"} else "OTHER"


def select_cases(records, target: int, quotas=None):
    quotas = dict(quotas or QUOTAS)
    usable = [
        record for record in records
        if str(record.get("content") or "").strip() and len(str(record.get("content") or "")) >= 200
    ]
    usable.sort(key=lambda record: int(record["finding_id"]))
    by_bucket = {name: [] for name in BUCKETS}
    for record in usable:
        by_bucket[bucket_of(record.get("impact"))].append(record)

    selected = []
    selected_ids = set()
    per_bucket = {}
    for name in BUCKETS:
        wanted = max(0, int(quotas.get(name, 0)))
        picked = evenly_spaced(by_bucket[name], min(wanted, len(by_bucket[name])))
        per_bucket[name] = len(picked)
        for record in picked:
            selected.append(record)
            selected_ids.add(int(record["finding_id"]))

    fill = 0
    if len(selected) < target:
        for name in BUCKETS:
            remaining = [record for record in by_bucket[name] if int(record["finding_id"]) not in selected_ids]
            for record in remaining:
                if len(selected) >= target:
                    break
                selected.append(record)
                selected_ids.add(int(record["finding_id"]))
                fill += 1
            if len(selected) >= target:
                break

    selected.sort(key=lambda record: int(record["finding_id"]))
    stats = {
        "usable_rows": len(usable),
        "selected_rows": len(selected),
        "target_rows": target,
        "quotas": quotas,
        "selected_per_bucket": per_bucket,
        "fill_rows": fill,
        "shortfall": max(0, target - len(selected)),
        "skipped_empty_or_short_rows": len(records) - len(usable),
    }
    return selected, stats


def run_page(after_id: int, max_id, out_path: Path) -> dict:
    command = [
        sys.executable, str(BRAIN), "corpus-batch",
        "--after-id", str(after_id), "--limit", str(PAGE_LIMIT), "--out", str(out_path),
    ]
    if max_id is not None:
        command.extend(["--max-id", str(max_id)])
    completed = subprocess.run(command, cwd=PROJECT, capture_output=True, text=True)
    if completed.returncode != 0:
        raise RuntimeError(
            f"corpus-batch failed for after_id={after_id}: {completed.stderr.strip()[:400]}"
        )
    return json.loads(out_path.read_text(encoding="utf-8"))


def clean_derived(outdir: Path) -> None:
    for pattern in ("win-*.json", "pages/win-*.json"):
        for path in sorted(outdir.glob(pattern)):
            path.unlink()
    selected = outdir / "selected.jsonl"
    if selected.exists():
        selected.unlink()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Harvest a frozen corpus case set")
    parser.add_argument("--windows", type=int, default=40, help="Evenly spaced ID windows to scan")
    parser.add_argument("--target", type=int, default=1000, help="Cases to select")
    parser.add_argument("--outdir", default=str(DEFAULT_OUTDIR), help="Local page/body directory")
    parser.add_argument("--force", action="store_true", help="Replace this script's prior derived pages")
    args = parser.parse_args(argv)

    envspec = json.loads(ENVSPEC.read_text(encoding="utf-8"))
    pin = envspec["corpus"]
    database = PROJECT / pin["path"]
    if not database.exists():
        print(json.dumps({"ok": False, "error": f"corpus missing: {pin['path']}"}), file=sys.stderr)
        return 2

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    existing = (list(outdir.glob("win-*.json")) + list(outdir.glob("pages/win-*.json"))
                + list(outdir.glob("selected.jsonl")))
    if existing and not args.force:
        print(json.dumps({"ok": False, "error": "derived pages exist; pass --force to replace them",
                          "path": str(outdir)}), file=sys.stderr)
        return 2
    if args.force:
        clean_derived(outdir)

    pages_dir = outdir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    if args.windows < 1:
        print(json.dumps({"ok": False, "error": "--windows must be >= 1"}), file=sys.stderr)
        return 2

    first = run_page(0, None, pages_dir / "win-000000.json")
    max_id = int(first["max_id"])
    total_rows = int(first["total_rows_at_or_below_max_id"])
    if total_rows != int(pin["rows"]) or max_id != int(pin["max_id"]):
        print(json.dumps({
            "ok": False,
            "error": "corpus drift: rows/max_id do not match env/envspec.json",
            "observed": {"rows": total_rows, "max_id": max_id},
            "pinned": {"rows": pin["rows"], "max_id": pin["max_id"]},
        }), file=sys.stderr)
        return 3

    database_sha = sha256_file(database)
    if database_sha != pin["sha256"]:
        print(json.dumps({
            "ok": False,
            "error": "corpus drift: sha256 does not match env/envspec.json",
            "observed": database_sha,
            "pinned": pin["sha256"],
        }), file=sys.stderr)
        return 3

    starts = sorted({round(index * max_id / args.windows) for index in range(args.windows)})
    pages = []
    records = []
    for start in starts:
        name = f"win-{start:06d}.json"
        path = pages_dir / name
        if start == 0:
            data = first
        else:
            data = run_page(start, max_id, path)
        pages.append({
            "after_id": start,
            "returned_rows": int(data["returned_rows"]),
            "last_id": int(data["last_id"]),
            "batch_sha256": data["batch_sha256"],
            "page_file": str(path.relative_to(PROJECT)),
        })
        records.extend(data["records"])

    unique = {}
    for record in records:
        unique[int(record["finding_id"])] = record
    records = list(unique.values())
    selected, stats = select_cases(records, args.target)
    if stats["shortfall"]:
        print(json.dumps({"ok": False, "error": "not enough usable rows for the target",
                          "selection": stats}), file=sys.stderr)
        return 4

    cases_lines = []
    full_lines = []
    severity_counts = {}
    for record in selected:
        severity = bucket_of(record.get("impact"))
        severity_counts[severity] = severity_counts.get(severity, 0) + 1
        content = str(record.get("content") or "")
        case = {
            "case_id": f"solodit-{int(record['finding_id']):06d}",
            "finding_id": int(record["finding_id"]),
            "severity": severity,
            "severity_raw": record.get("impact"),
            "title": record.get("title") or "",
            "query_title": clean_title(record.get("title") or ""),
            "protocol": record.get("protocol") or "",
            "languages": record.get("languages") or "",
            "content_sha256": record.get("content_sha256"),
            "content_chars": int(record.get("content_chars") or 0),
            "symptom": clean_symptom(content),
        }
        cases_lines.append(canonical_json(case))
        full_lines.append(canonical_json({**case, "content": content}))

    cases_text = "\n".join(cases_lines) + "\n"
    full_text = "\n".join(full_lines) + "\n"
    write_text_atomic(CASES, cases_text)
    write_text_atomic(outdir / "selected.jsonl", full_text)

    manifest = {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {
            "database": pin["path"],
            "rows": total_rows,
            "max_id": max_id,
            "sha256": database_sha,
            "read_only": True,
            "access": "scripts/audit_brain.py corpus-batch only",
        },
        "selection": {
            "method": "evenly spaced ID windows, then even spacing within each severity bucket",
            "windows": len(starts),
            "scanned_rows": len(records),
            "target": args.target,
            **{key: value for key, value in stats.items() if key != "target_rows"},
            "counts_by_severity": severity_counts,
        },
        "pages": pages,
        "cases": {
            "path": str(CASES.relative_to(PROJECT)),
            "rows": len(selected),
            "sha256": sha256_bytes(cases_text.encode("utf-8")),
        },
        "full_bodies": {
            "path": str((outdir / "selected.jsonl").relative_to(PROJECT)),
            "rows": len(selected),
            "sha256": sha256_bytes(full_text.encode("utf-8")),
            "committed": False,
        },
        "interpretation": [
            "These are prior-art report records, not verified findings in any target.",
            "Titles and bodies are historical metadata; they never prove target validity or novelty.",
            "The retrieval control is a plumbing check and is not capability evidence.",
        ],
    }
    write_json_atomic(MANIFEST, manifest)

    print(json.dumps({
        "ok": True,
        "cases": str(CASES.relative_to(PROJECT)),
        "cases_sha256": manifest["cases"]["sha256"],
        "selected_rows": len(selected),
        "severity": severity_counts,
        "scanned_rows": len(records),
        "windows": len(starts),
        "database_sha256": database_sha,
        "full_bodies": manifest["full_bodies"]["path"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
