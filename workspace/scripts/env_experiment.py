#!/usr/bin/env python3
"""Run the stage-1 (1,000-document) environment experiment.

The experiment answers only questions that can be answered without a model:

  dataset   token cost, exact and near duplicates, language mix, data errors
  splits    a frozen dev/holdout/canary split, written before any measurement
  retrieval can a target-derived query reach the source record (plumbing) and a
            near-duplicate sibling (a lexical relevance proxy) on holdout?
  pack      does the input compiler stay in budget and account for omissions?

The null control is one fixed generic query measured on the same holdout cases.
Self recall is circular by construction and is labelled plumbing, never
capability. Family recall uses near-duplicate report bodies as ground truth; it
is a lexical proxy, not mechanism relevance. No model endpoint means no causal
or capability claim, and the result says so.

    python3 scripts/env_experiment.py --write-splits
    python3 scripts/env_experiment.py --retrieval-sample 120 --pack-sample 24 \
        --out bench/env-corpus/experiment-1k.json

The split is written once and then frozen. Re-splitting requires deleting the
file deliberately and using a new salt; a changed case hash makes the experiment
refuse to run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from scripts.envbench import check_pack  # noqa: E402
from scripts.env_inventory import verify_inventory  # noqa: E402
from scripts.envpack import EnvPackError, build_pack, run_brain, verify_pin  # noqa: E402

CASES = PROJECT / "bench" / "env-corpus" / "cases.jsonl"
SPLITS = PROJECT / "bench" / "env-corpus" / "splits.json"
ENVSPEC = PROJECT / "env" / "envspec.json"
ASSESSMENT = PROJECT / "env" / "assessment.json"
FULL = PROJECT / ".state" / "env-corpus" / "selected.jsonl"
DEFAULT_OUT = PROJECT / ".state" / "env-experiment" / "experiment-1k.json"
CACHE = PROJECT / ".state" / "env-experiment" / "retrieval"
SCHEMA = "env-experiment/1"
SEVERITY_ORDER = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "OTHER")
CANARY_QUOTAS = {"CRITICAL": 10, "HIGH": 10, "MEDIUM": 8, "LOW": 8, "OTHER": 4}
NULL_QUERY = "smart contract vulnerability security issue"
# Shallow, pre-registered title taxonomy. It is lexical and coarse; it is not a
# mechanism label and never proves semantic relevance.
MECHANISM_CLASSES = {
    "reentrancy": ("reentran",),
    "oracle": ("oracle", "price feed", "chainlink", "pyth"),
    "liquidation": ("liquidat",),
    "access": ("access control", "onlyowner", "unauthorized", "permission", "privilege", "admin role", "owner"),
    "signature": ("signature", "replay", "ecrecover", "permit"),
    "accounting": ("rounding", "precision", "accounting", "decimal", "share", "index", "balance"),
    "transfer": ("erc20", "transfer", "fee-on-transfer", "approval", "allowance", "token"),
    "governance": ("governance", "vote", "proposal", "quorum"),
    "upgrade": ("upgrade", "proxy", "initializ"),
    "dos": ("denial", " dos", "grief", "revert", "block the", "freeze"),
    "mev": ("front-run", "frontrun", "mev", "sandwich", "slippage"),
    "math": ("overflow", "underflow", "division", "truncat"),
    "validation": ("missing", "lack", "unchecked", "validat", "input"),
    "timing": ("deadline", "timestamp", "expiry", "expire", "block.timestamp"),
}


def title_classes(title: str) -> set:
    lowered = str(title or "").lower()
    return {name for name, needles in MECHANISM_CLASSES.items() if any(needle in lowered for needle in needles)}


def canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json_atomic(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_suffix(path.suffix + ".tmp")
    scratch.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    scratch.replace(path)


def load_cases(path: Path = CASES) -> list:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{number}: {exc}") from exc
    return rows


def load_bodies(path: Path = FULL) -> dict:
    bodies = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        bodies[record["case_id"]] = record.get("content", "")
    return bodies


def percentile(values, fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(ordered[int(position)])
    weight = position - lower
    return float(ordered[lower] * (1 - weight) + ordered[upper] * weight)


def wilson(successes: int, total: int, z: float = 1.96) -> list:
    """95% Wilson interval, so a small holdout slice cannot be overclaimed."""
    if total <= 0:
        return [0.0, 0.0]
    rate = successes / total
    denominator = 1 + z * z / total
    centre = (rate + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(rate * (1 - rate) / total + z * z / (4 * total * total)) / denominator
    return [round(max(0.0, centre - margin), 4), round(min(1.0, centre + margin), 4)]


def rate(successes: int, total: int) -> dict:
    return {
        "successes": successes,
        "total": total,
        "rate": round(successes / total, 4) if total else 0.0,
        "wilson_95": wilson(successes, total),
    }


# --- frozen split -----------------------------------------------------------


def assign_splits(cases, salt: str, quotas=None, holdout_fraction: float = 0.4) -> dict:
    quotas = dict(quotas or CANARY_QUOTAS)
    buckets = defaultdict(list)
    for case in cases:
        buckets[case["severity"]].append(case["case_id"])
    splits = {"canary": [], "dev": [], "holdout": []}
    for severity in SEVERITY_ORDER:
        ordered = sorted(buckets.get(severity, []), key=lambda case_id: sha256_text(f"{salt}:{case_id}"))
        wanted = min(int(quotas.get(severity, 0)), max(0, len(ordered) - 1))
        canary = ordered[:wanted]
        remainder = ordered[wanted:]
        holdout_count = round(len(remainder) * holdout_fraction)
        if remainder and holdout_count == 0:
            holdout_count = 1
        splits["canary"].extend(canary)
        splits["holdout"].extend(remainder[:holdout_count])
        splits["dev"].extend(remainder[holdout_count:])
    for name in splits:
        splits[name].sort()
    ids = [case["case_id"] for case in cases]
    union = splits["canary"] + splits["dev"] + splits["holdout"]
    if sorted(union) != sorted(ids) or len(union) != len(set(union)):
        raise ValueError("split assignment is not a partition of the case set")
    return splits


def split_counts(cases, splits) -> dict:
    severity = {case["case_id"]: case["severity"] for case in cases}
    return {
        name: {
            "total": len(ids),
            "by_severity": dict(sorted(Counter(severity[case_id] for case_id in ids).items())),
        }
        for name, ids in splits.items()
    }


def write_splits(cases_path: Path, cases, salt: str, path: Path = SPLITS) -> dict:
    digest = sha256_file(cases_path)
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing.get("cases_sha256") != digest:
            raise ValueError(
                f"{path} was frozen against a different case file; delete it deliberately and use a new salt"
            )
        if existing.get("salt") != salt:
            raise ValueError(
                f"{path} was frozen with salt {existing.get('salt')!r}; delete it deliberately before using {salt!r}"
            )
        load_splits(path, cases, cases_path, salt)
        return existing
    splits = assign_splits(cases, salt)
    document = {
        "schema": "env-splits/1",
        "salt": salt,
        "frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "cases_path": str(cases_path.relative_to(PROJECT)),
        "cases_sha256": digest,
        "total": len(cases),
        "counts": split_counts(cases, splits),
        "splits": splits,
    }
    write_json_atomic(path, document)
    return document


def load_splits(path: Path, cases, cases_path: Path = CASES, salt=None) -> dict:
    if not path.exists():
        raise ValueError(f"{path} is missing; run --write-splits before any measurement")
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema") != "env-splits/1":
        raise ValueError(f"{path}: not an env-splits/1 document")
    if document.get("cases_sha256") != sha256_file(cases_path):
        raise ValueError(f"{path}: cases_sha256 does not match {cases_path}")
    if salt is not None and document.get("salt") != salt:
        raise ValueError(f"{path}: salt {document.get('salt')!r} does not match {salt!r}")
    splits = document.get("splits") or {}
    ids = [case["case_id"] for case in cases]
    union = list(splits.get("canary", [])) + list(splits.get("dev", [])) + list(splits.get("holdout", []))
    if sorted(union) != sorted(ids) or len(union) != len(set(union)):
        raise ValueError(f"{path}: split is not a partition of the case set")
    return document


# --- dataset ----------------------------------------------------------------


def normalize_line(line: str) -> str:
    return " ".join(str(line).split()).strip().lower()


def evenly_sample(items, count: int):
    if count <= 0 or not items:
        return []
    if len(items) <= count:
        return list(items)
    step = len(items) / count
    return [items[min(len(items) - 1, int((index + 0.5) * step))] for index in range(count)]


def line_blocks(content: str, block: int = 4, cap: int = 400) -> list:
    lines = [normalize_line(line) for line in str(content).splitlines() if normalize_line(line)]
    if not lines:
        return ["<empty>"]
    if len(lines) <= block:
        return ["\n".join(lines)]
    blocks = ["\n".join(lines[index:index + block]) for index in range(len(lines) - block + 1)]
    return evenly_sample(blocks, cap)


def minhash_signature(blocks, hashes: int = 32) -> bytes:
    digests = [hashlib.blake2b(block.encode("utf-8", "ignore"), digest_size=32).digest() for block in blocks]
    return bytes(min(digest[index] for digest in digests) for index in range(hashes))


def near_duplicate_report(cases, bodies, threshold: float = 0.7, estimate_floor: float = 0.5) -> dict:
    case_ids = [case["case_id"] for case in cases]
    block_sets = {}
    signatures = {}
    for case_id in case_ids:
        blocks = line_blocks(bodies.get(case_id, ""))
        block_sets[case_id] = set(blocks)
        signatures[case_id] = minhash_signature(blocks)
    pairs = []
    pairs_at_half = 0
    for left in range(len(case_ids)):
        first = case_ids[left]
        for right in range(left + 1, len(case_ids)):
            second = case_ids[right]
            estimate = sum(a == b for a, b in zip(signatures[first], signatures[second])) / len(signatures[first])
            if estimate < estimate_floor:
                continue
            union = block_sets[first] | block_sets[second]
            exact = len(block_sets[first] & block_sets[second]) / len(union) if union else 0.0
            if exact >= 0.5:
                pairs_at_half += 1
            if exact >= threshold:
                pairs.append([first, second, round(exact, 4)])
    return {
        "method": "4-line normalized blocks, 32 MinHash minima, exact Jaccard verification",
        "threshold": threshold,
        "pairs_at_or_above_0_5": pairs_at_half,
        "pairs_at_or_above_threshold": len(pairs),
        "pairs": pairs,
    }


def family_map(case_ids, pairs) -> tuple:
    parent = {case_id: case_id for case_id in case_ids}

    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    for left, right, _ in pairs:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_right] = root_left
    groups = defaultdict(list)
    for case_id in case_ids:
        groups[find(case_id)].append(case_id)
    families = {}
    membership = {}
    for root, members in sorted(groups.items()):
        if len(members) < 2:
            continue
        family_id = f"fam-{min(members)}"
        families[family_id] = sorted(members)
        for member in members:
            membership[member] = family_id
    return families, membership


def dataset_metrics(cases, bodies, budget_tokens: int, near=None) -> dict:
    errors = []
    token_counts = []
    token_by_severity = defaultdict(list)
    symptom_tokens = []
    exact = defaultdict(list)
    content_chars = []
    languages = Counter()
    titles = Counter()
    empty_symptoms = 0
    for case in cases:
        case_id = case["case_id"]
        body = bodies.get(case_id)
        if body is None:
            errors.append(f"{case_id}: missing body")
            continue
        if not body.strip():
            errors.append(f"{case_id}: empty body")
            continue
        if case.get("content_chars") not in (None, len(body)):
            errors.append(f"{case_id}: content_chars {case.get('content_chars')} != {len(body)}")
        tokens = math.ceil(len(body) / 4)
        token_counts.append(tokens)
        token_by_severity[case["severity"]].append(tokens)
        content_chars.append(len(body))
        symptom = str(case.get("symptom") or "").strip()
        if not symptom:
            empty_symptoms += 1
        else:
            symptom_tokens.append(math.ceil(len(symptom) / 4))
        exact[sha256_text(body)].append(case_id)
        languages[str(case.get("languages") or "unreported")] += 1
        titles[str(case.get("title") or "")] += 1

    duplicates = [ids for ids in exact.values() if len(ids) > 1]
    near = near or near_duplicate_report(cases, bodies)
    case_ids = [case["case_id"] for case in cases]
    families, membership = family_map(case_ids, near["pairs"])
    near_members = sum(len(members) for members in families.values())
    over_budget = sum(1 for tokens in token_counts if tokens > budget_tokens)
    return {
        "rows": len(cases),
        "bodies": len(bodies),
        "data_errors": errors,
        "error_rate": round(len(errors) / len(cases), 4) if cases else 0.0,
        "exact_duplicate_groups": len(duplicates),
        "exact_duplicate_rows": sum(len(ids) - 1 for ids in duplicates),
        "exact_duplicate_examples": duplicates[:5],
        "near_duplicates": {
            **near,
            "pairs": near["pairs"][:200],
            "pairs_truncated": max(0, len(near["pairs"]) - 200),
        },
        "near_duplicate_families": len(families),
        "near_duplicate_members": near_members,
        "near_duplicate_member_rate": round(near_members / len(cases), 4) if cases else 0.0,
        "family_sizes": dict(sorted(Counter(len(members) for members in families.values()).items())),
        "token_estimate": {
            "formula": "ceil(chars / 4)",
            "budget_tokens": budget_tokens,
            "total": sum(token_counts),
            "p50": percentile(token_counts, 0.5),
            "p90": percentile(token_counts, 0.9),
            "p99": percentile(token_counts, 0.99),
            "max": max(token_counts) if token_counts else 0,
            "over_budget_rows": over_budget,
            "over_budget_rate": round(over_budget / len(token_counts), 4) if token_counts else 0.0,
            "by_severity": {
                severity: {
                    "rows": len(values),
                    "p50": percentile(values, 0.5),
                    "p90": percentile(values, 0.9),
                    "max": max(values),
                }
                for severity, values in sorted(token_by_severity.items())
            },
        },
        "symptom_tokens": {
            "p50": percentile(symptom_tokens, 0.5),
            "p90": percentile(symptom_tokens, 0.9),
            "empty_rows": empty_symptoms,
            "body_to_symptom_ratio_p50": round(
                percentile(token_counts, 0.5) / max(1.0, percentile(symptom_tokens, 0.5)), 2
            ),
        },
        "content_chars": {
            "p50": percentile(content_chars, 0.5),
            "p90": percentile(content_chars, 0.9),
            "max": max(content_chars) if content_chars else 0,
        },
        "storage_bytes": sum(len(bodies.get(case["case_id"], "").encode("utf-8")) for case in cases),
        "languages": dict(languages.most_common()),
        "unreported_language_rows": languages.get("unreported", 0),
        "duplicate_titles": sum(count - 1 for count in titles.values() if count > 1),
    }


# --- sampling and retrieval -------------------------------------------------


def allocate(counts: dict, size: int) -> dict:
    total = sum(counts.values())
    if total <= 0 or size <= 0:
        return {key: 0 for key in counts}
    wanted = min(size, total)
    quotas = {key: min(value, int(wanted * value / total)) for key, value in counts.items()}
    remaining = wanted - sum(quotas.values())
    remainders = sorted(
        ((wanted * counts[key] / total - quotas[key], key) for key in counts),
        reverse=True,
    )
    for _, key in remainders:
        if remaining <= 0:
            break
        if quotas[key] < counts[key]:
            quotas[key] += 1
            remaining -= 1
    return quotas


def stratified_sample(rows, size: int, salt: str) -> list:
    buckets = defaultdict(list)
    for row in rows:
        buckets[row["severity"]].append(row)
    counts = {severity: len(buckets.get(severity, [])) for severity in SEVERITY_ORDER}
    quotas = allocate(counts, size)
    picked = []
    for severity in SEVERITY_ORDER:
        ordered = sorted(
            buckets.get(severity, []),
            key=lambda row: sha256_text(f"{salt}:{row['case_id']}"),
        )
        picked.extend(ordered[: quotas.get(severity, 0)])
    return sorted(picked, key=lambda row: row["case_id"])


def collect_result(result: dict, limit: int) -> dict:
    ordered = []
    impacts = {}
    titles = {}
    for key in ("top_findings", "top_chm_findings"):
        for record in result.get(key) or []:
            finding_id = int(record["finding_id"])
            impacts.setdefault(finding_id, str(record.get("impact") or "UNKNOWN").upper())
            titles.setdefault(finding_id, str(record.get("title") or "")[:200])
            if finding_id not in ordered:
                ordered.append(finding_id)
    return {
        "ids": ordered[:limit],
        "all_ids": ordered,
        "match_count": int(result.get("match_count") or 0),
        "status": str(result.get("status") or "UNKNOWN"),
        "impacts": {str(key): value for key, value in impacts.items()},
        "titles": {str(key): value for key, value in titles.items()},
    }


def prior_art_ids(query: str, limit: int) -> dict:
    started = time.monotonic()
    result = run_brain([
        "prior-art", "--query", query, "--runtime", "evm", "--mode", "all", "--limit", str(limit),
    ])
    payload = collect_result(result, limit)
    payload["elapsed_ms"] = round((time.monotonic() - started) * 1000, 1)
    return payload


def cached_prior_art(case, limit: int, cache_dir: Path, resume: bool) -> dict:
    query = str(case.get("symptom") or case.get("title") or "").strip()
    key = sha256_text(f"{query}|evm|{limit}")
    path = cache_dir / f"{case['case_id']}.json"
    if resume and path.exists():
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("query_sha256") == key:
            return record
    if not query:
        return {"case_id": case["case_id"], "query": "", "query_sha256": key, "error": "empty query"}
    modes = {}
    for mode in ("all", "any"):
        started = time.monotonic()
        try:
            result = run_brain([
                "prior-art", "--query", query, "--runtime", "evm",
                "--mode", mode, "--limit", str(limit),
            ])
        except EnvPackError as exc:
            return {"case_id": case["case_id"], "query": query, "query_sha256": key, "error": str(exc)[:300]}
        modes[mode] = {
            **collect_result(result, limit),
            "elapsed_ms": round((time.monotonic() - started) * 1000, 1),
        }
    record = {
        "case_id": case["case_id"],
        "query": query,
        "query_sha256": key,
        "modes": modes,
    }
    write_json_atomic(path, record)
    return record


def retrieval_metrics(records, families, membership, sampled_ids, finding_by_case,
                      source_classes, limit: int) -> dict:
    sibling_ids = {
        case_id: [member for member in families[membership[case_id]] if member != case_id]
        for case_id in sampled_ids
        if case_id in membership
    }
    by_id = {record["case_id"]: record for record in records}

    null_result = prior_art_ids(NULL_QUERY, limit)
    null_ids = set(null_result["ids"])
    null_class_map = {
        int(item): title_classes(title) for item, title in (null_result.get("titles") or {}).items()
    }
    null_class_union = set().union(*null_class_map.values()) if null_class_map else set()

    per_mode = {}
    for mode in ("all", "any"):
        hits_self = []
        hits_family = []
        hits_null = []
        hits_class = []
        hits_null_class = []
        eligible = 0
        class_eligible = 0
        per_class = defaultdict(lambda: {"eligible": 0, "hits": 0, "null_hits": 0})
        returned = 0
        errors = 0
        latencies = []
        unique = set()
        occurrences = 0
        impact_counts = Counter()
        for case_id in sampled_ids:
            record = by_id.get(case_id) or {}
            if record.get("error") or mode not in (record.get("modes") or {}):
                errors += 1
                continue
            payload = record["modes"][mode]
            ids = set(payload["ids"])
            unique.update(payload["ids"])
            occurrences += len(payload["ids"])
            impact_counts.update(payload.get("impacts", {}).values())
            latencies.append(payload.get("elapsed_ms", 0.0))
            if ids:
                returned += 1
            if finding_by_case.get(case_id) in ids:
                hits_self.append(case_id)
            siblings = sibling_ids.get(case_id, [])
            if siblings:
                eligible += 1
                sibling_numbers = {finding_by_case[item] for item in siblings if item in finding_by_case}
                if sibling_numbers & ids:
                    hits_family.append(case_id)
                if sibling_numbers & null_ids:
                    hits_null.append(case_id)

            classes = source_classes.get(case_id) or set()
            if classes:
                class_eligible += 1
                primary = next(name for name in MECHANISM_CLASSES if name in classes)
                per_class[primary]["eligible"] += 1
                returned_classes = set()
                for item in payload["ids"]:
                    returned_classes |= title_classes((payload.get("titles") or {}).get(str(item), ""))
                if classes & returned_classes:
                    hits_class.append(case_id)
                    per_class[primary]["hits"] += 1
                if classes & null_class_union:
                    hits_null_class.append(case_id)
                    per_class[primary]["null_hits"] += 1
        per_mode[mode] = {
            "self_recall": rate(len(hits_self), len(sampled_ids) - errors),
            "family_recall": rate(len(hits_family), eligible),
            "family_eligible_cases": eligible,
            "null_family_hit": rate(len(hits_null), eligible),
            "class_recall": rate(len(hits_class), class_eligible),
            "class_eligible_cases": class_eligible,
            "null_class_hit": rate(len(hits_null_class), class_eligible),
            "per_class": {
                name: {**values, "rate": round(values["hits"] / values["eligible"], 4) if values["eligible"] else 0.0}
                for name, values in sorted(per_class.items())
            },
            "return_rate": rate(returned, len(sampled_ids) - errors),
            "errors": errors,
            "latency_ms": {
                "mean": round(statistics.mean(latencies), 1) if latencies else 0.0,
                "p50": percentile(latencies, 0.5),
                "p90": percentile(latencies, 0.9),
            },
            "unique_yield": round(len(unique) / occurrences, 4) if occurrences else 0.0,
            "unique_ids": len(unique),
            "impact_mix": dict(impact_counts),
        }
    null_impacts = Counter(null_result["impacts"].values())
    return {
        "sample_size": len(sampled_ids),
        "limit": limit,
        "null_query": NULL_QUERY,
        "null_query_result": {
            "ids": null_result["ids"],
            "match_count": null_result["match_count"],
            "impact_mix": dict(null_impacts),
            "elapsed_ms": null_result["elapsed_ms"],
        },
        "family_eligible_cases": sum(1 for case_id in sampled_ids if sibling_ids.get(case_id)),
        "modes": per_mode,
        "notes": [
            "self_recall is circular plumbing: the query is derived from the same report body.",
            "family_recall target is another report with >=0.7 4-line-block Jaccard similarity; it measures duplicate recovery, not relevance, and is underpowered when few families exist.",
            "class_recall checks whether any returned title falls in the same shallow title-keyword class as the source; it is lexical and coarse, not a mechanism label.",
            "returned documents outside the frozen 1,000 cases are classified from their title in the prior-art response, so class recall is not limited to the sample.",
            "the null control is one fixed generic query; its interval is reported on the same eligible cases.",
        ],
    }


# --- pack checks ------------------------------------------------------------


def pack_metrics(cases, budget: int, sample_size: int, salt: str) -> dict:
    sampled = stratified_sample(cases, sample_size, salt)
    rows = []
    for case in sampled:
        signals = str(case.get("symptom") or case.get("title") or "").strip()
        started = time.monotonic()
        first = build_pack(signals, "evm", explicit_queries=[signals], verify=False)
        elapsed = round((time.monotonic() - started) * 1000, 1)
        second = build_pack(signals, "evm", explicit_queries=[signals], verify=False)
        row = check_pack(first, case, budget)
        row["deterministic"] = first["pack_sha256"] == second["pack_sha256"]
        row["elapsed_ms"] = elapsed
        row["omitted"] = int((first.get("omission_ledger") or {}).get("dropped", {}).get("budget", 0)) + int(
            (first.get("omission_ledger") or {}).get("dropped", {}).get("max_items", 0)
        )
        rows.append(row)
    total = len(rows)
    return {
        "sample_size": total,
        "determinism": rate(sum(1 for row in rows if row["deterministic"]), total),
        "budget_adherence": rate(sum(1 for row in rows if row["budget_ok"]), total),
        "omission_accounting": rate(sum(1 for row in rows if row["omission_ok"]), total),
        "provenance_completeness": rate(sum(1 for row in rows if row["provenance_ok"]), total),
        "tokens": {
            "p50": percentile([row["estimated_tokens"] for row in rows], 0.5),
            "p90": percentile([row["estimated_tokens"] for row in rows], 0.9),
            "max": max((row["estimated_tokens"] for row in rows), default=0),
        },
        "evidence_items": {
            "p50": percentile([row["evidence_items"] for row in rows], 0.5),
            "max": max((row["evidence_items"] for row in rows), default=0),
        },
        "elapsed_ms": {
            "p50": percentile([row["elapsed_ms"] for row in rows], 0.5),
            "p90": percentile([row["elapsed_ms"] for row in rows], 0.9),
        },
        "checks": rows,
    }


# --- assembly ---------------------------------------------------------------


def run(cases_path: Path, splits_path: Path, salt: str, retrieval_sample: int,
        pack_sample: int, limit: int, resume: bool, dataset_only: bool,
        cache_dir: Path) -> dict:
    envspec = json.loads(ENVSPEC.read_text(encoding="utf-8"))
    assessment = json.loads(ASSESSMENT.read_text(encoding="utf-8"))
    corpus_observed = verify_pin(envspec)
    environment = verify_inventory(envspec)
    if not environment.get("ok"):
        raise ValueError(
            "environment drift: " + ", ".join(
                key for key in ("added", "removed", "changed") if environment.get(key)
            )
        )
    cases = load_cases(cases_path)
    bodies = load_bodies()
    budget = int(envspec["input_pack"]["budget_tokens"])
    near = near_duplicate_report(cases, bodies)
    families, membership = family_map([case["case_id"] for case in cases], near["pairs"])
    dataset = dataset_metrics(cases, bodies, budget, near=near)

    splits_document = None
    splits_summary = None
    retrieval = None
    pack = None
    if not dataset_only:
        splits_document = load_splits(splits_path, cases, cases_path, salt)
        splits_summary = split_counts(cases, splits_document["splits"])
        holdout_ids = set(splits_document["splits"]["holdout"])
        holdout = [case for case in cases if case["case_id"] in holdout_ids]
        if retrieval_sample > 0:
            sampled = stratified_sample(holdout, retrieval_sample, f"{salt}:retrieval")
            records = []
            for case in sampled:
                records.append(cached_prior_art(case, limit, cache_dir, resume))
            source_classes = {
                case["case_id"]: title_classes(f"{case.get('title', '')} {case.get('query_title', '')}")
                for case in cases
            }
            retrieval = retrieval_metrics(
                records, families, membership, [case["case_id"] for case in sampled],
                {case["case_id"]: int(case["finding_id"]) for case in cases},
                source_classes, limit,
            )
            retrieval["sampled_case_ids"] = [case["case_id"] for case in sampled]
            retrieval["sampled_severity"] = dict(Counter(case["severity"] for case in sampled))
        if pack_sample > 0:
            pack = pack_metrics(holdout, budget, pack_sample, f"{salt}:pack")

    mechanical_failures = []
    if dataset["data_errors"]:
        mechanical_failures.append(f"{len(dataset['data_errors'])} dataset errors")
    if splits_document is None and not dataset_only:
        mechanical_failures.append("no frozen split")
    if pack:
        for metric in ("determinism", "budget_adherence", "omission_accounting", "provenance_completeness"):
            if pack[metric]["rate"] != 1.0:
                mechanical_failures.append(f"pack {metric} {pack[metric]['rate']} != 1.0")

    direction_status = "NOT_RUN"
    if retrieval:
        primary = retrieval["modes"]["all"]
        eligible = primary["class_eligible_cases"]
        baseline = primary["null_class_hit"]["rate"]
        lower = primary["class_recall"]["wilson_95"][0]
        if baseline >= 0.8:
            direction_status = "INCONCLUSIVE_NULL_SATURATED_PROXY"
            direction_reason = (
                f"the fixed-query baseline already scores {baseline} on {eligible} class-labeled cases; "
                "the class proxy cannot discriminate"
            )
        elif eligible < 100:
            direction_status = "INCONCLUSIVE_TOO_FEW_CLASS_LABELS"
            direction_reason = f"{eligible} holdout cases have a shallow title class; at least 100 are required"
        elif lower > baseline:
            direction_status = "SUPPORTED_LEXICAL"
            direction_reason = f"class recall lower bound {lower} clears the null baseline {baseline}; this is a lexical proxy only"
        else:
            direction_status = "FAILED_OR_UNPROVEN"
            direction_reason = f"class recall lower bound {lower} does not clear the null baseline {baseline}"
        retrieval["direction_status"] = direction_status
        retrieval["direction_reason"] = direction_reason

    result = {
        "schema": SCHEMA,
        "stage": "1k",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "inputs": {
            "cases": {"path": str(cases_path.relative_to(PROJECT)), "sha256": sha256_file(cases_path), "rows": len(cases)},
            "splits": {
                "path": str(splits_path.relative_to(PROJECT)),
                "sha256": sha256_file(splits_path) if splits_path.exists() else None,
                "salt": splits_document.get("salt") if splits_document else None,
            },
            "envspec_sha256": sha256_file(ENVSPEC),
            "assessment_sha256": sha256_file(ASSESSMENT),
            "corpus_pin_sha256": envspec["corpus"]["sha256"],
            "corpus_observed": corpus_observed,
            "environment": {
                "aggregate_sha256": environment.get("aggregate_sha256"),
                "file_count": environment.get("file_count"),
                "ok": environment.get("ok"),
            },
            "model_endpoint": "NOT_SUPPLIED",
        },
        "dataset": dataset,
        "splits": splits_summary,
        "retrieval": retrieval,
        "pack": pack,
        "gates": {
            "mechanical_failures": mechanical_failures,
            "mechanical_ok": not mechanical_failures,
            "retrieval_direction_status": direction_status,
            "capability_claimed": False,
            "model_required_metrics": "NOT_RUN",
            "decision": "UNVERIFIED" if not dataset_only else "DATASET_ONLY",
        },
        "interpretation": [
            "No model endpoint was supplied, so causal and capability metrics are NOT_RUN.",
            "Self recall proves the retrieval path is wired; it is not evidence that the right mechanism was found.",
            "Family recall uses near-duplicate bodies as ground truth; it measures lexical sibling recovery, not mechanism relevance.",
            "Token counts use ceil(chars/4), an estimate, not a tokenizer count.",
            "Timings are machine-dependent and are not part of the contract.",
            "The split is frozen; a different case hash or salt requires a deliberate re-split and a new baseline.",
        ],
    }
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Stage-1 environment experiment")
    parser.add_argument("--cases", default=str(CASES))
    parser.add_argument("--splits", default=str(SPLITS))
    parser.add_argument("--salt", default="env-split-v1")
    parser.add_argument("--write-splits", action="store_true")
    parser.add_argument("--retrieval-sample", type=int, default=120)
    parser.add_argument("--pack-sample", type=int, default=24)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--dataset-only", action="store_true")
    parser.add_argument("--no-resume", action="store_true")
    parser.add_argument("--cache", default=str(CACHE))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args(argv)

    cases_path = Path(args.cases)
    splits_path = Path(args.splits)
    try:
        cases = load_cases(cases_path)
        if args.write_splits:
            document = write_splits(cases_path, cases, args.salt, splits_path)
            print(json.dumps({
                "ok": True,
                "splits": str(splits_path),
                "total": document["total"],
                "counts": document["counts"],
            }, indent=2))
            return 0
        result = run(
            cases_path, splits_path, args.salt, args.retrieval_sample,
            args.pack_sample, args.limit, not args.no_resume, args.dataset_only,
            Path(args.cache),
        )
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2

    out = Path(args.out)
    write_json_atomic(out, result)
    summary = {
        "ok": result["gates"]["mechanical_ok"],
        "out": str(out),
        "dataset": {
            "rows": result["dataset"]["rows"],
            "duplicate_rows": result["dataset"]["exact_duplicate_rows"],
            "near_duplicate_member_rate": result["dataset"]["near_duplicate_member_rate"],
            "token_p50": result["dataset"]["token_estimate"]["p50"],
            "token_p90": result["dataset"]["token_estimate"]["p90"],
            "over_budget_rate": result["dataset"]["token_estimate"]["over_budget_rate"],
        },
        "splits": result["splits"],
        "retrieval": None if not result["retrieval"] else {
            "sample": result["retrieval"]["sample_size"],
            "eligible_families": result["retrieval"]["family_eligible_cases"],
            "self_recall": result["retrieval"]["modes"]["all"]["self_recall"]["rate"],
            "family_recall": result["retrieval"]["modes"]["all"]["family_recall"],
            "null_family_rate": result["retrieval"]["modes"]["all"]["null_family_hit"]["rate"],
            "class_recall": result["retrieval"]["modes"]["all"]["class_recall"],
            "null_class_rate": result["retrieval"]["modes"]["all"]["null_class_hit"]["rate"],
            "direction_status": result["retrieval"]["direction_status"],
        },
        "pack": None if not result["pack"] else {
            metric: result["pack"][metric]["rate"]
            for metric in ("determinism", "budget_adherence", "omission_accounting", "provenance_completeness")
        },
        "gates": result["gates"],
    }
    print(json.dumps(summary, indent=2))
    return 0 if result["gates"]["mechanical_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
