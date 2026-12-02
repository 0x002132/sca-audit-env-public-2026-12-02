#!/usr/bin/env python3
"""Row gate + coverage algebra for this run. Fail closed.

Ported 2026-11-16 from audits/cetus-sui-20261113/eval.py for a Solidity run:
the only change is file_line(), which accepts .sol as well as .move, plus this note.
Provenance body, verdict table and coverage algebra are verbatim.

2026-11-18 (rule 27 repair, receipt audits/1inch-20261117/lane-rows-u32.tsv gate re-run):
file_line() extended to every source extension code_map.py maps (rs, sol, move, go, ts, js,
py, cairo, sway, func, tact) - the gate refused a Rust run's only legal surface (.rs:line)
with 'surface must be a source file:line'. The widening is additive: it cannot make a row
that previously passed start failing, and the verdict table above is unchanged.

    python3 audits/relay-20261115/red-settle-2/eval.py --rows audits/relay-20261115/red-settle-2/ROWS.tsv [--close]

Schema (one row per cross-component edge site, or per module whose state writers have no edge):

  id | surface(file:line) | archetype | asset | invariant | boundary | impact | likelihood |
  pre={...} | attempt={...} | evidence=0..4 | verdict | fixture_ticket | claim | shard

`pre` is the set of preconditions the defect needs; `attempt` is the subset actually built.
coverage = |attempt & pre| / |pre|, and it is the only thing that makes refuted legal.

| verdict | required |
|---|---|
| converted | coverage 1.00, evidence>=3 (executes + negative control), claim with [PASS], file:line, victim=, victim_delta=, control=, privilege= |
| refuted   | coverage 1.00, claim with defeat=<file:line> |
| blocked   | fixture_ticket=<the missing double>; "out of surface"/"too complex"/"not reachable" are refused |
| analysed  | claim with actor=, path=, guard=<file:line>, why=<why no harm is reachable> |
| untouched | nothing - a gap. --close fails on it |
| skipped   | refused. An unexamined site is a gap; a one-line excuse is not a record |

The gate is a filter: it rejects rows that carry no attempt. It does not make the reasoning
better, and a passing run is smaller, not stronger.
"""
import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

VERDICTS = {"converted", "refuted", "blocked", "analysed", "untouched", "skipped"}

# A refutation must be the strongest form of the premise (measured 2026-11-21: three blind arms
# closed their nearest misses with a refutation of a weaker shape; the venue's 1942-class finding
# is the cross-window accumulation while the arm tested one touch). A row that admits the near
# form is unmeasured is a disposition of the tested shape only, so it cannot be `refuted`.
NEAR_FORM = re.compile(
    r"(strongest[_ ]form|not measured|unmeasured|untested|only the [a-z0-9-]+ (?:shape|case|window)"
    r"|did not test|cannot be tested)",
    re.I,
)

def _workspace_root() -> Path:
    """Walk up from this script until the directory that owns config/.

    The hard-coded parents[2] pointed OUTSIDE the workspace whenever the gate
    ran from scripts/, so known_mechanisms() silently returned an empty set and
    every converted row failed 'unknown mechanism' (root fix, 2026-11-18).
    """
    here = Path(__file__).resolve().parent
    for cand in [here, *here.parents]:
        if (cand / "config" / "defi-mechanisms.tsv").is_file():
            return cand
    return here


ROOT = _workspace_root()
MECH_TSV = ROOT / "config" / "defi-mechanisms.tsv"


def known_mechanisms():
    ids = set()
    try:
        with MECH_TSV.open() as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                ids.add(row["id"])
    except OSError:
        pass
    return ids

