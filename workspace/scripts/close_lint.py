#!/usr/bin/env python3
"""close_lint — a round close is coverage numbers, a gate exit and a gap list.

Refuses the sentences a round uses to look finished without being finished:
a "complete" claim, a skip with no ticket, a menu at the end, and a close that
never prints rows_total / gate exit / gaps / stop.

Usage: close_lint.py <report.md> [--json]
Exit 0 clean, 1 problems, 2 unreadable input.
"""
from __future__ import annotations

import json
import re
import sys
import csv

sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from hedge_lint import scan as hedge_scan  # noqa: E402
from pathlib import Path

COMPLETE = re.compile(r"\b(complete audit|audit complete|round complete|"
                      r"audit finished|fully audited|no remaining issues)\b", re.I)
SKIP = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*)?skipped?\b", re.I | re.M)
TICKET = re.compile(r"ticket\s*=", re.I)
MENU = re.compile(r"would you like|say the word|let me know|shall i\b|"
                  r"if you want|anything else|you can choose|stop here|"
                  r"say go|go ahead|tell me if|ping me|bilang saja|"
                  r"kalau mau lanjut|mau lanjut|kabari|boleh lanjut|izinkan", re.I)
SKIPPED_HEAD = re.compile(r"^(?:yang\s+(?:ku)?lewati|what\s+i\s+skipped|skipped)\s*:",
                          re.I | re.M)
RECOMMEND = re.compile(r"^(?:recommendation|rekomendasi)\s*:\s*(.+)$", re.I | re.M)
LIMIT_HEAD = re.compile(r"^(?:batas yang harus (?:kamu )?tahu|limits?|batasan)\s*:?\s*$",
                        re.I | re.M)
AMBIGUOUS_STOP = re.compile(
    r"(sengaja berhenti|aku berhenti|i deliberately stopped|i stopped (?:here|because)|"
    r"berhenti di sini|stopped because .{0,60}ambiguous)", re.I)
STOP_JUSTIFIED = re.compile(r"(invariant\s*=|resolved_by\s*=|next\s*=|row\s*=|ticket\s*=|reach\s*=)", re.I)
DIRECTION = re.compile(r"^(?:direction|arah)\s*:\s*(.+)$", re.I | re.M)
PRIVATE_PARK = re.compile(
    r"(fungsi\s+privat|private\s+function|tidak\s+bisa\s+difuzz|"
    r"sudah\s+dilakukan\s+\d+\s+test\s+bawaan|upstream\s+tests?\s+already|"
    r"fake\s+work|pekerjaan\s+palsu)", re.I)
LIMITS_HEAD = re.compile(r"^(?:#+\s*)?(?:batas(?:an)?\s+yang\s+harus\s+kamu\s+tahu|batas(?:an)?|"
                         r"limits?(?:\s+you\s+should\s+know)?)\s*:?\s*$", re.I | re.M)
ROWREF = re.compile(r"(?:row|ticket|id|boundary)\s*[=:]\s*\S+", re.I)
SELF_STOP = re.compile(r"(?:aku\s+sengaja\s+berhenti|sengaja\s+berhenti|"
                       r"deliberately\s+stopped|i\s+stopped\s+here|"
                       r"aku\s+berhenti\s+di\s+sini)", re.I)
ROWS = re.compile(r"rows_total\s*=\s*\d+", re.I)
GATE = re.compile(r"(exit\s*=?\s*0|->\s*exit 0)", re.I)
GAPS = re.compile(r"^\s*gaps?\s*:", re.I | re.M)
STOP = re.compile(r"^\s*stop\s*:", re.I | re.M)
FREEZE = re.compile(r"\b(unreachable|freezing|frozen|permanent(?:ly)? lock(?:ed)?|no exit path|no path exists|cannot be withdrawn|forever locked)\b", re.I)
ENUM = re.compile(r"(removers?|writers?|enumeration|all callers)\s*=", re.I)
EXCLUSIVE = re.compile(
    r"\b(the only|only remaining|the sole|satu-satunya|satu satunya|no other)\b"
    r"[^.\n]{0,90}\b(path|route|surface|lane|divergence|candidate|way|place|opening)s?\b", re.I)
ABANDONED = re.compile(r"abandoned\s*[=:]\s*(\d+)", re.I)
CLOSE_GUARD_FAIL = re.compile(r"close_guard[^\n]{0,120}(?:->\s*exit\s*1|exit\s*=?\s*1)", re.I)
WORK = re.compile(r"^\s*work\s*:\s*(.+)$", re.I | re.M)
IMPACT_LINE = re.compile(r"^\s*(?:impact|dampak)\s*:\s*(.+)$", re.I | re.M)
REVERT_ONLY = re.compile(r"\b(revert|reverts|abort|aborts|panics?|fails?)\b", re.I)


