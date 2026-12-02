#!/usr/bin/env python3
"""bounty_band — kept as a thin alias of `program_terms.py band --program relay`.

The framework is data (`config/program-terms/<program>.json`) and the arithmetic lives in
`scripts/program_terms.py`, so a new target's terms are a file, not a rewrite. This alias exists
because earlier run notes cite `bounty_band.py`; it forwards every argument.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import program_terms  # noqa: E402


def main() -> int:
    argv = sys.argv[1:]
    if "--program" not in argv:
        argv += ["--program", "relay"]
    sys.argv = [sys.argv[0], "band"] + argv
    return program_terms.main()


if __name__ == "__main__":
    raise SystemExit(main())
