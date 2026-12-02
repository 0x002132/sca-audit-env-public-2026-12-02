#!/usr/bin/env python3
"""Validity preflight: five gates a finding must clear before it is filed.

AGENTS.md "Validity Gates (pre-file)" is the prose form of this file. The gates
are code so that a report cannot pass by being well written.

    python3 scripts/audit_preflight.py check --report report.json \\
        [--scope scope.json] [--known-issues known.json] [--target-root DIR] [--json]
    python3 scripts/audit_preflight.py refute --record refutation.json

Gates (each returns PASS | BLOCK | UNRESOLVED | SUGGEST_INFORMATIVE):

  0. LINT          claim-discipline lint from report_generator.lint_report (hard errors -> BLOCK)
  1. SCOPE         actor class and category against the program's exclusions (scope.json)
  2. DESIGN-INTENT tests, comments or fork lineage that assert the behaviour (target tree)
  3. BAND          loss_paragraph: who loses what value, in token units with a number
  4. DEDUP         known-issues overlap, corpus evidence, famous-class presumption
  5. PRE-MORTEM    likely_objections with measured refutations; a triage rebuttal must cite code

Overall verdict = worst gate: BLOCK > UNRESOLVED > SUGGEST_INFORMATIVE > PASS.
Exit codes: 0 PASS, 2 BLOCK, 3 UNRESOLVED or SUGGEST_INFORMATIVE.

Rules on evidence, in both directions:
  * a claim that needs a measurement and has none is a BLOCK;
  * a refutation of an objection needs measured evidence (command + output_ref);
    an unmeasured refutation is a BLOCK, not a pass.
The gates never write files and never read the database directly.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import report_generator as rg  # noqa: E402  (lint rules live with the generator)

PASS, BLOCK, UNRESOLVED, SUGGEST = "PASS", "BLOCK", "UNRESOLVED", "SUGGEST_INFORMATIVE"
SEVERITY_ORDER = (PASS, SUGGEST, UNRESOLVED, BLOCK)

ACTOR_CLASSES = (
    "first_party", "third_party", "mixed", "trusted_role", "operator", "mev_searcher", "governance", "unknown",
)
OBJECTION_CLASSES = ("design_choice", "out_of_scope", "duplicate", "no_impact", "other")
# The triage rebuttals a reviewer reaches for first. One must be answered with code.
TRIAGE_CLASSES = ("design_choice", "out_of_scope", "duplicate", "no_impact")
IMPACT_NON_VALUE = ("delay", "grief", "cost_asymmetry", "liveness_temporary")

PARTY_WORDS = re.compile(
    r"\b(depositors?|borrowers?|lenders?|liquidators?|LPs?|users?|holders?|protocol|treasury|vault|"
    r"shareholders?|keepers?|operators?|position owners?|traders?|stakers?)\b",
    re.IGNORECASE,
)
LOSE_VERB = re.compile(r"\b(lose|loses|lost|loss|forfeits?|absorbs?|pays?\s+out|extracts?)\b", re.IGNORECASE)
VALUE_UNIT = re.compile(
    r"\b(USDC|USDT|DAI|WETH|ETH|WBTC|wstETH|tokens?|raw|decimals?|wei|USD)\b|\$\s?\d", re.IGNORECASE
)
NUMBER = re.compile(r"\d")
CODE_REF = re.compile(r"[A-Za-z0-9_./\-]+\.(?:sol|vy|rs|move|ts|js|go|py|cairo)\s*:\s*\d+")
MEASURED_MARK = re.compile(r"\bmeasured\b|\bforge\b|\bfork\b|\boutput\b|\.txt\b|\bPoC\b|\d+\s*(?:wei|raw|bps|USDC|%)",
                           re.IGNORECASE)

DESIGN_PHRASES = re.compile(
    r"by design|intentional(?:ly)?|intended (?:behaviou?r|to)|known issue|accepted risk|AUDIT-ACCEPTED|"
    r"documented (?:behaviou?r|as)|won'?t fix|expected behaviou?r",
    re.IGNORECASE,
)
FORK_LINEAGE = re.compile(
    r"\b(compound|aave|uniswap v2|uniswap v3|makerdao|maker|curve|yearn|erc-?4626 reference|openzeppelin|"
    r"sushiswap|balancer|chainlink)\b",
    re.IGNORECASE,
)
# Famous classes are presumed already known: a finding in one of these needs a dedup refutation.
FAMOUS_CLASSES = re.compile(
    r"first.depositor|inflation attack|donation attack|sandwich|reentran|tx\.origin|signature replay|"
    r"fee.on.transfer|share price manipulation|approve (?:race|front)",
    re.IGNORECASE,
)
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "when", "then", "what", "which", "while",
    "does", "not", "can", "are", "its", "only", "after", "before", "over", "under", "across", "through",
}
KEYWORDS = {
    "if", "for", "while", "require", "revert", "emit", "return", "function", "assert", "mapping", "keccak256",
    "address", "uint256", "returns", "modifier", "constructor", "event", "expect", "expectRevert", "vm",
}


def _verdict(gate: str, verdict: str, reasons: list) -> dict:
    return {"gate": gate, "verdict": verdict, "reasons": reasons}


def _as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _actor_class(report: dict) -> str | None:
    actor = report.get("actor")
    if isinstance(actor, dict):
        actor = actor.get("class")
    return actor.strip().lower() if isinstance(actor, str) and actor.strip() else None


# ---------------------------------------------------------------- gate 0
def gate_lint(report: dict) -> dict:
    errors, warnings = rg.lint_report(report)
    reasons = [f"ERROR {e}" for e in errors] + [f"WARNING {w}" for w in warnings]
    return _verdict("0-LINT", BLOCK if errors else PASS, reasons)


# ---------------------------------------------------------------- gate 1
def gate_scope(report: dict, scope: dict | None) -> dict:
    if scope is None:
        return _verdict("1-SCOPE", UNRESOLVED, ["no scope checklist supplied (--scope); program scope is unknown"])
    reasons = []
    actor = _actor_class(report)
    if actor is None:
        return _verdict("1-SCOPE", UNRESOLVED, ["report declares no actor.class; name the actor that triggers the path"])
    if actor not in ACTOR_CLASSES:
        reasons.append(f"actor.class {actor!r} is not one of {', '.join(ACTOR_CLASSES)}")
    if actor in {str(x).lower() for x in _as_list(scope.get("excluded_actor_classes"))}:
        return _verdict("1-SCOPE", BLOCK, reasons + [f"actor class {actor!r} is excluded by the program scope"])
    category = report.get("category")
    if category and category in set(_as_list(scope.get("excluded_categories"))):
        return _verdict("1-SCOPE", BLOCK, reasons + [f"category {category!r} is excluded by the program scope"])
    text = " ".join(str(report.get(f, "")) for f in ("title", "summary"))
    for clause in _as_list(scope.get("excluded_clauses")):
        if isinstance(clause, str) and clause and re.search(re.escape(clause), text, re.IGNORECASE):
            reasons.append(f"title/summary mention excluded clause {clause!r}; a human must decide scope")
            return _verdict("1-SCOPE", UNRESOLVED, reasons)
    # Actor class alone is not a verdict: third_party and mixed stay in scope unless excluded above.
    if scope.get("in_scope_actor_classes") and actor not in {str(x).lower() for x in scope["in_scope_actor_classes"]}:
        return _verdict("1-SCOPE", UNRESOLVED, reasons + [f"actor {actor!r} is not listed as in scope"])
    return _verdict("1-SCOPE", UNRESOLVED if reasons else PASS, reasons or [f"actor {actor!r} is not excluded"])


# ---------------------------------------------------------------- gate 2
def _symbols(report: dict, root: str | None) -> list:
    """Symbols the test scan searches for. Explicit target_symbols win; otherwise the
    calls made on the cited target lines (a heuristic: generic names are noisy, so
    findings should list target_symbols)."""
    if report.get("target_symbols"):
        return [s for s in _as_list(report["target_symbols"]) if isinstance(s, str)][:8]
    found = []
    if root and os.path.isdir(root):
        for ref in _as_list(report.get("target_refs")):
            m = re.match(r"^(.+?):(\d+)(?:-(\d+))?$", str(ref).strip())
            path = os.path.join(root, m.group(1)) if m else None
            if not path or not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8", errors="replace") as fh:
                lines = fh.read().splitlines()
            start, end = int(m.group(2)), int(m.group(3) or m.group(2))
            for line in lines[start - 1: end]:
                for call in re.finditer(r"\b([a-z_][A-Za-z0-9_]{3,})\s*\(", line):
                    name = call.group(1)
                    if name not in KEYWORDS and name not in found:
                        found.append(name)
    return found[:6]


def _scan_refs(root: str, refs: list) -> tuple:
    hits, missing = [], []
    for ref in refs:
        m = re.match(r"^(.+?):(\d+)(?:-(\d+))?$", ref.strip())
        if not m:
            missing.append(ref)
            continue
        path = os.path.join(root, m.group(1))
        if not os.path.isfile(path):
            missing.append(ref)
            continue
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
        if int(m.group(2)) > len(lines):
            missing.append(ref)
            continue
        start = max(1, int(m.group(2)) - 4)
        end = min(len(lines), int(m.group(3) or m.group(2)) + 4)
        for n in range(start, end + 1):
            if DESIGN_PHRASES.search(lines[n - 1]):
                hits.append(f"{m.group(1)}:{n} comment asserts intent: {lines[n - 1].strip()[:90]!r}")
    return hits, missing


def _scan_tests(root: str, symbols: list) -> list:
    hits = []
    if not symbols:
        return hits
    for dirpath, _, files in os.walk(root):
        if any(part in dirpath.split(os.sep) for part in ("node_modules", "lib", "out", "cache", ".git")):
            continue
        for fn in files:
            if not re.search(r"(test|spec)", fn, re.IGNORECASE) and "test" not in dirpath.lower():
                continue
            full = os.path.join(dirpath, fn)
            try:
                with open(full, encoding="utf-8", errors="replace") as fh:
                    lines = fh.read().splitlines()
            except OSError:
                continue
            for i, line in enumerate(lines):
                if any(re.search(r"\b%s\b" % re.escape(s), line) for s in symbols):
                    window = lines[i: i + 4]
                    if any(re.search(r"assert|expectRevert|expect\(", w) for w in window):
                        rel = os.path.relpath(full, root)
                        hits.append(f"{rel}:{i + 1} test asserts behaviour around {symbols[0]!r}")
                        break
            if len(hits) >= 20:
                return hits
    return hits


def gate_design_intent(report: dict, root: str | None) -> dict:
    reasons = []
    refutation = report.get("design_intent_refutation")
    refuted = isinstance(refutation, dict) and _measured_ok(refutation)
    lineage = report.get("fork_lineage")
    if isinstance(lineage, str) and FORK_LINEAGE.search(lineage):
        if not (isinstance(report.get("lineage_divergence"), dict) and _measured_ok(report["lineage_divergence"])):
            reasons.append(f"fork lineage {lineage!r} is a standard pattern; presumptive Informative unless a measured divergence is recorded")
            return _verdict("2-DESIGN-INTENT", SUGGEST, reasons)
    if root is None or not os.path.isdir(root):
        return _verdict("2-DESIGN-INTENT", UNRESOLVED, ["no --target-root; the design-intent scan did not run"])
    hits, missing = _scan_refs(root, _as_list(report.get("target_refs")))
    hits += _scan_tests(root, _symbols(report, root))
    if missing:
        reasons.append(f"target_refs not resolvable in the target tree: {missing[:4]}")
    if hits:
        if refuted:
            return _verdict("2-DESIGN-INTENT", PASS, reasons + [f"{len(hits)} intent signals, refuted with measured evidence"])
        return _verdict("2-DESIGN-INTENT", BLOCK, reasons + hits[:8] + [
            "a test or comment asserts this behaviour; record design_intent_refutation with measured evidence"
        ])
    return _verdict("2-DESIGN-INTENT", UNRESOLVED if missing else PASS, reasons or ["no intent signal found in the target tree"])


# ---------------------------------------------------------------- gate 3
def gate_band(report: dict) -> dict:
    text = report.get("loss_paragraph")
    if not isinstance(text, str) or not text.strip():
        return _verdict("3-BAND", BLOCK, ["loss_paragraph is required: WHO loses WHAT value, in token units"])
    reasons = []
    if not PARTY_WORDS.search(text):
        reasons.append("loss_paragraph names no party who loses value")
    if not LOSE_VERB.search(text):
        reasons.append("loss_paragraph states no loss verb (lose/absorb/extract)")
    if not (NUMBER.search(text) and VALUE_UNIT.search(text)):
        reasons.append("loss_paragraph has no value: a number with a token unit (USDC, WETH, raw, decimals, $)")
    if reasons:
        return _verdict("3-BAND", BLOCK, reasons)
    impact_type = [str(x).lower() for x in _as_list(report.get("impact_type"))]
    if impact_type and all(t in IMPACT_NON_VALUE for t in impact_type):
        return _verdict("3-BAND", SUGGEST, [
            f"impact_type {impact_type} is delay/grief/cost-asymmetry only; auto-suggest Informative"
        ])
    return _verdict("3-BAND", PASS, ["loss paragraph names a party, a loss verb, a number and a token unit"])


# ---------------------------------------------------------------- gate 4
def _tokens(text: str) -> set:
    return {t.lower() for t in re.findall(r"[A-Za-z][A-Za-z0-9]{4,}", text or "") if t.lower() not in STOPWORDS}


def gate_dedup(report: dict, known: list | None) -> dict:
    reasons = []
    title_tokens = _tokens(str(report.get("title", "")))
    if known is None:
        reasons.append("no known-issues list supplied (--known-issues); overlap not checked")
    else:
        for entry in known:
            overlap = title_tokens & _tokens(entry if isinstance(entry, str) else json.dumps(entry))
            if len(overlap) >= 3:
                return _verdict("4-DEDUP", BLOCK, reasons + [
                    f"known issue overlaps the title on {sorted(overlap)[:5]}: {str(entry)[:100]!r}"
                ])
    dedup = report.get("dedup") if isinstance(report.get("dedup"), dict) else {}
    has_corpus = bool(report.get("finding_ids") or report.get("check_ids") or report.get("prior_art_search_indices"))
    queries = _as_list(dedup.get("queries")) or _as_list(report.get("prior_art_queries"))
    if not has_corpus and len(queries) < 2:
        reasons.append("no corpus ids and fewer than 2 prior_art_queries; dedup evidence is missing")
        return _verdict("4-DEDUP", UNRESOLVED, reasons)
    text = " ".join(str(report.get(f, "")) for f in ("title", "category", "root_cause"))
    if FAMOUS_CLASSES.search(text):
        if isinstance(dedup.get("pattern_refutation"), dict) and _measured_ok(dedup["pattern_refutation"]):
            return _verdict("4-DEDUP", PASS, reasons + ["famous class; refuted as a duplicate with measured evidence"])
        return _verdict("4-DEDUP", SUGGEST, reasons + [
            "famous vulnerability class: presumed known; record dedup.pattern_refutation with measured evidence"
        ])
    return _verdict("4-DEDUP", UNRESOLVED if reasons else PASS, reasons or ["no known-issue overlap; corpus evidence present"])


# ---------------------------------------------------------------- gate 5
def _measured_ok(record: dict) -> bool:
    return (
        isinstance(record, dict)
        and record.get("measurement") == "measured"
        and bool(str(record.get("evidence_ref", "")).strip() or str(record.get("output_ref", "")).strip())
        and bool(str(record.get("command", "")).strip())
    )


def gate_premortem(report: dict) -> dict:
    objections = [o for o in _as_list(report.get("likely_objections")) if isinstance(o, dict)]
    if len(objections) < 2:
        return _verdict("5-PRE-MORTEM", BLOCK, [
            f"likely_objections needs >= 2 entries with refutations; found {len(objections)}"
        ])
    reasons, blocked = [], False
    triage = 0
    for i, obj in enumerate(objections, 1):
        name = obj.get("objection", f"#{i}")
        cls = obj.get("class")
        refutation = str(obj.get("refutation", "")).strip()
        if cls not in OBJECTION_CLASSES:
            reasons.append(f"objection {name!r}: class must be one of {', '.join(OBJECTION_CLASSES)}")
            blocked = True
        if len(refutation) < 80:
            reasons.append(f"objection {name!r}: refutation missing or under 80 chars")
            blocked = True
        if obj.get("measurement") != "measured" or not str(obj.get("evidence_ref", "")).strip():
            reasons.append(f"objection {name!r}: refutation is unmeasured (needs measurement=measured and evidence_ref)")
            blocked = True
        if cls in TRIAGE_CLASSES:
            triage += 1
            if not CODE_REF.search(refutation):
                reasons.append(f"triage rebuttal {name!r} ({cls}) cites no code reference file.ext:line")
                blocked = True
            if "\n\n" in refutation or len(refutation) > 1200:
                reasons.append(f"triage rebuttal {name!r} must be one paragraph of at most 1200 chars")
                blocked = True
    if triage == 0:
        reasons.append("no triage rebuttal (design_choice/out_of_scope/duplicate/no_impact) was anticipated")
        blocked = True
    return _verdict("5-PRE-MORTEM", BLOCK if blocked else PASS,
                    reasons or [f"{len(objections)} objections, all measured; {triage} triage rebuttal(s) cite code"])


# ---------------------------------------------------------------- driver
def run_checks(report: dict, scope: dict | None = None, known: list | None = None, root: str | None = None) -> dict:
    gates = [
        gate_lint(report),
        gate_scope(report, scope),
        gate_design_intent(report, root),
        gate_band(report),
        gate_dedup(report, known),
        gate_premortem(report),
    ]
    overall = max((g["verdict"] for g in gates), key=SEVERITY_ORDER.index)
    return {"verdict": overall, "gates": gates}


def validate_refutation(record: dict) -> list:
    """A refutation record is valid only with a measured command and its output reference."""
    errors = []
    if record.get("verdict") not in ("refuted", "confirmed", "not_reproduced"):
        errors.append("verdict must be refuted | confirmed | not_reproduced")
    if not str(record.get("claim", "")).strip():
        errors.append("claim is required: the exact claim being refuted")
    if record.get("measurement") != "measured":
        errors.append("measurement must be 'measured'; an unmeasured refutation is not evidence")
    if not str(record.get("command", "")).strip():
        errors.append("command is required: the exact command that produced the measurement")
    if not str(record.get("output_ref", "")).strip():
        errors.append("output_ref is required: the file (and line) holding the output")
    if not str(record.get("result_summary", "")).strip():
        errors.append("result_summary is required: the number or assertion result, with its unit")
    return errors


def _load(path: str):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _render(result: dict) -> str:
    out = [f"PREFLIGHT VERDICT: {result['verdict']}"]
    for g in result["gates"]:
        out.append(f"  [{g['gate']}] {g['verdict']}")
        for r in g["reasons"]:
            out.append(f"      - {r}")
    return "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    chk = sub.add_parser("check", help="run the five validity gates on a report.json")
    chk.add_argument("--report", required=True)
    chk.add_argument("--scope", help="program scope checklist JSON")
    chk.add_argument("--known-issues", help="JSON list of known-issue strings or objects")
    chk.add_argument("--target-root", help="audited checkout, for the design-intent scan")
    chk.add_argument("--json", action="store_true")
    ref = sub.add_parser("refute", help="validate a refutation record (measured evidence required)")
    ref.add_argument("--record", required=True)
    args = parser.parse_args(argv)

    if args.cmd == "refute":
        errors = validate_refutation(_load(args.record))
        if errors:
            print("REFUTATION INVALID:")
            for e in errors:
                print(f"  ✗ {e}")
            return 2
        print("REFUTATION OK: measured, command and output_ref present")
        return 0

    report = _load(args.report)
    if not isinstance(report, dict):
        print("report JSON must be an object")
        return 2
    scope = _load(args.scope) if args.scope else None
    known = _load(args.known_issues) if args.known_issues else None
    result = run_checks(report, scope, known, args.target_root)
    print(json.dumps(result, indent=2) if args.json else _render(result))
    return {PASS: 0, BLOCK: 2}.get(result["verdict"], 3)


if __name__ == "__main__":
    sys.exit(main())
