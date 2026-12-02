#!/usr/bin/env python3
"""Normalize Slither (Crytic) output into environment evidence.

Static analysis is bounded evidence, not a confirmed finding. The adapter keeps
the detector, impact, confidence, file, line, and the exact tool versions so a
pack can cite the tool result without turning it into a claim.

    python3 scripts/env_crytic.py --source contracts/Foo.sol --out crytic.json

Slither exits nonzero when it finds issues; success is read from its JSON
``success`` field instead of the process exit code.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
SCHEMA = "envcrytic/1"
IMPACT_MAP = {
    "CRITICAL": "CRITICAL",
    "HIGH": "HIGH",
    "MEDIUM": "MEDIUM",
    "LOW": "LOW",
    "INFORMATIONAL": "GUIDANCE",
    "OPTIMIZATION": "GUIDANCE",
}


class CryticError(RuntimeError):
    pass


def tool_version(executable: str, flag: str = "--version") -> str:
    try:
        completed = subprocess.run([executable, flag], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    match = re.search(r"(\d+\.\d+\.\d+)", completed.stdout or completed.stderr or "")
    return match.group(1) if match else "unknown"


def normalize(document: dict, source: str, slither_version: str, solc_version: str, exit_code: int) -> dict:
    if not document.get("success"):
        raise CryticError(str(document.get("error") or "slither reported success=false"))
    findings = []
    for detector in document.get("results", {}).get("detectors", []):
        check = str(detector.get("check") or "unknown")
        impact = IMPACT_MAP.get(str(detector.get("impact") or "").upper(), "GUIDANCE")
        description = re.sub(r"\s+", " ", str(detector.get("description") or "")).strip()[:500]
        elements = detector.get("elements") or []
        located = None
        for element in elements:
            mapping = element.get("source_mapping") or {}
            lines = mapping.get("lines") or []
            if lines and mapping.get("filename_relative"):
                located = (str(mapping["filename_relative"]), int(lines[0]))
                break
        if located is None:
            located = (source, 1)
        file_name, line = located
        findings.append({
            "kind": "static_analysis",
            "evidence_id": f"slither:{check}:{file_name}:{line}",
            "tool": "slither",
            "check": check,
            "severity": impact,
            "tool_impact": str(detector.get("impact") or ""),
            "confidence": str(detector.get("confidence") or ""),
            "file": file_name,
            "line": line,
            "ref": f"{file_name}:{line}",
            "text": description,
            "strength": "bounded",
        })
    findings.sort(key=lambda item: (item["file"], item["line"], item["check"]))
    counts = {}
    for finding in findings:
        counts[finding["severity"]] = counts.get(finding["severity"], 0) + 1
    return {
        "schema": SCHEMA,
        "ok": True,
        "tool": {"name": "slither", "version": slither_version, "solc": solc_version},
        "source": source,
        "exit_code": exit_code,
        "exit_code_note": "slither exits nonzero when findings exist; JSON success is authoritative",
        "findings": findings,
        "counts": {"total": len(findings), "by_impact": counts},
        "limitations": [
            "Static analysis evidence is bounded; a detector hit is not a confirmed finding.",
            "Only contracts the tool could compile were analyzed.",
            "A clean run is not proof that the target is safe.",
        ],
    }


def analyze(source: Path, timeout: int) -> dict:
    if not source.exists():
        raise CryticError(f"source does not exist: {source}")
    with tempfile.TemporaryDirectory(prefix="envcrytic-") as scratch:
        report = Path(scratch) / "slither.json"
        completed = subprocess.run(
            ["slither", str(source), "--json", str(report)],
            cwd=PROJECT, capture_output=True, text=True, timeout=timeout,
        )
        if not report.exists():
            raise CryticError(
                f"slither produced no JSON (exit {completed.returncode}): "
                f"{(completed.stderr or completed.stdout).strip()[-600:]}"
            )
        document = json.loads(report.read_text(encoding="utf-8"))
    return normalize(
        document, str(source), tool_version("slither"), tool_version("solc"), completed.returncode
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Normalize Slither findings as environment evidence")
    parser.add_argument("--source", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args(argv)

    try:
        result = analyze(Path(args.source).resolve(), args.timeout)
    except (CryticError, OSError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "out": str(out),
        "tool": result["tool"],
        "findings": result["counts"]["total"],
        "by_impact": result["counts"]["by_impact"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
