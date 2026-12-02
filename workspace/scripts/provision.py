#!/usr/bin/env python3
"""provision — a missing capability is work, not a ticket.

Reads `config/tool-sources.tsv`, checks each tool, installs the missing ones from the
recorded source, verifies the binary answers, and writes `tools/PROVISION.tsv` so the
install is an artifact instead of a claim.

Usage:
  provision.py status [--language solidity]
  provision.py install <tool> [--force]
  provision.py verify <tool>
  provision.py require --language solidity      # exit 1 when a tool is missing
Exit 0 all present / install verified, 1 still missing, 2 bad input.
"""
from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "config" / "tool-sources.tsv"
RECEIPT = ROOT / "tools" / "PROVISION.tsv"
COLS = "ts\ttool\tlanguage\tstate\tversion\tsource\texit\tseconds\n"


def rows() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for i, line in enumerate(MANIFEST.read_text().splitlines()):
        if i == 0:
            continue
        f = line.split("\t")
        if len(f) < 6:
            continue
        out.append(dict(tool=f[0], language=f[1], check=f[2], install=f[3],
                        source=f[4], note=f[5]))
    return out


def shell(cmd: str, timeout: int = 1800) -> tuple[int, str, float]:
    t0 = time.time()
    proc = subprocess.run(cmd, shell=True, cwd=str(ROOT), capture_output=True,
                          text=True, timeout=timeout)
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out.strip()[:400], round(time.time() - t0, 1)


def state(row: dict[str, str]) -> tuple[bool, str]:
    code, out, _ = shell(row["check"], timeout=60)
    first = out.splitlines()[0].strip() if out else ""
    return code == 0, first


def receipt(row: dict[str, str], state_word: str, version: str, code: int, secs: float) -> None:
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    if not RECEIPT.exists():
        RECEIPT.write_text(COLS)
    ts = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    with RECEIPT.open("a") as fh:
        fh.write(f"{ts}\t{row['tool']}\t{row['language']}\t{state_word}\t"
                 f"{version.replace(chr(9), ' ')}\t{row['source']}\t{code}\t{secs}\n")


def cmd_status(language: str | None) -> int:
    missing = 0
    print(f"{'tool':16} {'lang':10} {'state':5} version")
    for r in rows():
        if language and r["language"] != language:
            continue
        ok, version = state(r)
        missing += 0 if ok else 1
        print(f"{r['tool']:16} {r['language']:10} {'HAVE' if ok else 'MISS':5} {version[:60]}")
    print(f"\nmissing={missing}")
    return 0 if missing == 0 else 1


def cmd_install(tool: str, force: bool) -> int:
    row = next((r for r in rows() if r["tool"] == tool), None)
    if not row:
        print(f"REFUSED: unknown tool {tool}", file=sys.stderr)
        return 2
    ok, version = state(row)
    if ok and not force:
        print(f"{tool}: already present ({version[:60]}); nothing to do")
        receipt(row, "present", version, 0, 0.0)
        return 0
    if row["install"].startswith("echo "):
        print(f"{tool}: {row['install'][5:]}")
        receipt(row, "declared-blocked", row["install"][5:], 0, 0.0)
        return 1
    print(f"{tool}: installing from {row['source']}")
    code, out, secs = shell(row["install"])
    ok, version = state(row)
    receipt(row, "installed" if ok else "failed", version or out[:120], code, secs)
    print(f"{tool}: exit={code} state={'HAVE' if ok else 'MISS'} {version[:80]}")
    if out and not ok:
        print(out)
    return 0 if ok else 1


def cmd_require(language: str) -> int:
    missing = []
    for r in rows():
        if r["language"] != language:
            continue
        ok, _ = state(r)
        if not ok:
            missing.append(r["tool"])
    if missing:
        print(f"REFUSED: {language} needs {', '.join(missing)}; "
              f"run provision.py install <tool> and record the receipt")
        return 1
    print(f"{language}: all required tools present")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="action", required=True)
    s = sub.add_parser("status")
    s.add_argument("--language")
    i = sub.add_parser("install")
    i.add_argument("tool")
    i.add_argument("--force", action="store_true")
    v = sub.add_parser("verify")
    v.add_argument("tool")
    r = sub.add_parser("require")
    r.add_argument("--language", required=True)
    args = ap.parse_args()

    if args.action == "status":
        return cmd_status(args.language)
    if args.action == "install":
        return cmd_install(args.tool, args.force)
    if args.action == "verify":
        row = next((x for x in rows() if x["tool"] == args.tool), None)
        if not row:
            print(f"REFUSED: unknown tool {args.tool}", file=sys.stderr)
            return 2
        ok, version = state(row)
        print(f"{args.tool}: {'HAVE' if ok else 'MISS'} {version[:80]}")
        return 0 if ok else 1
    return cmd_require(args.language)


if __name__ == "__main__":
    sys.exit(main())
