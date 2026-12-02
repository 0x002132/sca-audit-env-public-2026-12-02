#!/usr/bin/env python3
"""Unified 4-Tier E2E Test Runner for All-Seeing Eyes."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import unittest
from pathlib import Path
from typing import Any

E2E_DIR = Path(__file__).resolve().parent
if str(E2E_DIR) not in sys.path:
    sys.path.insert(0, str(E2E_DIR))

from conftest_e2e import E2EConfig, set_config
from e2e_lib import DEFAULT_ASE_BIN, DEFAULT_DEFENSIVE_DIR

TIER_MODULES = {
    "1": "tier1_features",
    "2": "tier2_boundaries",
    "3": "tier3_cross_vm",
    "4": "tier4_real_targets",
    "followup": "tier_followup",
    "defensive": "test_defensive_e2e",
}


class RecordingTestResult(unittest.TextTestResult):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.test_records: list[dict[str, Any]] = []
        self._test_start: dict[str, float] = {}

    def startTest(self, test: unittest.TestCase) -> None:
        self._test_start[test.id()] = time.perf_counter()
        super().startTest(test)

    def _record(self, test: unittest.TestCase, status: str, detail: str = "") -> None:
        t0 = self._test_start.pop(test.id(), time.perf_counter())
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        self.test_records.append(
            {
                "id": test.id(),
                "status": status,
                "elapsed_ms": elapsed_ms,
                "detail": detail,
            }
        )

    def addSuccess(self, test: unittest.TestCase) -> None:
        super().addSuccess(test)
        self._record(test, "PASS")

    def addFailure(self, test: unittest.TestCase, err: Any) -> None:
        super().addFailure(test, err)
        self._record(test, "FAIL", self._exc_info_to_string(err, test))

    def addError(self, test: unittest.TestCase, err: Any) -> None:
        super().addError(test, err)
        self._record(test, "ERROR", self._exc_info_to_string(err, test))

    def addSkip(self, test: unittest.TestCase, reason: str) -> None:
        super().addSkip(test, reason)
        self._record(test, "SKIP", reason)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run All-Seeing Eyes 4-tier E2E test suite")
    parser.add_argument(
        "--tiers",
        default="1,2,3",
        help="Comma-separated tiers to run: 1,2,3,4,defensive (default: 1,2,3)",
    )
    parser.add_argument(
        "--ase-bin",
        default=str(DEFAULT_ASE_BIN),
        help=f"Path to ase CLI binary/wrapper (default: {DEFAULT_ASE_BIN})",
    )
    parser.add_argument(
        "--defensive-dir",
        default=str(DEFAULT_DEFENSIVE_DIR),
        help=f"Path to defensive scripts directory (default: {DEFAULT_DEFENSIVE_DIR})",
    )
    parser.add_argument(
        "--mode",
        choices=("live", "mock"),
        default="live",
        help="Execution mode (default: live)",
    )
    parser.add_argument(
        "--output-json",
        default="",
        help="Optional path to write structured JSON E2E summary & Tier 4 metrics",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Verbose unittest output",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    requested_tiers = [t.strip().lower() for t in args.tiers.split(",") if t.strip()]
    unknown = [t for t in requested_tiers if t not in TIER_MODULES]
    if unknown:
        print(f"ERROR: Unknown tier(s): {unknown}. Valid: {list(TIER_MODULES)}", file=sys.stderr)
        return 2

    os.environ["ASE_BIN"] = str(args.ase_bin)
    os.environ["ASE_DEFENSIVE_DIR"] = str(args.defensive_dir)
    os.environ["ASE_E2E_MODE"] = args.mode
    os.environ["ASE_RUN_DEFENSIVE"] = "1" if "defensive" in requested_tiers else "0"

    cfg = E2EConfig(
        ase_bin=Path(args.ase_bin),
        defensive_dir=Path(args.defensive_dir),
        mode=args.mode,
        output_json=Path(args.output_json) if args.output_json else None,
    )
    set_config(cfg)

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for tier in requested_tiers:
        mod_name = TIER_MODULES[tier]
        mod = __import__(mod_name)
        suite.addTests(loader.loadTestsFromModule(mod))

    runner = unittest.TextTestRunner(
        verbosity=2 if args.verbose else 1,
        resultclass=RecordingTestResult,
    )
    t_start = time.perf_counter()
    try:
        result: RecordingTestResult = runner.run(suite)  # type: ignore[assignment]
    finally:
        tier4_metrics = list(cfg.tier4_metrics)
        followup_metrics = dict(cfg.followup_metrics)
        cfg.cleanup()

    wall_ms = round((time.perf_counter() - t_start) * 1000.0, 3)
    passed = sum(1 for r in result.test_records if r["status"] == "PASS")
    failed = len(result.failures)
    errors = len(result.errors)
    skipped = len(result.skipped)

    summary = {
        "tiers": requested_tiers,
        "mode": args.mode,
        "ase_bin": str(args.ase_bin),
        "defensive_dir": str(args.defensive_dir),
        "total_run": result.testsRun,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "skipped": skipped,
        "wall_ms": wall_ms,
        "success": result.wasSuccessful(),
        "tier4_metrics": tier4_metrics,
        "followup_metrics": followup_metrics,
        "tests": result.test_records,
    }

    if args.output_json:
        out_p = Path(args.output_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
