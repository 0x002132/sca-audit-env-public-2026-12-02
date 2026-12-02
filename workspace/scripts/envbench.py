#!/usr/bin/env python3
"""Measure the environment, not the model.

The benchmark checks the properties the environment contract can actually
enforce without a model endpoint:

  integrity            case manifest, case hash, severity counts, full-body hashes
  determinism          the same case produces the same pack hash twice
  budget               packs stay inside the pinned token budget
  omission accounting  included + dropped == returned, with zero undeclared omissions
  provenance           every evidence item is identified, sourced, and unique
  plumbing control     a symptom query retrieves its own corpus record (circular by
                       construction; recorded as plumbing, never as capability)

The semantic judge is NOT RUN unless an operator supplies a model endpoint, and
that limit is written into the result.

    python3 scripts/envbench.py --sample 12 --out .state/env-bench/report.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from scripts.env_inventory import verify_inventory  # noqa: E402
from scripts.envpack import build_pack, verify_pin  # noqa: E402

ENVSPEC = PROJECT / "env" / "envspec.json"
CASES = PROJECT / "bench" / "env-corpus" / "cases.jsonl"
MANIFEST = PROJECT / "bench" / "env-corpus" / "manifest.json"
FULL = PROJECT / ".state" / "env-corpus" / "selected.jsonl"
SCHEMA = "envbench/1"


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


def load_cases(path: Path) -> list:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{number}: {exc}") from exc
    return rows


def verify_dataset(cases, cases_path: Path, manifest: dict) -> dict:
    errors = []
    ids = [case.get("case_id") for case in cases]
    if len(ids) != len(set(ids)):
        errors.append("duplicate case_id values")
    declared_rows = int(manifest.get("cases", {}).get("rows", -1))
    if declared_rows != len(cases):
        errors.append(f"manifest rows {declared_rows} != case rows {len(cases)}")
    actual_sha = sha256_bytes(cases_path.read_bytes())
    if actual_sha != manifest.get("cases", {}).get("sha256"):
        errors.append("case file sha256 does not match the manifest")
    counts = {}
    for case in cases:
        counts[case["severity"]] = counts.get(case["severity"], 0) + 1
    if counts != manifest.get("selection", {}).get("counts_by_severity"):
        errors.append(f"severity counts {counts} do not match the manifest")

    verified_bodies = 0
    body_errors = []
    if FULL.exists():
        bodies = {}
        for line in FULL.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                bodies[record["case_id"]] = record.get("content", "")
        if len(bodies) != len(cases):
            body_errors.append(f"full-body rows {len(bodies)} != cases {len(cases)}")
        for case in cases:
            content = bodies.get(case["case_id"])
            if content is None:
                body_errors.append(f"{case['case_id']}: missing full body")
                continue
            if sha256_bytes(content.encode("utf-8")) != case["content_sha256"]:
                body_errors.append(f"{case['case_id']}: body sha256 mismatch")
                continue
            verified_bodies += 1
        if sha256_file(FULL) != manifest.get("full_bodies", {}).get("sha256"):
            body_errors.append("full-body file sha256 does not match the manifest")
    return {
        "errors": errors,
        "body_errors": body_errors,
        "rows": len(cases),
        "unique_ids": len(set(ids)),
        "severity_counts": counts,
        "cases_sha256": actual_sha,
        "full_bodies_verified": verified_bodies,
        "full_bodies_present": FULL.exists(),
    }


def sample_cases(cases, size: int, seed: int) -> list:
    if size <= 0:
        return []
    ordered = sorted(cases, key=lambda case: sha256_bytes(f"{seed}:{case['case_id']}".encode()))
    return ordered[: min(size, len(ordered))]


def check_pack(pack: dict, case: dict, budget: int) -> dict:
    evidence = pack.get("evidence") or []
    ledger = pack.get("omission_ledger") or {}
    dropped = ledger.get("dropped") or {}
    accounted = int(ledger.get("included", -1)) + int(dropped.get("budget", 0)) + int(dropped.get("max_items", 0))
    ids = [item.get("evidence_id") for item in evidence]
    required = ("evidence_id", "kind", "source_class", "source", "trust",
                "provenance", "text_sha256", "tokens", "reason", "query", "mode", "rank", "text")
    provenance_ok = all(
        all(item.get(field) is not None and item.get(field) != "" for field in required)
        and sha256_bytes(str(item.get("text") or "").encode("utf-8")) == item.get("text_sha256")
        for item in evidence
    ) and len(ids) == len(set(ids))
    return {
        "case_id": case["case_id"],
        "pack_sha256": pack.get("pack_sha256"),
        "evidence_items": len(evidence),
        "estimated_tokens": int(pack.get("budget", {}).get("estimated_tokens", -1)),
        "budget_ok": int(pack.get("budget", {}).get("estimated_tokens", 10 ** 9)) <= budget,
        "omission_ok": accounted == int(ledger.get("returned_unique", -2))
        and int(ledger.get("undeclared_omissions", 1)) == 0,
        "provenance_ok": provenance_ok,
        "target_retrieved": f"solodit:{case['finding_id']}" in set(ids),
    }


def run(cases_path: Path, manifest_path: Path, sample_size: int, seed: int) -> dict:
    envspec = json.loads(ENVSPEC.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cases = load_cases(cases_path)
    integrity = verify_dataset(cases, cases_path, manifest)
    if integrity["errors"] or integrity["body_errors"]:
        return {"schema": SCHEMA, "ok": False, "integrity": integrity}

    pin = envspec["corpus"]
    observed = verify_pin(envspec)
    database_sha = sha256_file(PROJECT / pin["path"])
    pin_ok = (
        observed["rows"] == int(pin["rows"])
        and observed["max_id"] == int(pin["max_id"])
        and database_sha == pin["sha256"]
    )
    environment = verify_inventory(envspec)

    sampled = sample_cases(cases, sample_size, seed)
    budget = int(envspec["input_pack"]["budget_tokens"])
    checks = []
    for case in sampled:
        signals = case.get("symptom") or case.get("query_title") or case["title"]
        first = build_pack(signals, "evm", explicit_queries=[signals], verify=False)
        second = build_pack(signals, "evm", explicit_queries=[signals], verify=False)
        checks.append({
            **check_pack(first, case, budget),
            "deterministic": first["pack_sha256"] == second["pack_sha256"],
        })

    total = len(checks) or 1
    metrics = {
        "sample_size": len(checks),
        "pack_determinism": round(sum(1 for c in checks if c["deterministic"]) / total, 4),
        "budget_adherence": round(sum(1 for c in checks if c["budget_ok"]) / total, 4),
        "omission_accounting": round(sum(1 for c in checks if c["omission_ok"]) / total, 4),
        "provenance_completeness": round(sum(1 for c in checks if c["provenance_ok"]) / total, 4),
        "retrieval_plumbing_control": round(sum(1 for c in checks if c["target_retrieved"]) / total, 4),
        "severity_coverage": integrity["severity_counts"],
    }
    required = ("pack_determinism", "budget_adherence", "omission_accounting", "provenance_completeness")
    ok = pin_ok and bool(environment.get("ok")) and all(metrics[name] == 1.0 for name in required)
    return {
        "schema": SCHEMA,
        "ok": ok,
        "corpus": {"pin_ok": pin_ok, "observed": observed, "sha256": database_sha},
        "environment": environment,
        "integrity": integrity,
        "sample": {"size": len(checks), "seed": seed, "case_ids": [c["case_id"] for c in checks]},
        "metrics": metrics,
        "checks": checks,
        "judge": {
            "status": "NOT_RUN",
            "reason": "no operator-supplied model endpoint; semantic review is not measured here",
        },
        "interpretation": [
            "retrieval_plumbing_control is circular by construction: the query is derived from the same report body.",
            "It proves the retrieval path works; it is not capability evidence and not proof of target validity.",
            "A zero score on a non-control metric is an environment failure, not a model failure.",
        ],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Benchmark the audit environment contract")
    parser.add_argument("--cases", default=str(CASES))
    parser.add_argument("--manifest", default=str(MANIFEST))
    parser.add_argument("--sample", type=int, default=12)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out")
    args = parser.parse_args(argv)

    try:
        result = run(Path(args.cases), Path(args.manifest), args.sample, args.seed)
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "checks"}, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
