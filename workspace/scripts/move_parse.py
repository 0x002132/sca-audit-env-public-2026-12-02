#!/usr/bin/env python3
"""Move-language front end for repo_scan.py.

Parses Sui Move packages at source level: modules, structs (object state),
functions with visibility/entry/capability parameters, local state writes,
emitted events, static call edges, entry-point flows, and invariant candidates.
Deterministic, no network. It is a bounded brace/regex parser, not the Move
compiler; `sui move build` / `sui move test` remain the semantic authority.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

MODULE_RE = re.compile(r"\bmodule\s+([A-Za-z0-9_]+)::([A-Za-z0-9_]+)\s*([{;])")
STRUCT_RE = re.compile(r"\bstruct\s+([A-Za-z0-9_]+)\b")
FUN_RE = re.compile(r"\bfun\s+([A-Za-z0-9_]+)")
USE_RE = re.compile(r"^\s*use\s+([A-Za-z0-9_:]+)(?:\s+as\s+([A-Za-z0-9_]+))?\s*;", re.M)
FRIEND_RE = re.compile(r"^\s*friend\s+([A-Za-z0-9_]+::[A-Za-z0-9_]+)\s*;", re.M)
CALL_RE = re.compile(r"\b([A-Za-z0-9_]+)::([A-Za-z0-9_]+)\s*(?:<[^;{}()]*>)?\s*\(")
ASSERT_RE = re.compile(r"assert!\s*\(")
EMIT_RE = re.compile(r"\b(?:event::emit(?:_event)?|emit)\s*(?:::<[^;{}]*>)?\s*\(\s*(?:&?mut\s+)?(?:[A-Za-z0-9_]+::)?([A-Za-z0-9_]+)")
WRITE_RE = re.compile(r"\b([a-z_][A-Za-z0-9_]*)\.([a-z_][A-Za-z0-9_]*)\s*=(?!=)")
MATH_RE = re.compile(r"\b(math|ray_math|dynamic_calculator|calculator)::([A-Za-z0-9_]+)")
ORACLE_RE = re.compile(r"\b(oracle(?:_pro|_provider|_dynamic_getter)?|price_oracle|oracle_utils)::([A-Za-z0-9_]+)")

MUTATING_PREFIX = ("transfer::", "dynamic_field::", "dynamic_object_field::", "table::", "bag::", "object::", "balance::", "coin::", "event::")

LIMITATIONS = [
    "Move parsing is a bounded brace/regex pass over module/struct/function blocks; macro expansions and generated code are not expanded.",
    "Call edges are module-name resolved: aliased imports, generic dispatch, and same-name modules in different packages may stay unresolved.",
    "State writes are detected from tuple/object field assignments (obj.field = ...); mutation hidden inside helper modules is attributed to the immediate callee only.",
    "Capability requirements come from explicit `&Cap` / `&mut Cap` parameters; capability checks performed indirectly inside callees are not inlined.",
]


def blank_out(text: str) -> str:
    """Blank comments and string bodies, preserving offsets and newlines."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            for k in range(i, j):
                out[k] = " "
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            for k in range(i + 1, min(j, n)):
                if out[k] != "\n":
                    out[k] = " "
            i = j + 1
        else:
            i += 1
    return "".join(out)


def match_pair(code: str, open_idx: int, open_ch="{", close_ch="}"):
    depth = 0
    for i in range(open_idx, len(code)):
        if code[i] == open_ch:
            depth += 1
        elif code[i] == close_ch:
            depth -= 1
            if depth == 0:
                return i
    return len(code) - 1


def split_top_level(text: str, start: int, end: int):
    parts, depth, cur = [], 0, start
    for i in range(start, end):
        ch = text[i]
        if ch in "(<[{":
            depth += 1
        elif ch in ")>]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(text[cur:i])
            cur = i + 1
    tail = text[cur:end]
    if tail.strip():
        parts.append(tail)
    return [p.strip() for p in parts if p.strip()]


def line_of(code: str, idx: int) -> int:
    return code.count("\n", 0, idx) + 1


def parse_params(code: str, start: int, end: int):
    params = []
    for raw in split_top_level(code, start, end):
        m = re.match(r"([A-Za-z0-9_]+)\s*:\s*(.+)$", raw, re.S)
        if m:
            pname, ptype = m.group(1), re.sub(r"\s+", " ", m.group(2)).strip()
            params.append({"name": pname, "type": ptype})
    return params


