#!/usr/bin/env python3
"""Measure a framing-agnostic report extractor against the four known cases.

The text-node framing catches BendDAO (361 KB) and Morpheus (577 KB) but only
6 KB of Monad and 60 KB of K2, even though the full HTML is verbatim in the
flight stream. This compares candidate strategies by how much real report body
(each "Proof of Concept" / "Recommended Mitigation" is a finding body) each one
recovers, so the winner is chosen on measurement rather than preference.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from probe_sources import flight_payload  # noqa: E402
from find_c4_site_content import get  # noqa: E402

SLUGS = ["2025-09-monad", "2026-04-k2", "2024-12-benddao-invitational",
         "2025-08-morpheus"]


def text_nodes(flight, min_len=200):
    out, i = [], 0
    while True:
        j = flight.find(":T", i)
        if j < 0:
            break
        k = flight.find(",", j)
        if k < 0:
            break
        try:
            length = int(flight[j + 2:k], 16)
        except ValueError:
            i = k + 1
            continue
        body = flight[k + 1:k + 1 + length]
        if len(body) == length and length > min_len:
            out.append(body)
        i = k + 1 + length
    return out


def strategy_nodes(flight):
    return "".join(text_nodes(flight))


def strategy_span(flight):
    """Slice from the first report heading to the last finding heading."""
    starts = [flight.find(t) for t in ("<h1", "<h2") if flight.find(t) >= 0]
    if not starts:
        return ""
    start = min(starts)
    end = flight.rfind("</h2>")
    if end < start:
        end = len(flight)
    tail = flight.find("</p>", end)
    if tail > 0:
        end = min(tail + 4, len(flight))
    return flight[start:end]


def strategy_all_nodes_plus_span(flight):
    nodes = strategy_nodes(flight)
    span = strategy_span(flight)
    return span if len(span) > len(nodes) else nodes


def score(doc):
    return {
        "bytes": len(doc),
        "h2": doc.count("<h2"),
        "poc": doc.count("Proof of Concept"),
        "mit": doc.count("Recommended Mitigation"),
    }


def main():
    fns = [("nodes", strategy_nodes), ("span", strategy_span),
           ("max(nodes,span)", strategy_all_nodes_plus_span)]
    print(f"{'slug':34s} {'strategy':18s} {'bytes':>10} {'h2':>4} {'PoC':>4} {'mit':>4}")
    for slug in SLUGS:
        fl = flight_payload(get(f"https://code4rena.com/reports/{slug}"))
        for name, fn in fns:
            s = score(fn(fl))
            print(f"{slug:34s} {name:18s} {s['bytes']:>10,} {s['h2']:>4} "
                  f"{s['poc']:>4} {s['mit']:>4}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
