#!/usr/bin/env python3
"""Stop ledger: every stop gets a reason with a receipt, or it is refused.

A turn that ends without a recorded reason is indistinguishable from a turn that
gave up. This ledger makes the difference countable instead of felt.

    python scripts/stop_ledger.py add --reason blocked --wait-on fixture:fork-rpc --note "..."
    python scripts/stop_ledger.py report --days 7

Reasons and what each one must carry:
    done      the gate says so, or a named artifact is complete       (optional note)
    blocked   --wait-on names the missing thing (fixture, rpc, key)   (required)
    question  --ask names who must answer                             (required)
    budget    a measured cap was hit (rounds, tokens, time)           (required note)
    error     --receipt names the failing command or file:line         (required)
    stalled   three identical rounds; written by the driver, not by hand
    promised  the turn ended on "next I will ..." without doing it        (required)

`promised` is the one reason that is never a justification: it records a turn
that announced work and stopped instead of starting it, so `report` counts it
against the receipt share rather than with it.

`add` exits 2 and writes nothing when a required field is empty: a vague stop is
not a record. `report` counts reasons and flags rows that could not justify
themselves.
"""

import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.environ.get("STOP_LEDGER") or os.path.join(ROOT, ".state", "stop-ledger.jsonl")
REASONS = ("done", "blocked", "question", "budget", "error", "stalled", "promised")
REQUIRED = {"blocked": "wait_on", "question": "ask", "budget": "note", "error": "receipt", "promised": "note"}


def head():
    try:
        out = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or None
    except Exception:
        return None


def load():
    rows = []
    if not os.path.exists(LEDGER):
        return rows
    with open(LEDGER) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                rows.append({"ts": None, "reason": "corrupt", "note": line[:80]})
    return rows


def add(a):
    if a.reason not in REASONS:
        return 2, f"refused: unknown reason {a.reason!r}; use one of {', '.join(REASONS)}"
    field = REQUIRED.get(a.reason)
    value = getattr(a, field, None) if field else None
    if field and not (value or "").strip():
        return 2, (f"refused: reason {a.reason!r} needs --{field.replace('_', '-')} "
                   f"(a stop without a receipt is not a record)")
    if a.reason != "done" and not (a.note or "").strip():
        return 2, f"refused: reason {a.reason!r} needs --note saying what happened"
    row = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "reason": a.reason,
        "note": (a.note or "").strip(),
        "wait_on": (a.wait_on or "").strip(),
        "ask": (a.ask or "").strip(),
        "receipt": (a.receipt or "").strip(),
        "run": (a.run or "").strip(),
        "session": os.environ.get("DSH_ROOT_SESSION_ID", ""),
        "head": head(),
    }
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "a") as fh:
        fh.write(json.dumps(row) + "\n")
    return 0, f"recorded {row['reason']}: {row['note'][:70] or row.get('receipt') or row.get('wait_on') or row.get('ask')}"


def report(a):
    rows = load()
    if a.days:
        cut = time.time() - a.days * 86400
        rows = [r for r in rows if r.get("ts") and
                time.mktime(time.strptime(r["ts"], "%Y-%m-%dT%H:%M:%SZ")) >= cut]
    if not rows:
        print(json.dumps({"rows": 0, "ledger": os.path.relpath(LEDGER, ROOT)}, indent=2))
        return 0, "no rows"
    counts = {r: 0 for r in REASONS}
    thin = []
    for r in rows:
        counts[r["reason"]] = counts.get(r["reason"], 0) + 1
        field = REQUIRED.get(r["reason"])
        if field and not (r.get(field) or "").strip():
            thin.append({"ts": r.get("ts"), "reason": r["reason"]})
    promised = [r for r in rows if r.get("reason") == "promised"]
    total = len(rows)
    honest = total - len(thin) - len(promised)
    summary = {
        "rows": total,
        "reasons": {k: v for k, v in counts.items() if v},
        "justified": honest,
        "unjustified": thin,
        "promised_not_done": [{"ts": r.get("ts"), "note": r.get("note", "")[:90]} for r in promised],
        "share_with_receipt": round(honest / total, 3),
        "ledger": os.path.relpath(LEDGER, ROOT),
    }
    print(json.dumps(summary, indent=2))
    return (0 if not thin and not promised else 1), f"{honest}/{total} justified"


def main():
    ap = argparse.ArgumentParser(description="Record why work stopped, or refuse a vague stop.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("--reason", required=True, choices=REASONS)
    p.add_argument("--note", default="")
    p.add_argument("--wait-on", dest="wait_on", default="")
    p.add_argument("--ask", default="")
    p.add_argument("--receipt", default="")
    p.add_argument("--run", default="")
    p.set_defaults(fn=add)
    q = sub.add_parser("report")
    q.add_argument("--days", type=int, default=0)
    q.set_defaults(fn=report)
    a = ap.parse_args()
    code, msg = a.fn(a)
    print(msg)
    return code


if __name__ == "__main__":
    sys.exit(main())
