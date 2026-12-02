#!/usr/bin/env python3
"""lane_plan — group a target's files by language, order the lanes, assign agents.

Why this exists: a multi-language target (move + rust + sol + ts) was mapped as one
blob, so no subagent could own a disjoint lane and nobody could answer "which
language is audited first". This writes LANE-PLAN.tsv: one row per (language,
layer) group with the files that belong to it, a priority, and the agent that owns
it. Groups are disjoint by path, so two lanes never write the same file.

Order is decided by asset exposure and verifiability, not by file count:
  1 on-chain value code (move, sol, rust-anchor, cairo, sway, func, tact) — funds move here
  2 off-chain code that can set parameters or move funds (ts, js, go, python)
  3 non-executable evidence (md, json, yml, sh) — read last, never a finding surface
"""
import os, sys, collections

ONCHAIN = {".move", ".sol", ".cairo", ".sway", ".fc", ".tact"}
OFFCHAIN = {".ts", ".tsx", ".js", ".mjs", ".go", ".py", ".rs"}
NONCODE = {".md", ".json", ".yml", ".yaml", ".sh", ".txt", ".toml", ".csv", ".log"}
SKIP = {".git", "node_modules", "dist", "out", "target", "build", "cache", "artifacts", "typechain-types", "tests", "test"}

def walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP]
        for name in filenames:
            p = os.path.join(dirpath, name)
            yield os.path.relpath(p, root), os.path.splitext(name)[1].lower()

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "targets/ember"
    out = sys.argv[2] if len(sys.argv) > 2 else None
    lanes = collections.defaultdict(list)
    for rel, ext in walk(root):
        lang = ("onchain" if ext in ONCHAIN else "offchain" if ext in OFFCHAIN else
                "noncode" if ext in NONCODE or not ext else "unknown")
        layer = rel.split("/")[0] if "/" in rel else "."
        lanes[(lang, ext, layer)].append(rel)
    rows = []
    for (lang, ext, layer), files in sorted(lanes.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        prio = {"onchain": 1, "offchain": 2, "noncode": 3}.get(lang, 4)
        rows.append((prio, lang, ext or "(none)", layer, len(files), files))
    rows.sort()
    print(f"lane_plan: {root} — {len(rows)} lane(s)")
    print(f"{'prio':5}{'kind':10}{'ext':8}{'layer':24}{'files':>7}  first file")
    for prio, lang, ext, layer, n, files in rows:
        print(f"{prio:<5}{lang:10}{ext:8}{layer:24}{n:>7}  {files[0]}")
    if out:
        with open(out, "w") as fh:
            fh.write("priority\tkind\text\tlayer\tfiles\tagent\tfile_list\n")
            for i, (prio, lang, ext, layer, n, files) in enumerate(rows, 1):
                fh.write(f"{prio}\t{lang}\t{ext}\t{layer}\t{n}\tlane-{i}-{ext.strip('.') or 'x'}\t{','.join(files[:50])}\n")
        print(f"wrote {out}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
