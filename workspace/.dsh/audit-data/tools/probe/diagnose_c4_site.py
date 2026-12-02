#!/usr/bin/env python3
"""Locate where finding bodies are lost for large site-only Code4rena reports.

The Monad page yields only its table of contents (3 KB) while BendDAO yields a
full 78 KB report, so something upstream of text_nodes() is dropping data.
This compares, per contest: raw HTML size, flight size, number and size of
text nodes, and how much of the report body survived.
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
    out, i, n = [], 0, len(flight)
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


def main():
    print(f"{'slug':34s} {'html':>11} {'flight':>11} {'node':>4} {'nodeB':>11} "
          f"{'bodyB':>9} {'PoC':>5}")
    for slug in SLUGS:
        try:
            html = get(f"https://code4rena.com/reports/{slug}")
        except Exception as e:
            print(f"{slug:34s} ERR {str(e)[:40]}")
            continue
        fl = flight_payload(html)
        nodes = text_nodes(fl)
        body = "".join(nodes)
        poc = body.count("Proof of Concept") + body.count("Recommended Mitigation")
        print(f"{slug:34s} {len(html):>11,} {len(fl):>11,} {len(nodes):>4} "
              f"{sum(len(x) for x in nodes):>11,} {len(body):>9,} {poc:>5}")

        # Where does the first finding body start, and is it in a node at all?
        i = fl.find("Proof of Concept")
        if i >= 0:
            # is that position inside a declared text node?
            inside = any(nd in fl[i:i + 200] for nd in nodes[:1])
            print(f"{'':34s}  'Proof of Concept' di flight pada offset {i:,} "
                  f"(node pertama berisi: {inside})")
        else:
            print(f"{'':34s}  'Proof of Concept' TIDAK ADA di flight")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
