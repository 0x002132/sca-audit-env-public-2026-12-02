import json
from collections import Counter

recs = []
with open("_raw/immunefi.jsonl", encoding="utf-8") as fh:
    for line in fh:
        line = line.strip()
        if line:
            recs.append(json.loads(line))

boiler = [r for r in recs if "Agent Instructions" in (r.get("title") or "")]
real = [r for r in recs if "Agent Instructions" not in (r.get("title") or "")]
print("total:", len(recs))
print("boilerplate ('Agent Instructions'):", len(boiler))
print("looks real:", len(real))

print("\nboilerplate has report_id?", Counter(bool(r.get("report_id")) for r in boiler))
print("boilerplate impact:", Counter(r.get("impact") for r in boiler))
print("boilerplate protocols:", len({r["protocol"] for r in boiler}))

print("\nbody length percentiles (all):")
lens = sorted(len(r.get("body") or "") for r in recs)
for p in (5, 25, 50, 75, 95):
    print(f"  p{p}: {lens[int(len(lens)*p/100)]:,}")

print("\n--- 3 boilerplate samples (url / body head) ---")
for r in boiler[:3]:
    print(" url:", r["url"])
    print(" body:", (r.get("body") or "")[:220].replace("\n", " / "))
    print()

print("--- 2 real samples (url / title / body head) ---")
for r in real[:2]:
    print(" url:", r["url"], "| title:", (r.get("title") or "")[:70])
    print(" body:", (r.get("body") or "")[:220].replace("\n", " / "))
    print()
