#!/usr/bin/env python3
"""Build one evidence-bearing agent shard from the approved local corpus exporter.

The pipeline never touches SQLite directly. It drives `scripts/audit_brain.py
corpus-batch` page by page, checks page continuity, hashes every page, and emits
a normalised record file whose rows are traceable to a page and an index.

A shard row is a pointer to corpus evidence, not a claim about a target. Every
row carries `synthetic: false` because it is an unmodified corpus report; any
derived row must be produced by a later stage and marked `synthetic: true`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPORTER = ROOT / "scripts" / "audit_brain.py"
MAX_PAGE = 100


class ShardError(RuntimeError):
    """The shard cannot be trusted, so the build fails closed."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def export_page(after_id: int, limit: int, out_path: Path, max_id: int | None) -> dict:
    command = [
        sys.executable,
        str(EXPORTER),
        "corpus-batch",
        "--after-id",
        str(after_id),
        "--limit",
        str(limit),
        "--out",
        str(out_path),
    ]
    if max_id is not None:
        command += ["--max-id", str(max_id)]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if completed.returncode != 0:
        raise ShardError(f"exporter failed for after_id={after_id}: {completed.stderr.strip()[:400]}")
    return json.loads(out_path.read_text())


def check_page(page: dict, after_id: int, max_id: int, limit: int) -> None:
    if page.get("status") != "PAGE_EXPORTED":
        raise ShardError(f"unexpected status {page.get('status')!r} at after_id={after_id}")
    if page.get("max_id") != max_id:
        raise ShardError(f"corpus max_id moved from {max_id} to {page.get('max_id')}")
    if page.get("after_id") != after_id:
        raise ShardError(f"page after_id {page.get('after_id')} != requested {after_id}")
    returned = page.get("returned_rows")
    if returned != len(page.get("records", [])):
        raise ShardError(f"returned_rows {returned} != len(records) at after_id={after_id}")
    if not page.get("is_final_page") and returned != limit:
        raise ShardError(f"short page ({returned} < {limit}) at after_id={after_id} without final-page flag")


def corpus_max_id() -> int:
    """Read the corpus ceiling with a one-row probe so a resumed shard stays ID-stable."""
    with tempfile.TemporaryDirectory() as tmp:
        page = export_page(0, 1, Path(tmp) / "probe.json", None)
        return int(page["max_id"])


