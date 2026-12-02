#!/usr/bin/env python3
"""Coverage algebra view over a COVERAGE.tsv. Exit code is eval.py's, so the two gates
cannot disagree by construction.

    python3 audits/cetus-sui-20261113/model.py audits/cetus-sui-20261113/COVERAGE.clmm.tsv

Prints per-verdict counts and the mean coverage of the closed rows, then delegates the row
legality checks to eval.main().
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval as gate  # noqa: E402


def main():
    if len(sys.argv) != 2:
        print("usage: model.py <coverage.tsv>")
        return 2
    path = sys.argv[1]
    rows, _ = gate.load(path)
    if rows is None:
        return 1
    st, bad, closed, cov_sum = gate.check(rows)
    print(f"model: rows={len(rows)} closed={closed} "
          f"mean_coverage={round(cov_sum / closed, 3) if closed else 0.0} defects={len(bad)}")
    print(f"model: {st}")
    return gate.main(["--rows", path])


if __name__ == "__main__":
    sys.exit(main())
