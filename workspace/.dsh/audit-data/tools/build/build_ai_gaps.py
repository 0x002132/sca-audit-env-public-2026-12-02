#!/usr/bin/env python3
"""Compatibility wrapper for the approved read-only corpus gap report."""
from pathlib import Path
import subprocess
import sys


PROJECT = Path(__file__).resolve().parents[4]
AUDIT_BRAIN = PROJECT / "scripts" / "audit_brain.py"


if __name__ == "__main__":
    raise SystemExit(subprocess.call(
        [sys.executable, str(AUDIT_BRAIN), "gaps"],
        cwd=PROJECT,
    ))