def build(out_dir: Path, pages: int, page_size: int, start_after: int = 0) -> dict:
    if not 1 <= page_size <= MAX_PAGE:
        raise ShardError(f"page_size must be 1..{MAX_PAGE}")
    if start_after < 0:
        raise ShardError("start_after must be >= 0")
    if out_dir.exists() and any(out_dir.iterdir()):
        raise ShardError(f"refusing to overwrite non-empty shard directory: {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    after_id = start_after
    max_id: int | None = corpus_max_id() if start_after else None
    page_files: list[dict] = []
    records_file = out_dir / "records.jsonl"
    impacts: Counter[str] = Counter()
    seen: set[int] = set()
    duplicates = 0
    content_chars = 0
    empty_content = 0
    empty_ids: list[int] = []
    truncated = 0

    with records_file.open("w", encoding="utf-8") as sink:
        for index in range(1, pages + 1):
            path = out_dir / f"page-{index:03d}.json"
            page = export_page(after_id, page_size, path, max_id)
            if max_id is None:
                max_id = page["max_id"]
            check_page(page, after_id, max_id, page_size)

            for position, row in enumerate(page["records"]):
                finding_id = int(row["finding_id"])
                if finding_id in seen:
                    duplicates += 1
                seen.add(finding_id)
                impact = str(row.get("impact") or "UNKNOWN").upper()
                impacts[impact] += 1
                body = row.get("content") or ""
                content_chars += len(body)
                if not body.strip():
                    # Keep the page file as the evidence record, exclude the row from
                    # the shard, and make the exclusion auditable by ID.
                    empty_content += 1
                    empty_ids.append(finding_id)
                    continue
                if row.get("content_truncated"):
                    truncated += 1
                sink.write(
                    json.dumps(
                        {
                            "record_id": f"solodit:{finding_id}",
                            "source": "solodit",
                            "source_id": str(finding_id),
                            "impact": impact,
                            "protocol": row.get("protocol") or "",
                            "languages": row.get("languages") or "",
                            "content_chars": row.get("content_chars", len(body)),
                            "content_sha256": row.get("content_sha256") or "",
                            "content_truncated": bool(row.get("content_truncated")),
                            "page": path.name,
                            "page_index": position,
                            "synthetic": False,
                        },
                        separators=(",", ":"),
                    )
                    + "\n"
                )

            page_files.append(
                {
                    "file": path.name,
                    "bytes": path.stat().st_size,
                    "sha256": sha256_file(path),
                    "after_id": page["after_id"],
                    "last_id": page["last_id"],
                    "returned_rows": page["returned_rows"],
                    "batch_sha256": page.get("batch_sha256"),
                    "is_final_page": bool(page.get("is_final_page")),
                }
            )
            if page.get("is_final_page"):
                break
            after_id = page["next_after_id"]

    expected_rows = sum(entry["returned_rows"] for entry in page_files)
    emitted_rows = expected_rows - empty_content
    manifest = {
        "shard": out_dir.name,
        "exporter": str(EXPORTER.relative_to(ROOT)),
        "corpus_max_id": max_id,
        "start_after": start_after,
        "page_size": page_size,
        "pages": len(page_files),
        "returned_rows_total": expected_rows,
        "rows": emitted_rows,
        "excluded_empty_content_rows": empty_content,
        "excluded_empty_content_ids": empty_ids,
        "unique_source_ids": len(seen) - empty_content,
        "duplicate_source_ids": duplicates,
        "truncated_rows": truncated,
        "total_content_chars": content_chars,
        "impact_histogram": dict(sorted(impacts.items())),
        "records_file": records_file.name,
        "records_bytes": records_file.stat().st_size,
        "records_sha256": sha256_file(records_file),
        "page_files": page_files,
        "synthetic_rows": 0,
    }
    if duplicates:
        raise ShardError(f"shard integrity failure: duplicate source ids={duplicates}")
    if emitted_rows != len(seen) - empty_content:
        raise ShardError(
            f"row reconciliation failed: emitted={emitted_rows} unique={len(seen) - empty_content}"
        )
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def verify(shard_dir: Path) -> dict:
    manifest_path = shard_dir / "manifest.json"
    if not manifest_path.exists():
        raise ShardError(f"no manifest in {shard_dir}")
    manifest = json.loads(manifest_path.read_text())
    for entry in manifest["page_files"]:
        path = shard_dir / entry["file"]
        if not path.exists():
            raise ShardError(f"missing page file {entry['file']}")
        if path.stat().st_size != entry["bytes"] or sha256_file(path) != entry["sha256"]:
            raise ShardError(f"page hash mismatch {entry['file']}")
    records_path = shard_dir / manifest["records_file"]
    if sha256_file(records_path) != manifest["records_sha256"]:
        raise ShardError("records hash mismatch")
    lines = 0
    ids = set()
    with records_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            lines += 1
            record = json.loads(line)
            if record["synthetic"] is not False:
                raise ShardError(f"non-corpus row in shard: {record['record_id']}")
            if not record["content_sha256"]:
                raise ShardError(f"row without content hash: {record['record_id']}")
            ids.add(record["source_id"])
    if lines != manifest["rows"]:
        raise ShardError(f"records lines {lines} != manifest rows {manifest['rows']}")
    if len(ids) != manifest["unique_source_ids"]:
        raise ShardError(f"unique ids {len(ids)} != manifest {manifest['unique_source_ids']}")
    return manifest


def allocations(pools: dict[str, int], total: int) -> dict[str, int]:
    """Largest-remainder allocation so every impact class keeps its corpus share."""
    pool_total = sum(pools.values())
    if total <= 0:
        raise ShardError("selection total must be positive")
    if total > pool_total:
        raise ShardError(f"selection total {total} exceeds available pool {pool_total}")
    exact = {key: value * total / pool_total for key, value in pools.items()}
    quota = {key: int(value) for key, value in exact.items()}
    remainder = total - sum(quota.values())
    ranked = sorted(pools, key=lambda key: (-(exact[key] - quota[key]), key))
    for key in ranked[:remainder]:
        quota[key] += 1
    return quota


def read_records(shard_dir: Path) -> tuple[dict, list[dict]]:
    manifest_path = shard_dir / "manifest.json"
    if not manifest_path.exists():
        raise ShardError(f"no manifest in {shard_dir}")
    manifest = json.loads(manifest_path.read_text())
    records_path = shard_dir / manifest["records_file"]
    if sha256_file(records_path) != manifest["records_sha256"]:
        raise ShardError("source shard records hash mismatch")
    with records_path.open("r", encoding="utf-8") as handle:
        records = [json.loads(line) for line in handle]
    return manifest, records


def select(
    shard_dir: Path,
    out_path: Path,
    total: int,
    drop: tuple[str, ...] = (),
    overrides: dict[str, int] | None = None,
) -> dict:
    manifest, records = read_records(shard_dir)
    kept = [row for row in records if row["impact"] not in set(drop)]
    pools: dict[str, int] = {}
    for row in kept:
        pools[row["impact"]] = pools.get(row["impact"], 0) + 1
    quota = allocations(pools, total)
    for impact, value in (overrides or {}).items():
        if impact not in pools:
            raise ShardError(f"override for absent impact {impact}")
        quota[impact] = value
        if value > pools[impact]:
            raise ShardError(f"override {impact}={value} exceeds pool {pools[impact]}")
    if sum(quota.values()) != total:
        raise ShardError(f"quota sum {sum(quota.values())} != total {total}")

    by_impact: dict[str, list[dict]] = {}
    for row in kept:
        by_impact.setdefault(row["impact"], []).append(row)
    chosen: list[dict] = []
    realized: dict[str, int] = {}
    for impact in sorted(by_impact):
        rows = sorted(by_impact[impact], key=lambda row: int(row["source_id"]))
        want = quota.get(impact, 0)
        if want == 0:
            continue
        step = len(rows) / want
        picks = [rows[int(position * step)] for position in range(want)]
        chosen.extend(picks)
        realized[impact] = len(picks)
    chosen.sort(key=lambda row: int(row["source_id"]))

    if out_path.exists():
        raise ShardError(f"refusing to overwrite selection file: {out_path}")
    with out_path.open("w", encoding="utf-8") as sink:
        for row in chosen:
            sink.write(json.dumps(row, separators=(",", ":")) + "\n")

    selection = {
        "source_shard": shard_dir.name,
        "source_records_sha256": manifest["records_sha256"],
        "selection_file": out_path.name,
        "selection_sha256": sha256_file(out_path),
        "requested_total": total,
        "rows": len(chosen),
        "method": "systematic-within-impact-class/largest-remainder-quota",
        "dropped_impacts": list(drop),
        "pool_by_impact": pools,
        "quota_by_impact": {k: v for k, v in sorted(quota.items()) if v},
        "realized_by_impact": {k: v for k, v in sorted(realized.items())},
    }
    if len(chosen) != total:
        raise ShardError(f"selection emitted {len(chosen)} rows, expected {total}")
    out_path.with_suffix(".selection.json").write_text(json.dumps(selection, indent=2) + "\n")
    return selection


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    build_cmd = sub.add_parser("build", help="export pages and write a verified shard")
    build_cmd.add_argument("--out-dir", required=True)
    build_cmd.add_argument("--pages", type=int, required=True)
    build_cmd.add_argument("--page-size", type=int, default=MAX_PAGE)
    build_cmd.add_argument("--start-after", type=int, default=0)

    verify_cmd = sub.add_parser("verify", help="re-check hashes and reconciliation of an existing shard")
    verify_cmd.add_argument("--shard", required=True)

    select_cmd = sub.add_parser("select", help="draw a deterministic impact-stratified subset")
    select_cmd.add_argument("--shard", required=True)
    select_cmd.add_argument("--out", required=True)
    select_cmd.add_argument("--total", type=int, required=True)
    select_cmd.add_argument("--drop", default="", help="comma separated impacts to exclude, e.g. GAS,INSIGHT")

    args = parser.parse_args()
    try:
        if args.command == "build":
            manifest = build(Path(args.out_dir), args.pages, args.page_size, args.start_after)
        elif args.command == "select":
            drop = tuple(item.strip().upper() for item in args.drop.split(",") if item.strip())
            selection = select(Path(args.shard), Path(args.out), args.total, drop)
            print(json.dumps({"status": "SELECTION_OK", **selection}, indent=2))
            return 0
        else:
            manifest = verify(Path(args.shard))
    except ShardError as error:
        print(json.dumps({"status": "SHARD_REJECTED", "reason": str(error)}))
        return 1
    print(
        json.dumps(
            {
                "status": "SHARD_OK",
                "shard": manifest["shard"],
                "rows": manifest["rows"],
                "unique_source_ids": manifest["unique_source_ids"],
                "pages": manifest["pages"],
                "records_bytes": manifest["records_bytes"],
                "records_sha256": manifest["records_sha256"],
                "impact_histogram": manifest["impact_histogram"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