def capability_of(param_type: str):
    m = re.search(r"\b([A-Za-z0-9_]*Cap)\b", param_type or "")
    return m.group(1) if m else None


def parse_move_file(rel: str, text: str):
    code = blank_out(text)
    pkg = rel.split("/")[0] if "/" in rel else "pkg"
    records = []
    decls = list(MODULE_RE.finditer(code))
    for idx, mm in enumerate(decls):
        if mm.group(3) == "{":
            open_idx = mm.end() - 1
            end = match_pair(code, open_idx)
            body_off, body_end = open_idx + 1, end
        else:  # Move 2024 label form: `module pkg::name;` spans to the next declaration
            body_off = mm.end()
            body_end = decls[idx + 1].start() if idx + 1 < len(decls) else len(code)
        body = code[body_off:body_end]
        name = f"{mm.group(1)}::{mm.group(2)}"
        rec = {
            "name": name,
            "module": mm.group(2),
            "package": mm.group(1),
            "package_dir": pkg,
            "kind": "module",
            "file": rel,
            "line": line_of(code, mm.start()),
            "bases": [],
            "structs": [],
            "state_vars": [],
            "events": [],
            "functions": [],
            "friend_declarations": [],
            "uses": [],
        }
        for u in USE_RE.finditer(code[body_off:body_end]):
            rec["uses"].append({"path": u.group(1), "alias": u.group(2), "line": line_of(code, body_off + u.start())})
        for f in FRIEND_RE.finditer(code[body_off:body_end]):
            rec["friend_declarations"].append(f.group(1))
        # structs (module-level fields become object state)
        for sm in STRUCT_RE.finditer(body):
            s_open = body.find("{", sm.end())
            s_semi = body.find(";", sm.end())
            if s_open < 0 or (0 <= s_semi < s_open):
                rec["structs"].append({"name": sm.group(1), "fields": [], "line": line_of(code, body_off + sm.start()), "abilities": []})
                continue
            s_end = match_pair(body, s_open)
            between = body[sm.end():s_open]
            abil = re.search(r"has\s+([^\{\}]+)", between)
            fields = []
            for fld in split_top_level(body, s_open + 1, s_end):
                fm = re.match(r"(?:public\s+)?([A-Za-z0-9_]+)\s*:\s*(.+)$", fld, re.S)
                if fm:
                    fields.append({"name": fm.group(1), "type": re.sub(r"\s+", " ", fm.group(2)).strip()})
            abilities = [a.strip() for a in (abil.group(1) if abil else "").split(",") if a.strip()]
            rec["structs"].append({"name": sm.group(1), "fields": fields, "abilities": abilities,
                                   "line": line_of(code, body_off + sm.start())})
            if abilities and "key" in abilities:
                for fld in fields:
                    rec["state_vars"].append({"name": f"{sm.group(1)}.{fld['name']}", "struct": sm.group(1),
                                              "type": fld["type"], "line": line_of(code, body_off + sm.start())})
        # functions
        for fm in FUN_RE.finditer(body):
            f_open = body.find("{", fm.end())
            if f_open < 0:
                continue
            header = body[max(0, fm.start() - 120):fm.start()]
            cut = max(header.rfind("}"), header.rfind(";"), header.rfind("{"))
            header = header[cut + 1:]
            vis = "private"
            if re.search(r"\bpublic\s*\(", header):
                vis = "public(friend)"
            elif re.search(r"\bpublic\b", header):
                vis = "public"
            elif re.search(r"\bfriend\b", header):
                vis = "friend"
            entry = bool(re.search(r"\bentry\b", header))
            paren = body.find("(", fm.end())
            close = match_pair(body, paren, "(", ")") if paren >= 0 else -1
            params = parse_params(body, paren + 1, close) if close > paren else []
            ret = ""
            if close > 0:
                tail = body[close + 1:f_open]
                rm = re.search(r":\s*([^\{]+)$", tail)
                if rm:
                    ret = re.sub(r"\s+", " ", rm.group(1)).strip()
            f_end = match_pair(body, f_open)
            fbody = body[f_open:f_end + 1]
            calls, bare = [], []
            for c in CALL_RE.finditer(fbody):
                tgt = {"receiver": c.group(1), "method": c.group(2)}
                if tgt not in calls:
                    calls.append(tgt)
            local_names = set(re.findall(r"\bfun\s+([A-Za-z0-9_]+)", body))
            for b in re.finditer(r"(?<![:\w])([a-z_][A-Za-z0-9_]*)\s*(?:<[^<>()]*>)?\s*\(", fbody):
                nm = b.group(1)
                if nm in local_names and nm != fm.group(1) and nm not in bare:
                    bare.append(nm)
            guards = []
            for am in ASSERT_RE.finditer(fbody):
                p = match_pair(fbody, am.end() - 1, "(", ")")
                guards.append(re.sub(r"\s+", " ", fbody[am.end():p]).strip()[:200])
            writes = []
            for w in WRITE_RE.finditer(fbody):
                wrec = {"name": w.group(1), "field": w.group(2), "line": line_of(code, body_off + f_open + w.start())}
                if wrec not in writes:
                    writes.append(wrec)
            emits = []
            for e in EMIT_RE.finditer(fbody):
                if e.group(1) not in emits:
                    emits.append(e.group(1))
            mutates = sorted({p for p in MUTATING_PREFIX if p in fbody})
            caps = sorted({c for c in (capability_of(p["type"]) for p in params) if c})
            rec["functions"].append({
                "name": fm.group(1),
                "visibility": vis,
                "mutability": "entry" if entry else ("pure" if "pure" in header else ""),
                "entry": entry,
                "line": line_of(code, body_off + fm.start()),
                "params": params,
                "returns": ret,
                "guards": guards,
                "writes": writes,
                "emits": emits,
                "calls": calls,
                "bare_calls": bare,
                "mutating_calls": mutates,
                "capabilities": caps,
                "assembly": False,
                "try_catch": False,
                "loc": fbody.count("\n") + 1,
            })
            for e in emits:
                if not any(x["name"] == e for x in rec["events"]):
                    rec["events"].append({"name": e, "line": line_of(code, body_off + f_open)})
        records.append(rec)
    return records


