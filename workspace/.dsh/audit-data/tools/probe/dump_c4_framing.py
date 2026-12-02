#!/usr/bin/env python3
"""Show the RSC framing around a report body that text_nodes() failed to catch."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from probe_sources import flight_payload  # noqa: E402
from find_c4_site_content import get  # noqa: E402

slug = sys.argv[1] if len(sys.argv) > 1 else "2025-09-monad"
needle = sys.argv[2] if len(sys.argv) > 2 else "Proof of Concept"

fl = flight_payload(get(f"https://code4rena.com/reports/{slug}"))
print(f"{slug}: flight={len(fl):,}")
i = fl.find(needle)
print(f"\npertama '{needle}' pada offset {i:,}")
print("\n=== 900 char sebelum, sampai 400 sesudah ===")
print(repr(fl[max(0, i - 900):i + 400]))
