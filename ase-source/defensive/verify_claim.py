"""CLI & library entrypoint for PoC-free defensive claim verification."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# Allow running directly as `python3 defensive/verify_claim.py`
if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from defensive.ase_client import AseClient, AseClientError, DEFAULT_ASE_BIN
from defensive.models import ClaimSpec, SchemaValidationError, VALID_CLAIM_TYPES, VALID_VERDICTS, VerificationReport
from defensive.pillars import build_verification_report
from defensive.safety import (
    SafetyViolationError,
    validate_claim_payload,
    validate_no_target_read_path,
    validate_safe_output_path,
)
from defensive.smt_verifier import verify_abstract_model


def load_claim_spec(spec_path: str | Path) -> ClaimSpec:
    resolved = validate_no_target_read_path(spec_path)
    if not resolved.exists():
        raise SchemaValidationError(f"Claim spec not found: {resolved}")
    try:
        raw = json.loads(resolved.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SchemaValidationError(f"Invalid JSON in claim spec {resolved}: {exc}") from exc
    validate_claim_payload(raw)
    return ClaimSpec.from_dict(raw)


def verify_claim(
    claim: ClaimSpec,
    *,
    db_path: str | Path | None = None,
    fixture_path: str | Path | None = None,
    ase_bin: str | Path = DEFAULT_ASE_BIN,
    depth: int = 5,
    budget_lines: int = 120,
) -> VerificationReport:
    """Verify a ClaimSpec against either a live `bin/ase` DB or an offline fixture."""
    validate_claim_payload(claim.to_dict())
    client = AseClient(db_path=db_path, fixture_path=fixture_path, ase_bin=ase_bin)

    target_repo = claim.target.repo or claim.target_repo
    sibling_sym = claim.control.sibling_symbol
    sibling_repo = sibling_sym.split("::", 1)[0] if "::" in sibling_sym else target_repo

    stats = client.stats()
    target_slice = client.query_slice(
        claim.target.symbol, depth=depth, budget_lines=budget_lines, repo=target_repo
    )
    sibling_slice = (
        client.query_slice(sibling_sym, depth=depth, budget_lines=budget_lines, repo=sibling_repo)
        if sibling_sym
        else None
    )
    callgraph = client.query_callgraph(claim.target.symbol, direction="both", depth=depth, repo=target_repo)
    if (
        client.mode == "live_db"
        and target_slice.language.strip().lower() == "move"
        and callgraph.unprivileged_reachable is False
        and callgraph.entrypoints
    ):
        for ep in callgraph.entrypoints[:6]:
            if (
                isinstance(ep, dict)
                and ep.get("is_unprivileged_callable") is False
                and not ep.get("guards")
                and ep.get("fqn")
            ):
                try:
                    ep_slice = client.query_slice(
                        str(ep["fqn"]),
                        depth=1,
                        budget_lines=30,
                        repo=str(ep.get("repo") or target_repo),
                    )
                    ep["guards"] = ep_slice.guards
                except AseClientError:
                    pass
    state_arg = claim.target.state_vars[0] if claim.target.state_vars else ""
    stateflow = client.query_stateflow(state=state_arg, repo=target_repo)
    storage = client.query_storage(contract=claim.target.contract, repo=target_repo)
    seam_repo_filter = "" if target_repo in {"", "unknown"} else target_repo
    seams = client.query_seams(repo=seam_repo_filter)
    recovery_symbol = (
        ""
        if (claim.recovery_claim.claims_permanent_freeze or claim.claim_type == "permanent_freeze")
        else claim.target.symbol
    )
    recovery = client.query_recovery(symbol=recovery_symbol, repo=target_repo)
    smt_result = verify_abstract_model(claim.abstract_model, compiler_spec=claim.compiler_smt)

    return build_verification_report(
        claim=claim,
        mode=client.mode,
        target_slice=target_slice,
        sibling_slice=sibling_slice,
        callgraph=callgraph,
        stateflow=stateflow,
        storage=storage,
        seams=seams,
        recovery=recovery,
        stats=stats,
        smt_result=smt_result,
    )


def render_markdown(report: VerificationReport) -> str:
    d = report.to_dict()
    lines = [
        f"# Defensive Verification Report: {report.claim_id}",
        "",
        f"- **Title**: {report.title}",
        f"- **Claim Type**: `{report.claim_type}`",
        f"- **Mode**: `{report.mode}`",
        f"- **Verdict**: **{report.verdict}** (confidence: `{report.confidence}`)",
        "",
        "## 5-Pillar Evaluation",
        "| Pillar | Status | Summary | Evidence |",
        "|---|---|---|---|",
    ]
    for name, p in report.pillars.items():
        ev = ", ".join(p.evidence_refs[:4]) if p.evidence_refs else "-"
        lines.append(f"| `{name}` | `{p.status}` | {p.summary} | {ev} |")

    fl = report.four_link_summary
    lines.extend(
        [
            "",
            "## 4-Link Proof Summary (`SKILL.md:31-35`)",
            f"- Link 1 (Upstream Entrypoint & Guard Order): `{fl.link1_upstream_entry}`",
            f"- Link 2 (Unprivileged Attacker Control): `{fl.link2_unprivileged}`",
            f"- Link 3 (Downstream Consumer / Seam): `{fl.link3_consumer}`",
            f"- Link 4 (Delta vs. Honest Control): `{fl.link4_delta_vs_control}`",
            "",
            "## Bounded SMT Check",
            f"- Backend: `{report.smt_result.backend}` | Available: `{report.smt_result.available}` | Target: `{report.smt_result.target_sat}` | Control: `{report.smt_result.control_sat}`",
        ]
    )
    if report.smt_result.abstract_witness:
        lines.append(f"- Witness: `{json.dumps(report.smt_result.abstract_witness, sort_keys=True)}`")

    if report.falsification_reasons:
        lines.extend(["", "## Falsification Reasons"])
        for reason in report.falsification_reasons:
            lines.append(f"- {reason}")

    lines.extend(["", "## Limitations & Static Gaps"])
    for lim in report.limitations:
        lines.append(f"- {lim}")

    lines.extend(
        [
            "",
            "## Safety Attestation",
            f"- `weaponized_payloads`: `{d['safety_attestation']['weaponized_payloads']}`",
            f"- `target_edits`: `{d['safety_attestation']['target_edits']}`",
        ]
    )
    return "\n".join(lines) + "\n"


def _write_outputs(report: VerificationReport, fmt: str, out_arg: str | None) -> None:
    json_text = json.dumps(report.to_dict(), indent=2) + "\n"
    md_text = render_markdown(report)

    if out_arg is None:
        if fmt == "json":
            sys.stdout.write(json_text)
        elif fmt == "markdown":
            sys.stdout.write(md_text)
        else:
            sys.stdout.write(json_text)
            sys.stdout.write("\n---\n\n")
            sys.stdout.write(md_text)
        return

    out_path = validate_safe_output_path(out_arg)
    if out_path.is_dir() or str(out_arg).endswith("/"):
        out_path.mkdir(parents=True, exist_ok=True)
        stem = report.claim_id.lower()
        if fmt in {"json", "both"}:
            (out_path / f"{stem}.json").write_text(json_text, encoding="utf-8")
        if fmt in {"markdown", "both"}:
            (out_path / f"{stem}.md").write_text(md_text, encoding="utf-8")
    else:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if fmt == "json":
            out_path.write_text(json_text, encoding="utf-8")
        elif fmt == "markdown":
            out_path.write_text(md_text, encoding="utf-8")
        else:
            out_path.with_suffix(".json").write_text(json_text, encoding="utf-8")
            out_path.with_suffix(".md").write_text(md_text, encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="PoC-free defensive claim verifier powered by All-Seeing Eyes."
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--db", help="Path to indexed ASE SQLite DB")
    src.add_argument("--fixture", help="Path to offline JSON fixture file or directory")

    parser.add_argument("--claim-spec", help="Path to declarative ClaimSpec JSON")
    parser.add_argument("--symbol", help="Target symbol when running ad-hoc without --claim-spec")
    parser.add_argument(
        "--claim-type",
        choices=sorted(VALID_CLAIM_TYPES),
        help="Claim type when running ad-hoc without --claim-spec",
    )
    parser.add_argument("--sibling", default="", help="Optional sibling control symbol")
    parser.add_argument("--state", default="", help="Optional target state variable")
    parser.add_argument("--repo", default="", help="Optional target repo name")
    parser.add_argument("--language", default="unknown", help="Language hint for ad-hoc mode")
    parser.add_argument("--ase-bin", default=DEFAULT_ASE_BIN, help="Path to bin/ase executable")
    parser.add_argument("--format", choices=("json", "markdown", "both"), default="json")
    parser.add_argument("--json", action="store_true", help="Alias for --format json")
    parser.add_argument("--out", help="Output file or directory path")
    parser.add_argument("--depth", type=int, default=5)
    parser.add_argument("--budget-lines", type=int, default=120)
    parser.add_argument("--expect", choices=sorted(VALID_VERDICTS), help="Expected verdict")
    parser.add_argument("--strict", action="store_true", help="Exit 3 if verdict is INCONCLUSIVE")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 1 if exc.code != 0 else 0

    try:
        if args.claim_spec:
            claim = load_claim_spec(args.claim_spec)
        else:
            if not args.symbol or not args.claim_type:
                sys.stderr.write("Error: either --claim-spec or (--symbol and --claim-type) is required.\n")
                return 1
            ad_hoc: dict[str, Any] = {
                "schema_version": "1.0",
                "claim_id": f"ADHOC-{args.symbol}",
                "title": f"Ad-hoc {args.claim_type} check on {args.symbol}",
                "target_repo": args.repo or "unknown",
                "language": args.language,
                "claim_type": args.claim_type,
                "target": {
                    "symbol": args.symbol,
                    "state_vars": [args.state] if args.state else [],
                    "repo": args.repo,
                },
                "control": {"sibling_symbol": args.sibling},
                "links": {"downstream_consumers": [args.state or args.symbol]},
            }
            validate_claim_payload(ad_hoc)
            claim = ClaimSpec.from_dict(ad_hoc)

        report = verify_claim(
            claim,
            db_path=args.db,
            fixture_path=args.fixture,
            ase_bin=args.ase_bin,
            depth=args.depth,
            budget_lines=args.budget_lines,
        )
        out_fmt = "json" if args.json else args.format
        _write_outputs(report, out_fmt, args.out)
    except (SafetyViolationError, SchemaValidationError, AseClientError, OSError) as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 1

    if args.strict and report.verdict == "INCONCLUSIVE":
        return 3
    if args.expect and report.verdict != args.expect:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