FREEZE = re.compile(r"\b(unreachable|freezing|frozen|permanent(?:ly)? lock(?:ed)?|no public path|no exit path|forever locked)\b", re.I)
ENUM = re.compile(r"removers\s*=\s*([^;\n]+)", re.I)
RECOVERY = re.compile(r"recovery\s*=\s*([^;\n]+)", re.I)
# A conversion proves the attacker gained; the payable half is the VICTIM's delta.
# 2026-11-22 (receipt audits/1inch-20261121 + v4lend RECALL-GAP: rows measured the
# attacker delta while every confirmed row measured the victim standing): the row
# gate now refuses a converted row whose victim, victim delta, negative control or
# privilege closure is unstated. Capability-closed is a centralization note, not a claim.
VICTIM = re.compile(r"victim\s*=\s*([^;\n]+)", re.I)
VICTIM_DELTA = re.compile(r"victim_delta\s*=\s*([^;\n]+)", re.I)
CONTROL = re.compile(r"control\s*=\s*([^;\n]+)", re.I)
PRIVILEGE = re.compile(r"privilege\s*=\s*([a-z][a-z-]*)", re.I)
EMPTY_TOKEN = {"", "none", "n/a", "na", "unknown", "tbd", "null", "-"}
CLAIM_PRIVILEGE = {"unprivileged", "capability-open", "capability-init-window"}
# Every claim says what it is relative to what is already known. The marker is a code, not an
# adjective: novelty=novel (no prior report of this shape), novelty=variant:<ref> (same root
# cause as a reported finding, different site), novelty=fix-residual:<ref> (a fix left the shape
# open - still payable, but not new knowledge). The closed classes duplicate:<ref> and
# prior-art:<ref> may NOT be converted: a shape already reported is closed, never resurfaced.
NOVELTY = re.compile(r"novelty\s*=\s*([a-z][a-z-]*(?::[^;\n]+)?)", re.I)
CLAIM_NOVELTY = {"novel", "variant", "fix-residual"}
CLOSED_NOVELTY = {"duplicate", "prior-art"}
# An unknown is a gap with a name, not a result: it records what this environment cannot
# observe and must name the command that settles it. A converted claim therefore may not
# rest on one - the row stays analysed/blocked until the fact is measured.
UNKNOWN = re.compile(r"\bunknown\s*[:=]", re.I)
COLS = ["id", "surface", "archetype", "asset", "invariant", "boundary", "impact",
        "likelihood", "pre", "attempt", "evidence", "verdict", "fixture_ticket", "claim"]
REFUSED = (
    "out of surface",
    "too complex",
    "not reachable",
    "ticket=none",
    "not reproducible",
    "no fixture",
    "ticket=n/a",
    "not investigated",
    "todo",
)


def as_set(v):
    v = (v or "").strip()
    if v.startswith("{"):
        v = v[1:-1] if v.endswith("}") else v[1:]
    return {p.strip() for p in re.split(r"[,;|]", v) if p.strip()}


def file_line(s):
    return bool(re.search(r"[\w./-]+\.(?:sol|move|rs|go|ts|tsx|js|jsx|mjs|cjs|py|cairo|sway|func|tact|vue|svelte):\d+", s or ""))



def cited_exists(ref):
    """A captured artifact or source reference must resolve to a real path.

    Relative refs are tried against the workspace root and then the target
    checkouts, so a row written from audits/<run> still resolves.
    """
    root = _workspace_root()
    for cand in (ref,):
        cand = cand.strip().strip("`'\");,()[]")
        if not cand:
            continue
        p = Path(cand)
        if p.exists():
            return True
        if not p.is_absolute() and (root / p).exists():
            return True
    rel = ref.strip().lstrip("./")
    hits = list((root / "targets").glob("*/" + rel))
    if hits:
        return True
    if "/" not in rel:
        for hit in (root / "targets").glob("**/" + rel):
            return True
    return False

def load(path):
    text = [l for l in open(path, errors="ignore").read().split("\n") if l.strip() and not l.startswith("#")]
    head = [h.strip() for h in text[0].split("\t")]
    missing = [c for c in COLS if c not in head]
    if missing:
        print(f"FAIL: header missing columns {missing}; expected {COLS}")
        return None, head
    idx = {c: head.index(c) for c in COLS}
    rows = []
    for n, line in enumerate(text[1:], 2):
        cells = line.split("\t")
        rows.append((n, {c: (cells[i].strip() if i < len(cells) else "") for c, i in idx.items()}))
    return rows, head


