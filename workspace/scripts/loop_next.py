#!/usr/bin/env python3
"""Decide the next round from artifacts, never from the agent's own opinion.

Reads one audit round directory, runs its row gate, and prints:
  - the gate verdict (exit code + parsed stats)
  - how much of the surface has a disposition
  - the single next objective, chosen by the cheapest closable gap
  - continue/stop with the measured reason

The decision is a function of files: COVERAGE.tsv, EDGES.tsv, LOOP.jsonl.
A round that changes nothing is stopped, so a loop cannot spin on itself.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter

VALID = ("converted", "refuted", "blocked", "analysed")
UNIT_KEY = re.compile(r"([^\s:]+\.sol)[:\s]+(\d+)")


def read_tsv(path):
    if not os.path.exists(path):
        return [], []
    rows = [l for l in open(path, errors="ignore").read().split("\n") if l.strip()]
    if not rows:
        return [], []
    head = rows[0].split("\t")
    return head, [r.split("\t") for r in rows[1:]]


def read_jsonl(path):
    out = []
    if not os.path.exists(path):
        return out
    for line in open(path, errors="ignore"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def run_gate(round_dir):
    gate = os.path.join(round_dir, "eval.py")
    rows = os.path.join(round_dir, "COVERAGE.tsv")
    if not os.path.exists(gate) or not os.path.exists(rows):
        return None
    try:
        # --close: a round with zero converted claims may not pass its own gate.
        p = subprocess.run([sys.executable, os.path.abspath(gate), "--rows", os.path.abspath(rows), "--close"],
                           cwd=round_dir, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return {"exit": "timeout", "stats": {}, "message": "gate did not finish in 300s"}
    out = p.stdout.strip().split("\n")
    stats, fail = {}, ""
    i = p.stdout.find("{")
    if i >= 0:
        try:
            stats, _ = json.JSONDecoder().raw_decode(p.stdout[i:])
        except json.JSONDecodeError:
            pass
    for line in out:
        if line.strip().startswith(("FAIL", "ERROR")):
            fail = line.strip()
    msg = fail or (out[-1].strip() if out else "")
    if not stats and not msg and p.stderr.strip():
        msg = "gate crashed: " + p.stderr.strip().splitlines()[-1][:160]
    return {"exit": p.returncode, "stats": stats, "message": msg}


def scope_gaps(round_dir, body):
    """In-scope files that no row of this round mentions. Never opened, not refuted."""
    path = os.path.join(round_dir, "IN-SCOPE.txt")
    if not os.path.isfile(path):
        return []
    files = []
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            files.append(line.split()[-1])
    # A ledger may cite a file workspace-relative ("targets/x/y.sol:12") or
    # repository-relative ("y.sol:12"); both name the same in-scope file. Match
    # any component-boundary suffix of the in-scope path (at least two
    # components, so "lib.rs" alone does not claim every lib.rs).
    parts = {tuple(n.split("/")) for n in files}
    tail = set()
    for p in parts:
        for i in range(1, max(1, len(p) - 1)):
            tail.add("/".join(p[i:]))
    missing = []
    for name in files:
        if name in body:
            continue
        p = name.split("/")
        cand = ["/".join(p[i:]) for i in range(1, max(1, len(p) - 1))]
        if not any(c in body for c in cand):
            missing.append(name)
    return missing


def coverage(round_dir):
    """Units, dispositions and prose, for either coverage layout."""
    head, rows = read_tsv(os.path.join(round_dir, "COVERAGE.tsv"))
    head_l = [h.lower() for h in head]
    _, edges = read_tsv(os.path.join(round_dir, "EDGES.tsv"))
    per_file = "closed_cells" in head_l
    res = {"layout": "per-file" if per_file else "per-site", "units": 0, "dispositioned": 0,
           "untouched": [], "edge_sites": len(edges), "prose": 0, "bare_refuted": 0,
           "blocked_unticketed": 0, "thin": [], "converted": 0, "coverage_gaps": []}

    if per_file:
        ic, ist = head_l.index("closed_cells"), head_l.index("status")
        res["units"] = len(rows)
        for r in rows:
            if len(r) <= max(ic, ist):
                continue
            closed = int(r[ic] or 0) if r[ic].strip().isdigit() else 0
            if closed > 0:
                res["dispositioned"] += 1
                if "converted" in "\t".join(r).lower():
                    res["converted"] += 1
            elif r[ist].strip() == "has-finding":
                res["prose"] += 1
        res["coverage_gaps"] = scope_gaps(round_dir, "\n".join("\t".join(r) for r in rows))
        return res

    res["units"] = len(edges) or len(rows)
    tick = None
    for name in ("fixture_ticket", "ticket"):
        if name in head_l:
            tick = head_l.index(name)
            break
    verdict_i = head_l.index("verdict") if "verdict" in head_l else None
    attempt_i = head_l.index("attempt") if "attempt" in head_l else None
    for r in rows:
        line = "\t".join(r)
        low = line.lower()
        cell_ticket = bool(tick is not None and len(r) > tick and r[tick].strip())
        # The verdict is a CELL, not a word anywhere in the row: a refuted row whose
        # claim prose says "the skipped bytes" or "analysed in test X" is not a skipped
        # or analysed row, and reading it as one made the driver chase a phantom.
        cell_verdict = (r[verdict_i].strip().lower()
                        if verdict_i is not None and len(r) > verdict_i else "")
        if cell_verdict == "skipped":
            res["thin"].append(line[:120])
        elif cell_verdict == "analysed":
            want = ("actor", "path", "guard", "why")
            idx = {f: head_l.index(f) for f in want if f in head_l}
            if len(idx) == len(want):
                filled = all(len(r) > i and r[i].strip() for i in idx.values())
            else:
                filled = all(re.search(rf"\b{f}\s*[:=]", line, re.I) for f in want)
            if not filled:
                res["thin"].append(line[:120])
        elif cell_verdict == "refuted":
            # attempt is a CELL: a filled attempt cell is the evidence, and the joined row text
            # never contains the word "attempt=". Measured on audits/1inch-20261121: 58 refuted
            # rows all carried attempt=, and the regex counted 53 of them as bare (the driver then
            # sent "close bare refutations" for rows eval.py had already accepted).
            cell_attempt = bool(attempt_i is not None and len(r) > attempt_i and r[attempt_i].strip())
            if not cell_attempt and not re.search(r"attempt\s*[:=]", line, re.I):
                res["bare_refuted"] += 1
        elif cell_verdict == "blocked" and not cell_ticket and not re.search(r"ticket\s*=", line, re.I):
            res["blocked_unticketed"] += 1
    body = "\n".join("\t".join(r) for r in rows)
    verdicts = ("converted", "refuted", "blocked", "analysed", "untouched", "skipped")

    def verdict_of(row):
        for cell in row:
            if cell.strip().lower() in verdicts:
                return cell.strip().lower()
        return ""

    # A row whose verdict is `untouched` is a gap even though it exists: the
    # disposition is the verdict, not the presence of the line.
    open_rows = [r[0] for r in rows if verdict_of(r) == "untouched"]
    missing = [f"{e[0]}:{e[1]}" for e in edges
               if len(e) > 1 and f"{e[0]}:{e[1]}" not in body]
    res["untouched"] = missing + open_rows
    if rows:
        res["units"] = len(missing) + len(rows)
    res["dispositioned"] = res["units"] - len(res["untouched"])
    res["converted"] = sum(1 for r in rows if verdict_of(r) == "converted")
    res["coverage_gaps"] = scope_gaps(round_dir, body)
    return res


def close_gaps(round_dir):
    """Production functions with no row, from close_guard.py (the gate that owns that question)."""
    root = ROOT if "ROOT" in globals() else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    script = os.path.join(root, "scripts", "close_guard.py")
    if not os.path.isfile(script):
        return {"abandoned": 0, "samples": []}
    try:
        p = subprocess.run([sys.executable, script, os.path.abspath(round_dir)],
                           capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return {"abandoned": 0, "samples": []}
    text = p.stdout + p.stderr
    m = re.search(r"abandoned\s*=\s*(\d+)", text)
    samples = re.findall(r"^\s*(?:[-*]\s*)?abandoned\s+((?:\S+/)*\S+\.(?:sol|rs|move|vy|ts|js|cairo|sway|go|py):\d+)\s+(\w+)",
                         text, re.M)
    return {"abandoned": int(m.group(1)) if m else 0,
            "samples": [f"{path} {fn}" for path, fn in samples[:5]]}


def decide(gate, cov, history, max_rounds, stagnation_n):
    rounds = len(history)
    gate_ok = bool(gate and gate["exit"] == 0)
    if gate is None:
        gate_ok = None
    open_gaps = (len(cov["untouched"]) + cov["prose"] + cov["bare_refuted"]
                 + cov["blocked_unticketed"] + len(cov["thin"])
                 + (1 if cov.get("abandoned") else 0))
    # A round with zero converted rows has not audited anything: `analysed` is a
    # disposition, not a result, and an unmentioned in-scope file was never opened.
    if gate_ok and open_gaps == 0 and cov["converted"] > 0 and not cov["coverage_gaps"]:
        return "stop", "done: every unit carries a disposition, a claim converted and the gate passes"
    if rounds >= max_rounds:
        return "stop", f"budget: {rounds} rounds recorded, cap is {max_rounds}"
    signature = [(h.get("valid_rows"), h.get("refuted_bare"), h.get("blocked")) for h in history[-stagnation_n:]]
    if len(signature) == stagnation_n and len(set(signature)) == 1 and all(s is not None for s in signature[0]):
        return "stop", (f"stagnation: the last {stagnation_n} rounds closed the same rows; "
                        "change the objective, do not retry the same unit")
    return "continue", "next unit below"


def choose(cov):
    """Cheapest closable gap first: a bare refutation is one field away from valid."""
    if cov["bare_refuted"]:
        return ("close bare refutations", "each needs attempt=<state built> and defeat=<file:line>; "
                "the guard on the next line is not an attempt")
    if cov["thin"]:
        return ("replace thin rows", "row must be converted / refuted: attempt=+defeat= / "
                "blocked: ticket=<fixture> / analysed: actor=, path=, guard=, why=")
    if cov["blocked_unticketed"]:
        return ("ticket the blocks", "blocked needs ticket=<the missing double>, not a reason")
    if cov["prose"]:
        return ("prove or drop prose claims", "a has-finding row with closed_cells=0 is a gap")
    if cov["coverage_gaps"]:
        return (f"open {cov['coverage_gaps'][0]}",
                "in-scope file with zero rows: map it, name the writers and their edges, "
                "then convert or refute with attempt= and defeat=")
    if cov.get("abandoned"):
        sample = (cov.get("abandoned_sample") or ["(first by file order)"])[0]
        return (f"open one abandoned production function (close_guard abandoned={cov['abandoned']}, first={sample})",
                "the gate lists production functions with no row: map the writer and its edge, "
                "then convert with a PoC or refute with attempt= and defeat=")
    if cov["converted"] == 0:
        return ("convert one row",
                "no claim has survived yet: take the highest-asset analysed row, build the "
                "state it needs, and either convert it with a PoC or refute it with defeat=")
    if cov["untouched"]:
        return (f"open one untouched unit ({cov['untouched'][0]})",
                "read the writer and its edge, build the state that breaks it, or refute with defeat=")
    return ("none", "surface closed")



def _run_language(run):
    """Language of the audited target. IN-SCOPE.txt comes first: it is the list of files
    the program permits, and its suffixes are the only evidence of what the target is
    written in. TARGET-TYPE.md is a fallback because it often omits `language:`.
    Reading the declaration first made a Move target resolve to `any`, and every
    `language: any` knowledge skill was then offered as if it were a Move lane."""
    scope = os.path.join(run, "IN-SCOPE.txt")
    if os.path.exists(scope):
        text = open(scope, encoding="utf-8").read().lower()
        counts = {lang: text.count(ext) for ext, lang in
                  ((".move", "move"), (".sol", "solidity"), (".rs", "rust"), (".go", "go"),
                   (".ts", "typescript"), (".cairo", "cairo"), (".sway", "sway"))}
        best = max(counts, key=counts.get)
        if counts[best]:
            return best
    tt = os.path.join(run, "TARGET-TYPE.md")
    if os.path.exists(tt):
        m = re.search(r"^language:\s*([A-Za-z-]+)", open(tt, encoding="utf-8").read(), re.M)
        if m:
            return m.group(1).lower()
    return "any"


def required_mcp(run):
    return ["targets", "audit"]


def required_skill(run):
    """Skills for this target: language match first, then audit lanes with `any`, never a
    knowledge-only skill. A knowledge skill (area ai-engineering) is not a lane and
    offering it in place of one is how a round starts without the skill it needs."""
    lang = _run_language(run)
    dispatch = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "skill-dispatch.json")
    if not os.path.exists(dispatch):
        return []
    skills = (json.load(open(dispatch, encoding="utf-8")).get("skills") or {})
    def lane(name, meta):
        area = str(meta.get("area", "")).lower()
        return area not in ("ai-engineering", "secondary")
    exact = sorted(n for n, m in skills.items() if str(m.get("language", "")).lower() == lang and lane(n, m))
    mild = sorted(n for n, m in skills.items() if str(m.get("language", "")).lower() == "any" and lane(n, m))
    return (exact + mild)[:4]


def _meta_gates() -> dict:
    """Run the Lead-discipline gates automatically (operator 2026-11-17): enforcement must
    not depend on the agent remembering to call it. Additive output only."""
    import subprocess
    out = {}
    try:
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "lead_state.py"), "check"],
                           capture_output=True, text=True, timeout=30)
        out["lead_state"] = r.returncode
        if r.returncode != 0:
            out["lead_state_note"] = (r.stdout or r.stderr).strip().splitlines()[-1][:120]
    except Exception as exc:
        out["lead_state"] = -1
        out["lead_state_note"] = f"gate error: {exc}"[:120]
    try:
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "directive_lint.py")],
                           capture_output=True, text=True, timeout=60)
        out["directive_lint"] = r.returncode
    except Exception:
        out["directive_lint"] = -1
    # function-level attribution (the unit-mismatch gate: rows must name functions, not only families)
    try:
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "line_attention.py"),
                            "--run", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "audits", "1inch-20261117"), "--maps", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "maps"), "--limit", "1"],
                           capture_output=True, text=True, timeout=60)
        m = re.search(r"untouched_functions=(\d+)/(\d+)", r.stdout)
        if m:
            out["functions_unattributed"] = f"{m.group(1)}/{m.group(2)}"
            if int(m.group(1)) > 0:
                out["functions_note"] = "rows name families not functions - attribute members= lists or the claim outruns the inspection"
    except Exception:
        pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="audit round directory")
    ap.add_argument("--max-rounds", type=int, default=20)
    ap.add_argument("--stagnation-n", type=int, default=3)
    ap.add_argument("--record", action="store_true", help="append the decision to LOOP.jsonl")
    a = ap.parse_args()

    gate = run_gate(a.run)
    cov = coverage(a.run)
    _cg = close_gaps(a.run)
    cov["abandoned"] = _cg["abandoned"]
    cov["abandoned_sample"] = _cg["samples"]
    history = read_jsonl(os.path.join(a.run, "LOOP.jsonl"))
    verdict, reason = decide(gate, cov, history, a.max_rounds, a.stagnation_n)
    objective, feedback = choose(cov)
    if objective == "none" and verdict == "continue":
        verdict, reason = "stop", "done: surface closed, no objective left"

    meta = _meta_gates()
    # door-runner: the cheap doors are CALLED here, and the expensive ones are NAMED when
    # un-walked - the machine calls, the model does not remember (agent-experience rule:
    # discovery must be explicit; a trigger that lives in prose is a trigger never fired)
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    doors = {"skill_compose": [sys.executable, "scripts/skill_compose.py", "--run", "audits/1inch-20261117", "--check"],
             "rule_coverage": [sys.executable, "scripts/rule_coverage.py"],
             "magnitude_gate": None, "output_verbatim_check": None, "target_map": None,
             "blind_guard": None, "doors_cycle": None, "knowledge_forge": None}
    walked = []
    for name in ("skill_compose", "rule_coverage"):
        try:
            r = subprocess.run(doors[name], capture_output=True, text=True, timeout=60, cwd=ROOT)
            walked.append(f"{name}={r.returncode}")
        except Exception:
            walked.append(f"{name}=-1")
    meta["doors_walked"] = walked
    # invalid-areas warning: the Lead SEES what died and why, every round (operator 2026-11-18)
    try:
        import csv as _csv
        _run = a.run.lower()
        _prog = ("nado" if "nado" in _run else "ember" if "ember" in _run
                 else "1inch" if any(k in _run for k in ("1inch", "farming", "delegat")) else None)
        _rows = []
        with open(os.path.join(ROOT, "config", "invalid-areas.tsv"), newline="") as _f:
            for _r in _csv.DictReader(_f, delimiter="\t"):
                if _prog and _r["program"] not in (_prog, "all"):
                    continue
                _rows.append(f"[{_r['verdict']}] {_r['area']} -> BREAK: {_r['break_condition']}")
        if _rows:
            meta["invalid_areas"] = _rows
            meta["invalid_areas_note"] = "WARN the sub-agents: these findings/areas are invalid - do not re-claim them; hunt only through the named BREAK condition"
    except OSError:
        pass
    meta["doors_walked"] = walked
    meta["doors_unwalked"] = [d for d in ("target_map", "blind_guard", "doors_cycle", "magnitude_gate",
                                          "output_verbatim_check", "knowledge_forge")
                              if d not in str(meta)]
    if meta["doors_unwalked"]:
        meta["doors_note"] = "walk these doors this round or record why not - a door in the table that nobody calls is dead weight"
    if meta.get("lead_state") not in (0, None):
        feedback = f"stop: lead_state exit={meta.get('lead_state')} — saturation below minimum, dispatch a unit NOW. " + (feedback or "")
    print(json.dumps({
        "run": a.run,
        "gates": meta,
        "gate": gate,
        "coverage": {k: (v[:5] if isinstance(v, list) else v) for k, v in cov.items()},
        "rounds_recorded": len(history),
        "decision": verdict,
        "why": reason,
        "next_objective": objective,
        "feedback": feedback,
        # The objective is what the heartbeat sends; a tool not listed here is not called.
        # AGENTS.md "Tool wiring" is the authority for the sequence; this is its driver form.
        "required_mcp": required_mcp(a.run),
        "required_skill": required_skill(a.run),
        "required_tools": [
            "rule_run",        # every gate/lint, so the exit code is not lost behind a pipe
            "severity_guard",  # a band 4-5 claim is sent as JSON before it is written
            "prose_guard",     # the draft sentence is linted before it is sent
            "skip_guard",      # before claiming coverage or converting a row
            "blind_guard",     # type + map + hypothesis order still hold
        ],
    }, indent=1))

    if a.record:
        rec = {"ts": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
               "run": os.path.basename(a.run.rstrip("/")),
               "decision": verdict, "why": reason, "objective": objective,
               "units": cov["units"], "untouched": len(cov["untouched"]),
               "bare_refuted": cov["bare_refuted"], "prose": cov["prose"],
            "abandoned": cov.get("abandoned"), "abandoned_sample": cov.get("abandoned_sample"),
               "gate_exit": None if gate is None else gate["exit"],
               "valid_rows": (gate or {}).get("stats", {}).get("valid_rows"),
               "required_tools": ["rule_run", "severity_guard", "prose_guard", "skip_guard", "blind_guard"]}
        with open(os.path.join(a.run, "LOOP.jsonl"), "a") as f:
            f.write(json.dumps(rec) + "\n")
    return 0 if verdict == "continue" or reason.startswith("done") else 2


if __name__ == "__main__":
    sys.exit(main())
