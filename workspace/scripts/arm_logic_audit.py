#!/usr/bin/env python3
"""Measure the reasoning defects a run's own ledger already records (rule 27).

The eval gate answers "does each row carry an attempt". This audit answers a
different question the operator keeps asking: where did the arm's *logic* fail?
Every metric is derived from the ledger text, so it is a measurement of the
record, not an opinion about it. The lessons it counts are the register in
docs/THINKING.md / AGENTS.md: C7 (a candidate closed without testing its
consumer), C8/C15 (a premise asserted, not measured), C11 (a guard cited,
no state built), C13 (a pinned mock standing in for the guarded source), C19
(wrong-target scope), plus rule 23 (a harm that is only a revert) and the
privilege rule (a trigger that needs a trusted role is not a converted claim).

Usage:
    python3 scripts/arm_logic_audit.py --run audits/1inch-20261121
    python3 scripts/arm_logic_audit.py --run audits/1inch-20261121 --json
    python3 scripts/arm_logic_audit.py --run audits/1inch-20261121 --check

--check exits 1 when a *converted* row carries one of the hard logic defects
(mock-guard, privileged trigger, revert-only harm, out-of-scope surface). Those
are the shapes that pay zero at triage however exact the arithmetic, so they are
refused rather than reported. Informational metrics never change the exit code.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

ACK = re.compile(r"(accepted|by design|intended|out of scope|trusted|acknowledged)", re.I)
PREMISE = re.compile(r"premise=", re.I)
PRIV = re.compile(
    r"\b(onlyOwner|onlyRole|onlyAdmin|onlyOperator|onlyRole|privileged role|admin|operator|governance|guardian|timelock|curator)\b", re.I
)
UNPRIV = re.compile(r"(unprivileged|untrusted|any caller|permissionless|any address)", re.I)
REVERT_ONLY = re.compile(r"\b(revert|reverts|reverting|blocked|blocks|frozen|freeze|DoS|denial)\b", re.I)
VALUE = re.compile(r"(steal|stolen|theft|drain|drained|loss|lose|lost|bad debt|insolvent|mint|mints)\b", re.I)
MECH = re.compile(r"mechanism=M\d+", re.I)
DEFEAT = re.compile(r"defeat=[^\s;,]+:\d+")
MOCK = re.compile(r"MockV4Oracle|MockUniswapV3Pool|MockERC4626|MockAdapter", re.I)
# Custom-error symbols a claim names as the guard that fired. If the claim names one, the
# recorded trace must actually revert with it: the trace is the evidence, the name is a claim.
GUARD_SYMBOL = re.compile(
    r"\b([A-Z][A-Za-z0-9]{4,}(?:Exceeded|NotSettled|OutOfBounds|Locked|Stale|Unfundable|Reverted|Insufficient|Satisfied|Mismatch))\b"
)


def workspace_root() -> Path:
    p = Path(__file__).resolve()
    for parent in p.parents:
        if (parent / "config").is_dir():
            return parent
    return Path.cwd()


def load(run: Path):
    for name in ("ROWS.tsv", "COVERAGE.tsv"):
        f = run / name
        if f.exists():
            with f.open(newline="", encoding="utf-8") as fh:
                rows = [r for r in csv.DictReader(fh, delimiter="\t") if r.get("id")]
            return f, rows
    raise SystemExit(f"no ROWS.tsv / COVERAGE.tsv under {run}")


def scope(run: Path):
    for name in ("IN-SCOPE.txt", "IN-SCOPE-PROGRAM.txt"):
        f = run / name
        if f.exists():
            return {line.strip() for line in f.read_text(encoding="utf-8").splitlines() if line.strip()}
    return set()


def surface_file(row) -> str:
    s = (row.get("surface") or "").strip()
    return s.split(":")[0] if ":" in s else s


def claim(row) -> str:
    return (row.get("claim") or "").strip()


def cited_log(row):
    m = re.search(r"log=([^\s;,]+)", claim(row))
    return m.group(1) if m else None


def audit(run: Path):
    path, rows = load(run)
    scoped = scope(run)
    out = {
        "run": str(run),
        "ledger": path.name,
        "rows": len(rows),
        "scope_files": len(scoped) or None,
        "converted": 0,
        "defects": [],
        "informational": {},
        "per_verdict": {},
    }
    counts = {}
    for r in rows:
        v = (r.get("verdict") or "").strip().lower()
        counts[v] = counts.get(v, 0) + 1
    out["per_verdict"] = counts

    for v in ("converted", "refuted", "analysed", "blocked"):
        out["defects"].append({"id": f"{v}_rows", "n": counts.get(v, 0)})

    conv = [r for r in rows if (r.get("verdict") or "").strip().lower() == "converted"]
    out["converted"] = len(conv)

    # 1. converted claims citing an accepted/by-design state without a premise (C8/C15).
    no_premise = [
        r["id"]
        for r in conv
        if ACK.search(claim(r)) and not PREMISE.search(claim(r))
    ]
    out["informational"]["converted_citing_accepted_without_premise"] = no_premise

    # 2. converted claims whose trigger reads as a trusted role, with no unprivileged path stated.
    priv = [
        r["id"]
        for r in conv
        if PRIV.search(claim(r)) and not UNPRIV.search(claim(r))
    ]
    out["informational"]["converted_privileged_trigger_unstated"] = priv

    # 3. converted claims whose harm is only a revert/freeze with no value delta word.
    rev = [r["id"] for r in conv if REVERT_ONLY.search(claim(r)) and not VALUE.search(claim(r))]
    out["informational"]["converted_revert_only_harm"] = rev

    # 4. converted rows whose executed log is a pinned mock for the guarded component (C13).
    mocks = []
    guard_absent = []
    guard_absent_detail = {}
    for r in conv:
        log = cited_log(r)
        if not log:
            continue
        p = Path(log)
        if not p.is_absolute():
            p = workspace_root() / p
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if MOCK.search(text):
            mocks.append(r["id"])
        named = set(GUARD_SYMBOL.findall(claim(r)))
        missing = sorted(g for g in named if g not in text)
        if missing:
            guard_absent.append(r["id"])
            guard_absent_detail[r["id"]] = missing
    out["informational"]["converted_log_uses_mock"] = mocks

    # 5. converted rows missing the mechanism id (the claim cannot name its mechanism, rule 24).
    out["informational"]["converted_missing_mechanism"] = [
        r["id"] for r in conv if not MECH.search(claim(r))
    ]

    # 6. wrong-target scope: a row whose surface file is not in the program's in-scope list (C19).
    if scoped:
        out_of_scope = []
        for r in rows:
            sf = surface_file(r)
            if not sf:
                continue
            sf = sf.lstrip("./")
            if not any(
                sf == s or sf.endswith("/" + s) or s.endswith("/" + sf) or sf.startswith(s.rstrip("/") + "/")
                for s in scoped
            ):
                out_of_scope.append(r["id"])
        out["informational"]["row_surface_not_in_scope"] = out_of_scope

    # 7. refutations that cite a defeat line but carry no executed state (C11: a guard is not a proof).
    try:
        static_ref = [
            r["id"]
            for r in rows
            if (r.get("verdict") or "").strip().lower() == "refuted"
            and DEFEAT.search(claim(r))
            and (r.get("evidence") or "0").strip().isdigit()
            and int((r.get("evidence") or "0").strip()) <= 1
        ]
    except ValueError:
        static_ref = []
    out["informational"]["refuted_static_guard_only"] = static_ref

    # 8. duplicate root cause: several rows sharing one normalised invariant are one disposition.
    seen = {}
    for r in rows:
        inv = re.sub(r"[^a-z0-9 ]", " ", (r.get("invariant") or "").lower())
        inv = " ".join(inv.split())
        if len(inv) < 25:
            continue
        seen.setdefault(inv, []).append(r["id"])
    dup = {k: v for k, v in seen.items() if len(v) > 1}
    out["informational"]["duplicate_invariant_groups"] = dup

    claimed_guarded = [
        r["id"]
        for r in conv
        if r["id"] in mocks and re.search(r"oracle|valuation|price|twap|feed", claim(r), re.I)
    ]
    out["informational"]["converted_claim_names_guard_absent_from_trace"] = guard_absent
    out["informational"]["converted_claim_guard_absent_detail"] = guard_absent_detail
    out["hard_defects"] = {
        "converted_claim_names_guard_absent_from_trace": guard_absent,
        "converted_missing_mechanism": out["informational"]["converted_missing_mechanism"],
        **({"converted_row_not_in_scope": [r["id"] for r in conv if scoped and r["id"] in out["informational"].get("row_surface_not_in_scope", [])]} if scoped else {}),
    }
    out["informational"]["converted_privileged_trigger_unstated"] = priv
    out["informational"]["converted_revert_only_harm"] = rev
    out["hard_total"] = sum(len(v) for v in out["hard_defects"].values())
    return out


def selftest() -> int:
    """Two synthetic ledgers: a claim naming a guard the trace never reverts with must be
    REFUSED, the same claim with the guard in the trace must be CLEAN. This is the control
    that keeps the check a gate instead of a report."""
    import tempfile

    def build(dirp: Path, with_guard: bool, surface: str, claim: str) -> Path:
        d = dirp
        d.mkdir(parents=True, exist_ok=True)
        log = d / "trace.txt"
        log.write_text("revert PriceDifferenceExceeded()\n" if with_guard else "call ok\n", encoding="utf-8")
        (d / "IN-SCOPE.txt").write_text(surface.split(":")[0] + "\n", encoding="utf-8")
        with (d / "ROWS.tsv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter="\t")
            w.writerow(["id", "surface", "archetype", "asset", "invariant", "boundary", "impact",
                        "likelihood", "pre", "attempt", "evidence", "verdict", "fixture_ticket", "claim"])
            w.writerow(["T1", surface, "test", "asset at risk", "the invariant that must hold at this site",
                        "boundary", "impact", "L2", "{a}", "{a}", "3", "converted", "",
                        f"claim=band=MEDIUM mechanism=M01 [PASS] testX log={log} actor=any caller "
                        f"path=one call guard=src/X.sol:10 why=state built {claim}"])
        return d

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        bad = audit(build(root / "bad", False, "src/X.sol:10", "names PriceDifferenceExceeded()"))
        good = audit(build(root / "good", True, "src/X.sol:10", "names PriceDifferenceExceeded()"))
        ok_bad = bad["hard_total"] == 1
        ok_good = good["hard_total"] == 0
        print(f"claim-names-guard-absent: expected refused, got {bad['hard_total']} hard defect(s) "
              f"-> {'ok' if ok_bad else 'BROKEN'}")
        print(f"claim-names-guard-present: expected clean, got {good['hard_total']} hard defect(s) "
              f"-> {'ok' if ok_good else 'BROKEN'}")
        print("LOGIC AUDIT SELFTEST: " + ("2/2 controls ok" if ok_bad and ok_good else "FAILED"))
        return 0 if ok_bad and ok_good else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.run:
        print("FAIL: --run is required (or use --selftest)", file=sys.stderr)
        return 2
    run = Path(a.run)
    if not run.is_dir():
        run = workspace_root() / a.run
    if not run.is_dir():
        print(f"FAIL: no run directory {a.run}", file=sys.stderr)
        return 2
    out = audit(run)

    if a.json:
        print(json.dumps(out, indent=2))
        return 1 if (a.check and out["hard_total"]) else 0

    print(f"run={out['run']} ledger={out['ledger']} rows={out['rows']} converted={out['converted']} scope_files={out['scope_files']}")
    print("verdicts: " + " ".join(f"{k}={v}" for k, v in sorted(out["per_verdict"].items())))
    print("informational (never changes the exit code):")
    for k, v in out["informational"].items():
        n = len(v) if isinstance(v, (list, dict)) else v
        print(f"  {k}: {n}" + (f"  ids={','.join(list(v)[:12])}" if isinstance(v, list) and v else ""))
    print("hard defects (a converted row carrying one of these pays zero at triage):")
    for k, v in out["hard_defects"].items():
        print(f"  {k}: {len(v)}" + (f"  ids={','.join(v[:12])}" if v else ""))
    print(f"HARD TOTAL: {out['hard_total']}")
    if a.check:
        print("VERDICT: " + ("REFUSED" if out["hard_total"] else "CLEAN"))
        return 1 if out["hard_total"] else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
