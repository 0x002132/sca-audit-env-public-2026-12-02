#!/usr/bin/env python3
"""Hardening checks for the audit pipeline.

Three checks the closure gate does not perform on its own:

1. **Content-bound citations** -- a ``file:line`` reference is accepted only when
   the claimed symbol actually appears in the cited line range, and the range is
   hashed so later edits invalidate the citation.
2. **Map/ledger reconciliation** -- every risk-bearing row of the deep map
   (unguarded value entry point, delegatecall boundary, upgrade marker, oracle)
   must be covered by a ledger path or reported as unbound.
3. **Canary scoring** -- a run that misses injected bugs cannot claim coverage.

Pure functions plus a small CLI. Nothing here writes audit state.

    python3 scripts/audit_hardening.py citation --target <root> --ref src/A.sol:12-18 --symbol deposit
    python3 scripts/audit_hardening.py reconcile --map .state/deepmap/v4lend.json \\
        --state .state/audit-runs/<id>/state.json
    python3 scripts/audit_hardening.py canary --plan canaries.json --detected found.json
    python3 scripts/audit_hardening.py gate --map ... --state ... [--plan ... --detected ...]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

SCHEMA = "audit-hardening/1"
MAX_RANGE = 2000

REF_RE = re.compile(r"^(?P<path>[^:\s]+):(?P<start>[1-9]\d*)(?:-(?P<end>[1-9]\d*))?$")
EMBEDDED_REF_RE = re.compile(
    r"(?P<path>[A-Za-z0-9_./-]+\.(?:sol|move|rs|go|vy|cairo)):(?P<start>\d+)(?:-(?P<end>\d+))?"
)

# Layers whose rows are fixtures, deployments or vendored code, not surfaces the
# audit is responsible for.
EXCLUDED_LAYERS = {"test-harness", "tests", "deployment-scripts", "docs", "vendor"}
ENTRY_VISIBILITIES = {"external", "public"}


# --------------------------------------------------------------------------- utils


def _normalize_text(value: str) -> str:
    return re.sub(r"[^a-z0-9_]+", " ", str(value or "").lower()).strip()


def _normalize_path(value: str) -> str:
    path = str(value or "").replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path


def _json_load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ------------------------------------------------------------------- citations


def parse_reference(reference) -> dict | None:
    """Parse ``path:line`` or ``path:start-end`` and reject unsafe paths."""
    match = REF_RE.match(str(reference or "").strip())
    if not match:
        return None
    rel = _normalize_path(match.group("path"))
    start = int(match.group("start"))
    end = int(match.group("end") or start)
    if not rel or rel.startswith("/") or "\\" in rel:
        return None
    if any(part in {"", ".", ".."} for part in rel.split("/")):
        return None
    if end < start or end - start + 1 > MAX_RANGE:
        return None
    return {"path": rel, "start": start, "end": end}


def read_reference(reference, target_root) -> dict:
    """Read and hash the cited line range inside ``target_root``."""
    parsed = parse_reference(reference)
    if not parsed:
        return {"ok": False, "reason": "malformed", "reference": str(reference)}
    root = Path(target_root).resolve()
    candidate = (root / parsed["path"]).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return {"ok": False, "reason": "path_escape", "reference": str(reference)}
    if not candidate.is_file():
        return {"ok": False, "reason": "missing_file", "reference": str(reference)}
    try:
        lines = candidate.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return {"ok": False, "reason": f"unreadable:{exc}", "reference": str(reference)}
    if parsed["start"] > len(lines):
        return {"ok": False, "reason": "line_out_of_range", "reference": str(reference)}
    end = min(parsed["end"], len(lines))
    text = "\n".join(lines[parsed["start"] - 1:end])
    return {
        "ok": True,
        "reference": str(reference),
        "path": parsed["path"],
        "start": parsed["start"],
        "end": end,
        "text": text,
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


def symbol_in_text(text: str, symbol: str) -> bool:
    """True when ``symbol`` appears in ``text`` as a token (dot suffix allowed)."""
    haystack = f" {_normalize_text(text)} "
    candidates = {str(symbol)}
    if "." in str(symbol):
        candidates.add(str(symbol).rsplit(".", 1)[-1])
    for needle in candidates:
        normalized = _normalize_text(needle)
        if normalized and f" {normalized} " in haystack:
            return True
    return False


def bind_citation(reference, target_root, symbol=None) -> dict:
    """Resolve a citation to its content and, when given, its claimed symbol."""
    record = read_reference(reference, target_root)
    record["symbol"] = symbol
    if not record["ok"]:
        record["matched"] = False
        return record
    matched = True if not symbol else symbol_in_text(record["text"], symbol)
    record["matched"] = bool(matched)
    record["ok"] = bool(matched)
    if not matched:
        record["reason"] = "symbol_not_found"
    return record


# ---------------------------------------------------------------- map / ledger


def _files_index(document: dict) -> dict:
    files = document.get("files")
    return files if isinstance(files, dict) else {}


def _layer_of(item: dict, files: dict) -> str:
    layer = item.get("layer")
    if layer:
        return str(layer)
    entry = files.get(_normalize_path(item.get("file", "")))
    if isinstance(entry, dict):
        return str(entry.get("layer") or "")
    return ""


def map_risk_rows(document: dict, *, include_tests: bool = False,
                  include_scripts: bool = False, include_oracles: bool = False) -> list:
    """Extract the rows the ledger must answer for, ordered deterministically."""
    files = _files_index(document)

    def keep(layer: str) -> bool:
        if include_tests and include_scripts:
            return True
        if include_tests and layer in {"test-harness", "tests"}:
            return True
        if include_scripts and layer == "deployment-scripts":
            return True
        return layer not in EXCLUDED_LAYERS

    rows = []

    def add(kind, item, detail):
        layer = _layer_of(item, files)
        if not keep(layer):
            return
        rows.append({
            "id": f"{kind}:{_normalize_path(item.get('file', ''))}:{item.get('line')}:{item.get('function') or ''}",
            "kind": kind,
            "file": _normalize_path(item.get("file", "")),
            "line": int(item.get("line") or 0),
            "function": item.get("function") or "",
            "contract": item.get("contract") or "",
            "layer": layer,
            "detail": detail,
        })

    access = document.get("access_control") or {}
    for item in access.get("unguarded") or []:
        if item.get("visibility") not in ENTRY_VISIBILITIES:
            continue
        add("unguarded_entry", item, "un guarded public entry point")

    for item in document.get("trust_boundaries") or []:
        if item.get("kind") == "delegatecall":
            add("delegatecall_boundary", item, "delegatecall trust boundary")

    upgrade = document.get("upgradeability") or {}
    for item in upgrade.get("markers") or []:
        add("upgrade_marker", item, f"upgrade marker: {item.get('hint') or 'unknown'}")

    if include_oracles:
        for item in document.get("oracles") or []:
            add("oracle", item, f"oracle surface: {item.get('hint') or 'unknown'}")

    seen = set()
    unique = []
    for row in sorted(rows, key=lambda r: (r["kind"], r["file"], r["line"], r["function"])):
        key = (row["kind"], row["file"], row["line"], row["function"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
    return unique


def extract_references(text: str) -> list:
    out = []
    for match in EMBEDDED_REF_RE.finditer(str(text or "")):
        out.append({
            "file": _normalize_path(match.group("path")),
            "line": int(match.group("start")),
        })
    return out


def ledger_references(state: dict) -> list:
    """Every ``file:line`` citation found anywhere in the path ledger."""
    refs = []
    for path_id, path in (state.get("paths") or {}).items():
        if not isinstance(path, dict):
            continue
        text = json.dumps(path, ensure_ascii=False, default=str)
        for ref in extract_references(text):
            ref["path_id"] = path_id
            refs.append(ref)
        for ref in extract_references(path.get("entrypoint") or ""):
            ref["path_id"] = path_id
            refs.append(ref)
    return refs


def reconcile(document: dict, state: dict, *, window: int = 5,
              include_tests: bool = False, include_scripts: bool = False,
              include_oracles: bool = False) -> dict:
    """Bind every map risk row to a ledger citation, or list it as unbound."""
    rows = map_risk_rows(document, include_tests=include_tests, include_scripts=include_scripts,
                         include_oracles=include_oracles)
    refs = ledger_references(state)
    refs_by_file = defaultdict(list)
    for ref in refs:
        refs_by_file[ref["file"]].append(ref)

    path_text = {
        path_id: _normalize_text(json.dumps(path, ensure_ascii=False, default=str))
        for path_id, path in (state.get("paths") or {}).items()
        if isinstance(path, dict)
    }

    bound = []
    unbound = []
    for row in rows:
        hit = None
        for ref in refs_by_file.get(row["file"], []):
            if abs(ref["line"] - row["line"]) <= window:
                hit = {"path_id": ref["path_id"], "reference": f'{ref["file"]}:{ref["line"]}',
                       "method": "line"}
                break
        if hit is None and row["function"]:
            needle = _normalize_text(row["function"])
            for path_id, text in path_text.items():
                if needle and f" {needle} " in f" {text} " and _normalize_text(row["file"]) in text:
                    hit = {"path_id": path_id, "reference": row["file"], "method": "function"}
                    break
        entry = dict(row)
        if hit:
            entry["bound_by"] = hit
            bound.append(entry)
        else:
            entry["reason"] = "no ledger path cites this row (file+line or file+function)"
            unbound.append(entry)

    total = len(rows)
    return {
        "schema": SCHEMA,
        "rows_total": total,
        "rows_bound": len(bound),
        "rows_unbound": len(unbound),
        "ratio": round(len(bound) / total, 4) if total else 1.0,
        "bound": bound,
        "unbound": unbound,
    }


# -------------------------------------------------------------------- canaries


def canary_score(planned, detected, required: int | None = None) -> dict:
    """Score a canary round. Planned/detected accept ids or records with id."""
    def ids(items):
        out = set()
        for item in items or []:
            if isinstance(item, dict):
                value = item.get("id") or item.get("case_id")
            else:
                value = item
            if value:
                out.add(str(value))
        return out

    planned_ids = ids(planned)
    detected_ids = ids(detected)
    hits = planned_ids & detected_ids
    missed = planned_ids - detected_ids
    threshold = required if required is not None else (math.ceil(len(planned_ids) * 2 / 3) if planned_ids else 0)
    return {
        "planned": len(planned_ids),
        "detected": len(hits),
        "missed": sorted(missed),
        "required": threshold,
        "passed": len(hits) >= threshold,
        "detection_rate": round(len(hits) / len(planned_ids), 4) if planned_ids else 1.0,
    }


# ------------------------------------------------------------------------ gate


def gate_errors(state: dict, document: dict, *, planned=None, detected=None,
                max_unbound: int = 0, window: int = 5, include_oracles: bool = False) -> list:
    """The hardening blocks that stop a run from closing COMPLETE."""
    errors = []
    if not isinstance(document, dict) or not document:
        return ["hardening: the deep map is missing"]
    report = reconcile(document, state, window=window, include_oracles=include_oracles)
    if report["rows_unbound"] > max_unbound:
        sample = ", ".join(row["id"] for row in report["unbound"][:5])
        errors.append(
            f"hardening: {report['rows_unbound']} risk row(s) of the deep map are not reconciled "
            f"into the ledger (allowed {max_unbound}): {sample}"
        )
    if planned is not None:
        score = canary_score(planned, detected)
        if not score["passed"]:
            errors.append(
                "hardening: canary round failed - detected "
                f"{score['detected']}/{score['planned']} injected bug(s), required {score['required']}"
            )
    return errors


# ------------------------------------------------------------------------- CLI


def _print(payload, as_json=True):
    print(json.dumps(payload, indent=2, sort_keys=True, default=str) if as_json else payload)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Hardening checks for the audit pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    cite = sub.add_parser("citation", help="Resolve a citation to its content and symbol")
    cite.add_argument("--target", required=True)
    cite.add_argument("--ref", required=True)
    cite.add_argument("--symbol")

    rec = sub.add_parser("reconcile", help="Reconcile deep-map risk rows with the ledger")
    rec.add_argument("--map", required=True)
    rec.add_argument("--state", required=True)
    rec.add_argument("--window", type=int, default=5)
    rec.add_argument("--include-tests", action="store_true")
    rec.add_argument("--include-oracles", action="store_true")

    can = sub.add_parser("canary", help="Score a canary round")
    can.add_argument("--plan", required=True)
    can.add_argument("--detected", required=True)
    can.add_argument("--required", type=int)

    gate = sub.add_parser("gate", help="Run the hardening gate against a run")
    gate.add_argument("--map", required=True)
    gate.add_argument("--state", required=True)
    gate.add_argument("--plan")
    gate.add_argument("--detected")
    gate.add_argument("--max-unbound", type=int, default=0)
    gate.add_argument("--include-oracles", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.command == "citation":
            result = bind_citation(args.ref, args.target, args.symbol)
            _print(result)
            return 0 if result.get("ok") else 1

        if args.command == "reconcile":
            result = reconcile(_json_load(args.map), _json_load(args.state),
                               window=args.window, include_tests=args.include_tests,
                               include_oracles=args.include_oracles)
            trimmed = dict(result)
            trimmed["bound"] = len(result["bound"])
            trimmed["unbound"] = [row["id"] for row in result["unbound"][:25]]
            _print(trimmed)
            return 0

        if args.command == "canary":
            result = canary_score(_json_load(args.plan), _json_load(args.detected), args.required)
            _print(result)
            return 0 if result["passed"] else 1

        if args.command == "gate":
            state = _json_load(args.state)
            document = _json_load(args.map)
            planned = _json_load(args.plan) if args.plan else None
            detected = _json_load(args.detected) if args.detected else None
            errors = gate_errors(state, document, planned=planned, detected=detected,
                                 max_unbound=args.max_unbound, include_oracles=args.include_oracles)
            _print({"ok": not errors, "errors": errors})
            return 0 if not errors else 1
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        _print({"ok": False, "error": str(exc)})
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