def build_move_graph(records, max_flows=600):
    contracts = {}
    by_module = defaultdict(list)
    for rec in records:
        contracts[rec["name"]] = rec
        by_module[rec["module"]].append(rec)
    edges = []
    for rec in records:
        local = {f["name"] for f in rec["functions"]}
        for fn in rec["functions"]:
            for call in fn["calls"]:
                target = None
                cands = by_module.get(call["receiver"], [])
                if len(cands) == 1 and any(f["name"] == call["method"] for f in cands[0]["functions"]):
                    target = cands[0]
                elif rec in cands and any(f["name"] == call["method"] for f in rec["functions"]):
                    target = rec
                edges.append({
                    "from_contract": rec["name"], "from_function": fn["name"],
                    "receiver": call["receiver"], "method": call["method"],
                    "resolved": ({"kind": "internal" if target is rec else "external",
                                  "contract": target["name"], "method": call["method"], "file": target["file"]}
                                 if target else None),
                })
            if call.get("resolved") if False else False:
                pass
            for bname in fn["bare_calls"]:
                if bname in local:
                    edges.append({
                        "from_contract": rec["name"], "from_function": fn["name"],
                        "receiver": "self", "method": bname,
                        "resolved": {"kind": "internal", "contract": rec["name"], "method": bname},
                    })
    flows = []
    for rec in records:
        for fn in rec["functions"]:
            if not (fn["entry"] or fn["visibility"] in {"public", "public(friend)"}):
                continue
            steps = [{"ref": f"{rec['file']}:{fn['line']}",
                      "operation": f"{rec['name']}::{fn['name']} {'entry' if fn['entry'] else 'public'} entrypoint"
                                   + (f" caps={','.join(fn['capabilities'])}" if fn["capabilities"] else "")}]
            for g in fn["guards"][:6]:
                steps.append({"ref": f"{rec['file']}:{fn['line']}", "operation": f"guard: {g[:160]}"})
            for w in fn["writes"][:8]:
                steps.append({"ref": f"{rec['file']}:{w['line']}", "operation": f"state write: {w['name']}.{w['field']}"})
            for e in fn["emits"][:6]:
                steps.append({"ref": f"{rec['file']}:{fn['line']}", "operation": f"emit {e}"})
            callees = [c for c in edges if c["from_contract"] == rec["name"] and c["from_function"] == fn["name"]]
            for ca in callees[:10]:
                if ca["resolved"]:
                    steps.append({"ref": ca["resolved"].get("file") or rec["file"],
                                  "operation": f"call {ca['resolved']['contract']}::{ca['resolved']['method']}"})
                else:
                    steps.append({"ref": rec["file"], "operation": f"external/unresolved call {ca['receiver']}::{ca['method']}"})
            flows.append({
                "id": f"flow-{rec['module']}-{fn['name']}",
                "name": f"{rec['name']}::{fn['name']}",
                "contract": rec["name"], "layer": rec.get("layer", "core"),
                "entrypoint": f"{rec['file']}:{fn['line']}",
                "mutability": fn["mutability"], "visibility": fn["visibility"],
                "call_dependencies": sorted({(c["resolved"] or {}).get("contract") or c["receiver"] for c in callees}),
                "steps": steps,
            })
            if len(flows) >= max_flows:
                break
        if len(flows) >= max_flows:
            break
    invariants = []
    for rec in records:
        state_names = [v["name"] for v in rec["state_vars"]]
        short = {n.split(".")[-1]: n for n in state_names}
        for fn in rec["functions"]:
            for g in fn["guards"]:
                touched = sorted({full for s, full in short.items() if re.search(r"\b" + re.escape(s) + r"\b", g)})
                if touched and re.search(r"(<=|>=|<|>|==|!=)", g):
                    invariants.append({
                        "id": f"inv-{rec['module']}-{fn['name']}-{len(invariants)}",
                        "kind": "guard-inequality", "contract": rec["name"], "function": fn["name"],
                        "statement": g[:200], "refs": [f"{rec['file']}:{fn['line']}"], "state": touched[:8],
                    })
        writers = defaultdict(list)
        for fn in rec["functions"]:
            for w in fn["writes"]:
                writers[f"{w['name']}.{w['field']}"].append(f"{rec['file']}:{w['line']}")
        lowered = {n.lower(): n for n in state_names}
        pairs = [
            (("total_supply", "total_borrow"), "supply/borrow principal consistency"),
            (("balance", "total_supply"), "reserve balance backs recorded supply"),
            (("debt", "borrow_index"), "debt scaled by borrow index"),
            (("collateral", "loan"), "collateral valuation covers outstanding loan"),
            (("total_reward", "claimed_reward"), "reward liability covers claims"),
        ]
        for needles, label in pairs:
            hit = [low for low in lowered if any(nd in low for nd in needles)]
            if len(hit) >= 2:
                refs = sorted({r for h in hit for r in writers.get(lowered[h], [])})[:6]
                invariants.append({
                    "id": f"inv-{rec['module']}-acct-{len(invariants)}", "kind": "accounting-relation",
                    "contract": rec["name"], "function": None,
                    "statement": f"{sorted(lowered[h] for h in hit)} must stay consistent ({label})",
                    "refs": refs, "state": sorted(lowered[h] for h in hit)[:8],
                })
    entry_points = []
    capabilities = Counter()
    math_sites, oracle_sites = [], []
    events = defaultdict(list)
    for rec in records:
        for fn in rec["functions"]:
            for cap in fn["capabilities"]:
                capabilities[cap] += 1
            if fn["entry"]:
                entry_points.append({"module": rec["name"], "function": fn["name"],
                                     "file": rec["file"], "line": fn["line"],
                                     "params": fn["params"], "capabilities": fn["capabilities"]})
        for e in rec["events"]:
            events[e["name"]].append({"contract": rec["name"], "file": rec["file"], "line": e["line"]})
        for fn in rec["functions"]:
            body_ref = f"{rec['file']}:{fn['line']}"
            for c in fn["calls"]:
                if MATH_RE.fullmatch(f"{c['receiver']}::{c['method']}"):
                    site = {"module": rec["name"], "function": fn["name"], "call": f"{c['receiver']}::{c['method']}", "ref": body_ref}
                    if site not in math_sites:
                        math_sites.append(site)
                if ORACLE_RE.fullmatch(f"{c['receiver']}::{c['method']}"):
                    site = {"module": rec["name"], "function": fn["name"], "call": f"{c['receiver']}::{c['method']}", "ref": body_ref}
                    if site not in oracle_sites:
                        oracle_sites.append(site)
    return {
        "contracts": contracts,
        "call_edges": edges,
        "flows": flows,
        "invariants": invariants,
        "events": dict(events),
        "entry_points": entry_points,
        "capabilities": dict(capabilities),
        "math_sites": math_sites,
        "oracle_sites": oracle_sites,
        "modules": len(records),
        "functions": sum(len(r["functions"]) for r in records),
        "entry_functions": len(entry_points),
        "state_vars": sum(len(r["state_vars"]) for r in records),
        "friend_declarations": sum(len(r["friend_declarations"]) for r in records),
    }