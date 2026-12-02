#!/usr/bin/env python3
"""new_run — scaffold a run for a new target, so the direction exists before the first file is read.

A new target used to start with an empty directory and a conversation. This writes the six
artifacts the loop reads, fills the scope list by walking the target roots, picks the program's
terms file, and prints the first three doors to walk. It never invents a finding and never starts
an audit by itself.

usage:
  new_run.py --slug <name> --roots targets/a[,targets/b] [--program relay] [--out audits]
             [--langs solidity,rust,move] [--json]

Exit 1 when a root is missing, when the slug exists, or when the program's terms file is absent or
invalid (`program_terms.py check`).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import program_terms  # noqa: E402

ROOT = os.environ.get("DSH_AUDIT_ROOT", "/root/SMART_CONTRACT_AUDIT")
SKIP_DIRS = {"node_modules", ".git", "out", "cache", "artifacts", "broadcast", "target", "vendor", "build", "lib"}
EXT_LANG = {".sol": "solidity", ".rs": "rust", ".move": "move", ".fc": "func", ".go": "go",
            ".ts": "typescript", ".tsx": "tsx", ".js": "javascript", ".py": "python"}

TARGET_TYPE_STUB = """type: <dex|vault|lending|bridge|oracle|perps|staking|governance|payments|cex>
pays: <what holds value and who can move it, one sentence per asset>
mechanism: <the one statement the system must keep true>
default_blind: <what a default audit misses here>
mismatch_rows: M1 <two parts of the system that must agree>; M2 <...>
views: none
"""

NEXT_STUB = """# NEXT — {slug}

Direction is a file, not a memory. Work the steps in `docs/new-target-runbook.md` in order; each
step names the command and the exit code that closes it. The loop driver is `loop_step`.

1. fill `TARGET-TYPE.md` (every key), then `map_gate` must exit 0 on a map you generated.
2. `target_map --write --check` on every root; `role_map` per root; `lane_plan` per root.
3. `skill_research` then `skill_factory --check`; a lane with no skill is a skill-creator task.
4. hunt in this language order: {order}.
5. every candidate row goes to `COVERAGE.tsv` with a verdict; every claim goes to `TRIAGE.tsv` and
   is banded by `program_terms.py band --program {program}`.
6. walk the doors: `doors.py --run audits/{slug} --start-cycle N`, then loop again.

program: {program}
"""


def collect(roots, langs):
    files = []
    for r in roots:
        base = os.path.join(ROOT, r)
        if not os.path.isdir(base):
            raise SystemExit(f"new_run: no root {base}")
        for dp, dns, fns in os.walk(base):
            dns[:] = [d for d in dns if d not in SKIP_DIRS]
            for fn in fns:
                ext = os.path.splitext(fn)[1].lower()
                lang = EXT_LANG.get(ext)
                if not lang or (langs and lang not in langs):
                    continue
                files.append(os.path.join(dp, fn).replace(ROOT + "/", ""))
    return sorted(files)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--roots", required=True, help="comma list, e.g. targets/a,targets/b")
    ap.add_argument("--program", required=True, help="the venue whose terms apply; no default, because a run scored under another venue's matrix is wrong by construction")
    ap.add_argument("--out", default=os.path.join(ROOT, "audits"))
    ap.add_argument("--langs", default="", help="comma list; default every source language")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    run = os.path.join(a.out, a.slug)
    if os.path.exists(os.path.join(run, "IN-SCOPE.txt")):
        raise SystemExit(f"new_run: {run} already has an IN-SCOPE.txt; edit that run instead")
    terms = program_terms.load(a.program)
    problems = program_terms.validate(terms)
    if problems:
        for p in problems:
            print(f"  FAIL {p}")
        raise SystemExit(f"new_run: program terms for {a.program} are not valid")
    langs = {x.strip() for x in a.langs.split(",") if x.strip()} or None
    files = collect([r.strip() for r in a.roots.split(",") if r.strip()], langs)
    if not files:
        raise SystemExit("new_run: no source file matched the roots and languages")
    os.makedirs(run, exist_ok=True)
    with open(os.path.join(run, "IN-SCOPE.txt"), "w") as fh:
        fh.write("\n".join(files) + "\n")
    with open(os.path.join(run, "TARGET-TYPE.md"), "w") as fh:
        fh.write(TARGET_TYPE_STUB)
    with open(os.path.join(run, "PROGRAM.txt"), "w") as fh:
        fh.write(f"{a.program}\n{terms.get('source', '')}\n")
    with open(os.path.join(run, "TRIAGE.tsv"), "w") as fh:
        fh.write("\t".join(program_terms.HEADER) + "\n")
    with open(os.path.join(run, "DOORS.tsv"), "w") as fh:
        fh.write("cycle\tseq\tdoor\tkind\tcommand_or_call\texit\tts\tnote\n")
    counts = {}
    for f in files:
        counts[EXT_LANG[os.path.splitext(f)[1].lower()]] = counts.get(EXT_LANG[os.path.splitext(f)[1].lower()], 0) + 1
    order = [l for l in ("solidity", "rust", "move", "func", "go", "typescript", "tsx", "javascript", "python") if l in counts]
    with open(os.path.join(run, "NEXT.md"), "w") as fh:
        fh.write(NEXT_STUB.format(slug=a.slug, order=" -> ".join(order), program=a.program))
    out = {"run": run, "program": a.program, "files": len(files),
           "languages": counts, "language_order": order,
           "first_doors": ["audit_state", "loop_step", "target_map"]}
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"new_run: {run} files={len(files)} languages={counts}")
        print(f"  order: {' -> '.join(order)}")
        print(f"  wrote IN-SCOPE.txt TARGET-TYPE.md PROGRAM.txt TRIAGE.tsv DOORS.tsv NEXT.md")
        print(f"  first doors: audit_state, loop_step, target_map, then role_map and lane_plan")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
