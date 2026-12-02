#!/usr/bin/env python3
"""deepmap_workbench.py - the trimmed document the Deep Map panel reads.

The full map is tens of megabytes and holds every fact the engine found. A
panel in the desktop app needs the shape of the target, not the whole
evidence pile: the layers, the contracts with their functions, the invariants
and trust boundaries that hang off them, the mechanisms, and the coverage
report.

This writes that trimmed document. It is a view of the map, never a second
opinion: every number here is the number the engine produced, and the digest
of the source map is kept so the two can be checked against each other.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def build(map_doc: dict, cap: int = 40) -> dict:
    contracts = map_doc.get("contracts") or {}
    invariants = map_doc.get("invariants") or []
    trust = map_doc.get("trust_boundaries") or []
    access = (map_doc.get("access_control") or {}).get("matrix") or []
    emits = map_doc.get("events") or {}

    by_contract_invariants: dict = {}
    for inv in invariants:
        by_contract_invariants.setdefault(inv.get("contract"), []).append(inv)
    by_contract_trust: dict = {}
    for tb in trust:
        by_contract_trust.setdefault(tb.get("contract"), []).append(tb)
    by_contract_access: dict = {}
    for row in access:
        by_contract_access.setdefault(row.get("contract"), []).append(row)
    by_contract_emits: dict = {}
    for name, ev in emits.items():
        for decl in ev.get("emitted") or []:
            by_contract_emits.setdefault(decl.get("contract"), []).append({
                "event": name,
                "function": decl.get("function"),
                "file": decl.get("file"),
                "line": decl.get("line"),
            })

    out_contracts = {}
    for key, rec in contracts.items():
        name = rec.get("name")
        out_contracts[key] = {
            "key": key,
            "name": name,
            "kind": rec.get("kind"),
            "language": rec.get("language"),
            "file": rec.get("file"),
            "line": rec.get("line"),
            "layer": rec.get("layer"),
            "roles": rec.get("roles") or [],
            "functions": [
                {
                    "name": fn.get("name"),
                    "visibility": fn.get("visibility"),
                    "line": fn.get("line"),
                    "guards": len(fn.get("guards") or []),
                    "emits": len(fn.get("emits") or []),
                    "calls": len(fn.get("calls") or []),
                    "writes": len(fn.get("writes") or []),
                }
                for fn in (rec.get("functions") or [])
            ],
            "invariants": by_contract_invariants.get(name, [])[:cap],
            "emits": by_contract_emits.get(name, [])[:cap],
            "trust": by_contract_trust.get(name, [])[:cap],
            "access": by_contract_access.get(name, [])[:cap],
            "capped_at": cap,
            "invariants_total": len(by_contract_invariants.get(name, [])),
            "trust_total": len(by_contract_trust.get(name, [])),
            "access_total": len(by_contract_access.get(name, [])),
        }

    trimmed_mechanisms = []
    for m in (map_doc.get("mechanisms") or []):
        trimmed = {k: v for k, v in m.items() if k not in ("entry_points", "test_entry_points")}
        trimmed["entry_point_count"] = m.get("entry_point_count")
        trimmed["test_entry_point_count"] = m.get("test_entry_point_count")
        trimmed["entry_point_files"] = sorted({ep.get("file") for ep in (m.get("entry_points") or []) if ep.get("file")})[:8]
        trimmed_mechanisms.append(trimmed)

    coverage = map_doc.get("coverage") or {}
    trimmed_coverage = {k: v for k, v in coverage.items() if k != "parse_warnings"}
    trimmed_coverage["parse_warning_count"] = coverage.get("parse_warning_count")

    return {
        "schema": "deep-map-workbench/1",
        "source_root": map_doc.get("source_root"),
        "generated_at": map_doc.get("generated_at"),
        "map_sha256": map_doc.get("sha256"),
        "totals": map_doc.get("totals"),
        "layers": map_doc.get("layers"),
        "coverage": trimmed_coverage,
        "contracts": out_contracts,
        "mechanisms": trimmed_mechanisms,
        "limitations": map_doc.get("limitations") or [],
        "per_contract_cap": cap,
        "cap_note": (
            f"Each contract detail carries at most {cap} invariants, emits, trust boundaries and access rows. "
            "The totals next to every list say how many the map really holds; the full map stays in the "
            "engine's state directory."
        ),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Trim a deep map into the workbench document")
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    source = Path(args.map)
    doc = json.loads(source.read_text(encoding="utf-8"))
    workbench = build(doc)

    # One index for the panel, one file per contract for the detail. The
    # workspace read has a size cap, and a panel reads one node at a time.
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    contract_dir = out.with_suffix(".contracts")
    contract_dir.mkdir(parents=True, exist_ok=True)

    detail_by_name = {}
    index_contracts = []
    for key, rec in workbench["contracts"].items():
        safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(rec.get("name") or key))
        file_name = f"{safe}.json"
        (contract_dir / file_name).write_text(json.dumps(rec, sort_keys=True), encoding="utf-8")
        detail_by_name[str(rec.get("name"))] = file_name
        index_contracts.append({
            "key": key,
            "name": rec.get("name"),
            "kind": rec.get("kind"),
            "language": rec.get("language"),
            "file": rec.get("file"),
            "line": rec.get("line"),
            "layer": rec.get("layer"),
            "functions": len(rec.get("functions") or []),
            "invariants_total": rec.get("invariants_total", 0),
            "trust_total": rec.get("trust_total", 0),
            "access_total": rec.get("access_total", 0),
            "detail": f".sca/deepmap/{out.stem}.contracts/{file_name}",
        })

    workbench["contracts"] = index_contracts
    body = json.dumps(workbench, sort_keys=True, separators=(",", ":")).encode()
    workbench["workbench_sha256"] = hashlib.sha256(body).hexdigest()
    out.write_text(json.dumps(workbench, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "out": str(out),
        "contracts": len(index_contracts),
        "contract_dir": str(contract_dir),
        "mechanisms": len(workbench["mechanisms"]),
        "bytes": out.stat().st_size,
        "workbench_sha256": workbench["workbench_sha256"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