def strip(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"\"[^\"]*\"", " ", text)
    return text


def check(text: str) -> list[str]:
    policy = text.lstrip().startswith("# Closing a round")
    body = strip(text)
    out: list[str] = []
    for m in COMPLETE.finditer(body):
        line = body[: m.start()].count("\n") + 1
        out.append(f"line {line}: {m.group(0)!r} is not a claim an audit can make")
    for m in SKIP.finditer(body):
        line_text = body[m.start(): body.find("\n", m.start())]
        if not TICKET.search(line_text):
            out.append(f"line {body[:m.start()].count(chr(10)) + 1}: "
                       "skip without ticket= (use blocked + ticket, or untouched)")
    for m in MENU.finditer(body):
        out.append(f"line {body[:m.start()].count(chr(10)) + 1}: "
                   f"menu/deferral phrase {m.group(0)!r}")
    for m in IMPACT_LINE.finditer(body):
        value = m.group(1)
        if REVERT_ONLY.search(value) and not re.search(r"\d", value):
            out.append(f"line {body[:m.start()].count(chr(10)) + 1}: "
                       "impact is a revert/abort with no value delta (a precondition is not a finding)")
    for m in FREEZE.finditer(body):
        if not ENUM.search(text):
            out.append(f"line {body[:m.start()].count(chr(10)) + 1}: "
                       f"freeze/lock claim {m.group(0)!r} without removers= enumeration "
                       "(every writer that can empty the bag/state must be listed)")
    # An exclusivity claim is a statement about a SEARCH, and close_guard already says how much
    # of the search never happened. "The only remaining path" beside abandoned=323 is a
    # contradiction: either the enumeration is unconditional (and the abandoned rows do not exist)
    # or the claim is withdrawn. This is the mechanical form of the operator's 2026-11-21 note
    # ("malah bilang satu satunya ... terus berhenti").
    m_ab = ABANDONED.search(body)
    abandoned = int(m_ab.group(1)) if m_ab else 0
    if abandoned == 0 and CLOSE_GUARD_FAIL.search(body):
        abandoned = -1  # unknown but non-zero: the gate said there are blockers
    if abandoned:
        for m in EXCLUSIVE.finditer(body):
            line = body[: m.start()].count("\n") + 1
            out.append(
                f"line {line}: exclusivity claim {m.group(0)!r} beside "
                f"abandoned={'unknown (>0)' if abandoned == -1 else abandoned}: "
                "an un-rowed production function is a candidate surface; name the search bound "
                "(surfaces enumerated / opened / excluded) or withdraw the claim")
    # close_guard exit=1 needs an owner for the abandoned surface, not only a gap ticket.
    if CLOSE_GUARD_FAIL.search(body) and not WORK.search(body):
        out.append("close_guard exit=1 without a work= line: the abandoned production "
                   "functions need an owner and a row plan, not only a ticket")

    if policy:
        return out
    if not ROWS.search(text):
        out.append("missing rows_total=<n>")
    if not GATE.search(text):
        out.append("missing gate exit")
    if not GAPS.search(text):
        out.append("missing gaps: line")
    if not STOP.search(text):
        out.append("missing stop: line")

    # A skipped item is a row, not a paragraph: every listed item carries a ticket.
    for m in SKIPPED_HEAD.finditer(body):
        rest_of_line = body[m.end():].split("\n", 1)[0]
        items: list[str] = []
        if rest_of_line.strip():
            items = [x for x in re.split(r"\s*;\s*", rest_of_line) if len(x.strip()) > 8]
        for ln in body[m.end():].split("\n")[1:]:
            s = ln.strip()
            if not s:
                break
            s = re.sub(r"^(?:[-*]|\d+[.)])\s+", "", s)
            if re.match(r"^(?:recommendation|rekomendasi|stop|gaps?|gate|rows_total)\b",
                        s, re.I):
                break
            items.extend(x for x in re.split(r"\s*;\s*", s) if len(x.strip()) > 8)
        for item in items:
            if not TICKET.search(item):
                out.append(f"skip {item.strip()[:48]!r} has no ticket= "
                           "(blocked + ticket, or an untouched row)")
            if re.search(r"(not installed|no harness|tool missing|"
                         r"belum ada (?:test|tool|harness))", item, re.I) \
                    and not re.search(r"(provision=|attempt=)", item, re.I):
                out.append(f"skip {item.strip()[:48]!r} parks on a missing tool "
                           "without provision=<tool> or attempt=")

    # A limit is a row, not a section: every bound names the row it bounds.
    for m in LIMITS_HEAD.finditer(body):
        for ln in body[m.end():].split("\n")[1:]:
            s = ln.strip()
            if not s:
                break
            if re.match(r"^(?:recommendation|rekomendasi|stop|gaps?|gate|rows_total)\b", s, re.I):
                break
            s = re.sub(r"^(?:[-*]|\d+[.)])\s+", "", s)
            if s.startswith("#"):
                break
            if len(s) < 12:
                continue
            if not ROWREF.search(s):
                out.append(f"limit {s[:48]!r} names no row/ticket/boundary "
                           "(a bound is a column, not a paragraph)")

    for m in SELF_STOP.finditer(body):
        line_text = body[m.start(): body.find("\n", m.start())]
        if not ROWREF.search(line_text):
            out.append(f"line {body[:m.start()].count(chr(10)) + 1}: "
                       f"deliberate stop {m.group(0)!r} without a row/ticket")

    # A limit is a row with an owner; stopping because the invariant is ambiguous
    # is a formulation defect, not a result.
    for m in AMBIGUOUS_STOP.finditer(body):
        after = body[m.end(): m.end() + 260]
        if not STOP_JUSTIFIED.search(after):
            out.append(f"line {body[:m.start()].count(chr(10)) + 1}: stopped on an "
                       "ambiguous invariant without invariant=/resolved_by= "
                       "(reformulate the invariant and continue)")

    # Direction: which boundary is next, why that one, and what would close it.
    d = DIRECTION.search(body)
    if not d:
        out.append("missing direction: line (boundary=<x> why=<asset at risk> "
                   "evidence=<what closes it> row=<id>)")
    else:
        line = d.group(1)
        for field in ("boundary=", "why=", "evidence=", "row="):
            if field not in line:
                out.append(f"direction has no {field}")

    # A private function is a reachability question, not a dead end.
    for m in PRIVATE_PARK.finditer(body):
        line_start = body.rfind("\n", 0, m.start()) + 1
        line_end = body.find("\n", m.start())
        line = body[line_start: line_end if line_end != -1 else len(body)]
        if not re.search(r"(reach\s*=|row\s*=|public path)", line, re.I):
            out.append(f"line {body[:m.start()].count(chr(10)) + 1}: parks on a private "
                       "function without reach=/row= (run scripts/reach.py)")

    # No hedge: an unsettled fact is a named unknown, not a soft word.
    for line_no, col, word in hedge_scan(body):
        out.append(f"line {line_no}: hedge {word!r} (write unknown: <what settles it>)")

    # A close names the next action; it never asks permission for it.
    rec = RECOMMEND.search(body)
    if not rec:
        out.append("missing recommendation: line (one action, not a question)")
    else:
        line = rec.group(1)
        if "?" in line:
            out.append("recommendation ends in a question: state the action")
        if not re.search(r"\b(?:next|action|owner)\s*[=:]", line, re.I):
            out.append("recommendation has no next= / action= (who does what)")
    return out


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    if not args:
        print("usage: close_lint.py <report.md> [--json]", file=sys.stderr)
        return 2
    p = Path(args[0])
    if not p.is_file():
        print(f"REFUSED: {p} not readable", file=sys.stderr)
        return 2
    problems = check(p.read_text())
    # a close also has to have walked the door cycle of its run (rule 17 / doors.py)
    run_dir = p.parent
    if (run_dir / "DOORS.tsv").exists():
        import subprocess
        cycles = []
        try:
            with open(run_dir / "DOORS.tsv", newline="", encoding="utf-8", errors="ignore") as fh:
                for row in csv.DictReader(fh, delimiter="\t"):
                    try: cycles.append(int(row.get("cycle") or 0))
                    except ValueError: pass
        except OSError: pass
        if cycles:
            cycle = max(cycles)
            r = subprocess.run([sys.executable, str(Path(__file__).parent / "doors.py"),
                                "--run", str(run_dir), "--start-cycle", str(cycle)],
                               capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                missing = [l for l in (r.stdout or "").splitlines() if "MISSING" in l][:5]
                problems.append(f"door cycle {cycle} incomplete: {', '.join(missing) or r.stdout[:120]}")
    if as_json:
        print(json.dumps({"file": str(p), "problems": problems}, indent=2))
    else:
        for x in problems:
            print(f"FAIL {x}")
        print(f"file={p} problems={len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