def check(rows):
    st = {v: 0 for v in VERDICTS}
    bad, cov_sum, closed = [], 0.0, 0
    analysed_said, covs = [], []
    novelty = {"novel": 0, "variant": 0, "fix-residual": 0}
    seen_ids = set()
    for n, r in rows:
        v = r["verdict"].lower()
        where = f"row {n} [{r['id']}]"
        if r["id"] in seen_ids:
            bad.append(f"{where}: duplicate id — a second row under one id counts one site twice")
            continue
        seen_ids.add(r["id"])
        ev_raw = (r.get("evidence") or "").strip()
        if ev_raw:
            if not re.fullmatch(r"\d+", ev_raw):
                bad.append(f"{where}: evidence must be an integer 0..4, got {ev_raw[:60]!r}")
            elif not (0 <= int(ev_raw) <= 4):
                bad.append(f"{where}: evidence {ev_raw} outside 0..4")
        if v not in VERDICTS:
            bad.append(f"{where}: verdict {v!r} not in {sorted(VERDICTS)}")
            continue
        st[v] += 1
        mnov = NOVELTY.search(r["claim"])
        if v == "converted" and mnov:
            ncls = mnov.group(1).strip().lower().split(":")[0]
            if ncls in novelty:
                novelty[ncls] += 1
        if not file_line(r["surface"]):
            bad.append(f"{where}: surface must be a source file:line, got {r['surface']!r}")
        if v == "skipped":
            bad.append(f"{where}: skipped is not a verdict; write analysed with actor=path=guard=why= or blocked with fixture_ticket=")
            continue
        if v == "untouched":
            continue
        pre, att = as_set(r["pre"]), as_set(r["attempt"])
        if not pre:
            bad.append(f"{where}: verdict {v} with an empty pre set is unmeasurable")
            continue
        closed += 1
        if not att <= pre:
            bad.append(f"{where}: attempt holds {sorted(att - pre)} which is not in pre")
        cov = len(att & pre) / len(pre)
        covs.append((r["id"], cov))
        if v == "refuted":
            near = NEAR_FORM.search(r["claim"])
            if near:
                bad.append(
                    f"{where}: refuted row admits the near/strongest form is unmeasured ({near.group(0)!r}); "
                    "a refutation must be the strongest form of the premise - write analysed for the shape tested"
                )
            if cov < 0.999:
                bad.append(f"{where}: refuted at coverage {cov:.2f}; below 1.00 the row is untouched")
            if "defeat=" not in r["claim"] or not file_line(r["claim"]):
                bad.append(f"{where}: refuted without defeat=<file:line> in claim=")
        elif v == "converted":
            if cov < 0.999:
                bad.append(f"{where}: converted at coverage {cov:.2f}; a claim needs the whole precondition set")
            try:
                evn = int(re.sub(r"\D", "", r["evidence"]) or -1)
            except ValueError:
                evn = -1
            if evn < 3:
                bad.append(f"{where}: converted needs evidence>=3, got {r['evidence']!r}")
            flat = r["claim"].replace(" ", "")
            if "[PASS]" not in flat:
                bad.append(f"{where}: converted without an executed [PASS] in claim=")
            if "log=" not in flat:
                bad.append(f"{where}: converted without log=<captured test output> in claim=")
            else:
                m_log = re.search(r"log=([^\s;]+)", r["claim"])
                if m_log and not cited_exists(m_log.group(1)):
                    bad.append(
                        f"{where}: log={m_log.group(1)!r} does not resolve to a file; a captured output is a path the run can read"
                    )
            if not file_line(r["claim"]):
                bad.append(f"{where}: converted without a file:line")
            claim_text = " ".join([r.get("claim", ""), r.get("impact", ""), r.get("boundary", "")])
            mech = re.search(r"mechanism\s*=\s*(M\d+)", claim_text)
            if not mech:
                bad.append(
                    f"{where}: converted without mechanism=M<n> (name the mechanism from "
                    "config/defi-mechanisms.tsv that this boundary belongs to)"
                )
            elif mech.group(1) not in known_mechanisms():
                bad.append(f"{where}: unknown mechanism {mech.group(1)}")
            mn = NOVELTY.search(r["claim"])
            nov = mn.group(1).strip().lower() if mn else ""
            if not nov:
                bad.append(
                    f"{where}: converted without novelty=<novel|variant:<ref>|fix-residual:<ref>>; every claim "
                    "carries the code that says whether it is new or a residual of a known shape"
                )
            else:
                ncls = nov.split(":")[0]
                if ncls in CLOSED_NOVELTY:
                    bad.append(
                        f"{where}: novelty={nov} is not a claim; a shape already reported at this site is "
                        "closed and is never resurfaced as a new finding"
                    )
                elif ncls not in CLAIM_NOVELTY:
                    bad.append(f"{where}: novelty={ncls} is not a class (use novel, variant:<ref>, fix-residual:<ref>)")
                elif ncls != "novel" and ":" not in nov:
                    bad.append(f"{where}: novelty={ncls} needs the reference it descends from (novelty={ncls}:<ref>)")
            for pat, label, why in (
                (VICTIM, "victim", "name the party whose value or authority moves"),
                (VICTIM_DELTA, "victim_delta", "measure what that party loses, as a number"),
                (CONTROL, "control", "name the negative control under which the harm vanishes"),
            ):
                m = pat.search(r["claim"])
                val = m.group(1).strip() if m else ""
                if val.lower() in EMPTY_TOKEN:
                    bad.append(f"{where}: converted without {label}=<...> in claim= ({why})")
            mv = VICTIM_DELTA.search(r["claim"])
            if mv and mv.group(1).strip().lower() not in EMPTY_TOKEN and not re.search(r"\d", mv.group(1)):
                bad.append(f"{where}: victim_delta= carries no number; a loss that is not counted is not measured")
            mp = PRIVILEGE.search(r["claim"])
            priv = mp.group(1).strip().lower() if mp else ""
            if not priv:
                bad.append(
                    f"{where}: converted without privilege=<unprivileged|capability-open|capability-init-window>; "
                    "a trigger that needs a capability the actor does not hold is a centralization note, not a claim"
                )
            elif priv not in CLAIM_PRIVILEGE:
                bad.append(
                    f"{where}: privilege={priv} is not a claim (capability-closed is a centralization note; "
                    "guard-weak and unknown settle with scripts/privilege_closure.py)"
                )
            if UNKNOWN.search(claim_text):
                bad.append(
                    f"{where}: converted claim rests on unknown:; an unknown is a gap that names the command "
                    "which settles it, never a measured result (settle it, or record the row as analysed/blocked "
                    "with `unknown: <what settles it>`)"
                )
            if FREEZE.search(claim_text):
                if not ENUM.search(claim_text):
                    bad.append(
                        f"{where}: freeze/lock claim without removers= "
                        "(list every function that can empty the state, with the generic "
                        "type argument the claim needs instantiated)"
                    )
                if not RECOVERY.search(claim_text):
                    bad.append(
                        f"{where}: freeze/lock claim without recovery= "
                        "(run the documented next step once, and state its exit code; "
                        "if it succeeds the finding is a precondition, not a lock)"
                    )
        elif v == "blocked":
            t = r["fixture_ticket"]
            if not t:
                bad.append(f"{where}: blocked without fixture_ticket=")
            for k in REFUSED:
                if k in t.lower():
                    bad.append(f"{where}: blocked on {k!r} is not a ticket")
        elif v == "analysed":
            for k in ("actor=", "path=", "guard=", "why="):
                if k not in r["claim"]:
                    bad.append(f"{where}: analysed needs {k} in claim=")
            if "guard=" in r["claim"] and not file_line(r["claim"]):
                bad.append(f"{where}: analysed needs guard=<file:line>")
            g = re.search(r"guard=([^\s]+)", r["claim"])
            w = re.search(r"why=(.*?)(?=\s(?:actor|path|guard|why|cwe|cvss)=|$)", r["claim"])
            analysed_said.append((where, r["id"], g.group(1) if g else "",
                                  (w.group(1).strip() if w else ""), r["invariant"]))

    # A column filled by a template is not a disposition. One guard, one why or one
    # invariant text reused across more than TEMPLATE_MAX rows means the arm repeated a
    # sentence instead of reading each site, and the row is thin.
    TEMPLATE_MAX = 3
    for label, pick in (("guard", 2), ("why", 3), ("invariant", 4)):
        buckets = {}
        for item in analysed_said:
            key = item[pick]
            if key:
                buckets.setdefault(key, []).append(item[0])
        for key, who in buckets.items():
            if len(who) > TEMPLATE_MAX:
                for where in who:
                    bad.append(f"{where}: {label} {key!r} repeats in {len(who)} analysed rows "
                               f"(> {TEMPLATE_MAX}); a template is not a disposition")
    for where, rid, g, w, inv in analysed_said:
        if w and len(w) < 30:
            bad.append(f"{where}: analysed why= is {len(w)} chars; name the state that is blocked, not a phrase")

    # rows_valid counts rows that carry a legal disposition; a rejected row is not valid
    # even though it has a verdict cell.
    refused = {m.group(1) for m in (re.match(r"row \d+ \[([^\]]+)\]", b) for b in bad) if m}
    kept = [c for rid, c in covs if rid not in refused]
    closed = len(kept)
    cov_sum = sum(kept)
    return st, bad, closed, cov_sum, novelty


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True)
    ap.add_argument("--close", action="store_true",
                    help="also require untouched==0: a gap cannot be reported as coverage")
    a = ap.parse_args(argv)
    if not os.path.exists(a.rows):
        print(f"ERROR: {a.rows} not found")
        return 1
    rows, _ = load(a.rows)
    if rows is None:
        return 1
    if not rows:
        print("FAIL: no rows; a run with no disposition has no evidence")
        return 1
    st, bad, closed, cov_sum, novelty = check(rows)
    total = len(rows)
    out = {"rows_total": total,
           "rows_valid": closed,
           "ratio": round(closed / total, 3) if total else 0.0,
           "mean_coverage_of_closed": round(cov_sum / closed, 3) if closed else 0.0,
           "by_verdict": st,
           "fixture_tickets_open": st["blocked"],
           "claims": st["converted"],
           "claim_novelty": novelty}
    print(json.dumps(out, indent=1))
    for b in bad[:20]:
        print("  FAIL", b)
    if len(bad) > 20:
        print(f"  ... {len(bad) - 20} more")
    if bad:
        print(f"FAIL: {len(bad)} row defects")
        return 1
    if a.close and st["untouched"]:
        print(f"FAIL: {st['untouched']} untouched rows; a close cannot claim coverage over a gap")
        return 1
    if a.close and st["converted"] == 0:
        print("FAIL: 0 converted claims; `analysed` is a disposition, not a result, and a round "
              "that converted nothing has not audited the target")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
