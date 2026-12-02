#!/usr/bin/env python3
"""langmap — parsers for the non-Solidity languages in this workspace.

Same output shape as `code_map.parse` so a single map and a single gate cover
Move, Rust, Go, TypeScript and Python. Regex, not a compiler: it finds shapes and
forces a decision; it never claims completeness.
"""
from __future__ import annotations

import posixpath
import re
from pathlib import Path

CALL = re.compile(r"\b([A-Za-z_][\w.]*)\s*\(")
KEYWORDS = {"if", "for", "while", "match", "return", "Some", "Ok", "Err", "new",
            "require", "assert", "assert_eq", "revert", "emit", "panic", "vec"}


def clean(s: str, width: int = 160) -> str:
    return " ".join(s.replace("\t", " ").replace("\n", " ").split())[:width]


def body_of(text: str, start: int, limit: int = 4000) -> str:
    return text[start:start + limit]


def calls_writes(body: str) -> tuple[list[str], list[str]]:
    calls = sorted({c.group(1) for c in CALL.finditer(body) if c.group(1) not in KEYWORDS})
    writes = sorted({m.group(1) for m in re.finditer(
        r"(?m)^\s*([A-Za-z_][\w.\[\]]*)\s*(?:=|\+=|-=|\*=|/=|\+\+|--)", body)})
    return calls[:8], writes[:8]


def f(name, params, vis, mut, line, body, mods="", guards=""):
    calls, writes = calls_writes(body)
    conds = " ".join(m.group(0)[:120] for m in
                     re.finditer(r"(?:assert!?|ensure!|require!|abort|if)\s*[^;{]{0,120}", body))
    branches = len(re.findall(r"(?:assert!?|ensure!|require!|abort|if)\b", body))
    return {"name": name, "params": clean(params), "vis": vis, "mut": mut,
            "mods": clean(mods, 60), "line": line, "calls": ",".join(calls),
            "writes": ",".join(writes), "guards": clean(guards, 120),
            "guards_all": clean(conds + " " + guards, 4000),
            "branches": str(branches), "body_lines": str(body.count("\n") + 1) if body else "0"}



def match_body(text: str, start: int) -> tuple[str, str]:
    """Classify what follows a parsed signature at `start` (index just past it).

    Returns ("bodiless", "") when the declaration ends at a `;` at bracket depth 0
    (a trait/interface signature), or ("body", <brace-matched slice>) otherwise.
    The slice is the declaration's OWN body: the scan never crosses a `;` or a
    closing brace, so a declaration can no longer borrow the body of the function
    that follows it (the language-difference bug checked on 2026-11-18).
    """
    i, depth, n = start, 0, len(text)
    while i < n:
        c = text[i]
        if c in "<[(":
            depth += 1
        elif c in ">])":
            depth = max(0, depth - 1)
        elif depth == 0:
            if c == ";":
                return "bodiless", ""
            if c == "{":
                d, j = 1, i + 1
                while j < n and d:
                    if text[j] == "{":
                        d += 1
                    elif text[j] == "}":
                        d -= 1
                    j += 1
                return "body", text[i:j]
        i += 1
    return "bodiless", ""


def imports_of(text: str) -> list[str]:
    out = []
    pats = [r'(?m)^\s*use\s+([^;]+);',
            r'(?m)^\s*import\s+\(([^)]*)\)',
            r'(?m)^\s*import\s+([^;\n]+)',
            r'(?m)^\s*from\s+(\S+)\s+import',
            r'(?m)^\s*import\s+.*?["\']([^"\']+)["\']']
    for pat in pats:
        try:
            found = re.findall(pat, text)
        except re.error:
            continue
        for raw in found:
            for part in re.split(r"[\s,]+", raw):
                part = part.strip().strip('"\'')
                if part and part not in ("(", ")", "import", "from"):
                    out.append(part[:120])
    return sorted(set(out))[:80]


# ---------------------------------------------------------------- Move
MOVE_MOD = re.compile(r"(?m)^\s*module\s+([\w:]+)")
MOVE_FUN = re.compile(r"(?m)^\s*(public\s*\(\s*friend\s*\)\s+|public\s+entry\s+|public\s+|entry\s+)?fun\s+(\w+)\s*(?:<[^>]*>)?\s*\(([^)]*)\)\s*((?:\[[^\]]*\]|[^;{])*)")
MOVE_STRUCT = re.compile(r"(?m)^\s*(?:public\s+)?struct\s+(\w+)")


def parse_move(text: str, rel: str) -> dict:
    funcs = []
    for m in MOVE_FUN.finditer(text):
        vis_raw = (m.group(1) or "").strip()
        vis = "public" if vis_raw.startswith("public") else "internal"
        if vis_raw.startswith("entry"):
            vis = "public"
        _, body = match_body(text, m.end())
        guards = " ".join(m.group(0)[:60] for m in re.finditer(r"assert!\s*\([^;]{0,60}", body))
        # Move has no `view` keyword: a function is read-only when no parameter is a mutable
        # reference and it is not an entry point. `&mut TxContext` therefore marks it as writing.
        params = m.group(3) or ""
        readonly = "&mut" not in params and "entry" not in vis_raw
        funcs.append(f(m.group(2), m.group(3), vis, "view" if readonly else "nonpayable",
                       text.count("\n", 0, m.start()) + 1, body,
                       mods=vis_raw, guards=guards))
    return {"rel": rel, "purpose": "", "contracts": [(("module"), m.group(1)) for m in MOVE_MOD.finditer(text)],
            "funcs": funcs, "states": sorted({m.group(1) for m in MOVE_STRUCT.finditer(text)}),
            "events": [], "imports": [x for x in imports_of(text) if "::" in x or x.startswith("0x")]}


# ---------------------------------------------------------------- Rust
RS_FN = re.compile(r"(?m)^\s*(pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+(\w+)\s*(?:<[^>]*>)?\s*\(([^)]*)\)\s*((?:\[[^\]]*\]|[^;{])*)")
RS_STRUCT = re.compile(r"(?m)^\s*(?:pub\s+)?(?:struct|enum|trait)\s+(\w+)")


def parse_rust(text: str, rel: str) -> dict:
    funcs = []
    for m in RS_FN.finditer(text):
        vis = "public" if (m.group(1) or "").strip() == "pub" else "internal"
        _, body = match_body(text, m.end())
        tail = m.group(4)
        mut = "view" if ("&self" in m.group(3) and "&mut self" not in m.group(3)) else "nonpayable"
        guards = " ".join(x.group(0)[:50] for x in list(re.finditer(r"(?:assert!?|ensure!|require!)\s*\([^;]{0,50}", body))[:3])
        funcs.append(f(m.group(2), m.group(3), vis, mut,
                       text.count("\n", 0, m.start()) + 1, body,
                       mods=clean(tail, 40), guards=guards))
    return {"rel": rel, "purpose": "", "contracts": [("type", m.group(1)) for m in RS_STRUCT.finditer(text)],
            "funcs": funcs, "states": sorted({m.group(1) for m in RS_STRUCT.finditer(text)}),
            "events": [], "imports": imports_of(text)}


# ---------------------------------------------------------------- Go
GO_FN = re.compile(r"(?m)^func\s+(?:\([^)]*\)\s*)?(\w+)\s*\(([^)]*)\)\s*([^{]*)")
GO_TYPE = re.compile(r"(?m)^type\s+(\w+)\s+(?:struct|interface)")


def go_params(raw: str) -> str:
    out = []
    for part in [x.strip() for x in raw.split(",") if x.strip()]:
        bits = part.split()
        if len(bits) == 2:
            out.append(f"{bits[1]} {bits[0]}")
        else:
            out.append(part)
    return ", ".join(out)


def parse_go(text: str, rel: str) -> dict:
    funcs = []
    for m in GO_FN.finditer(text):
        name = m.group(1)
        vis = "public" if name[:1].isupper() else "internal"
        bstart = text.find("{", m.end())
        body = body_of(text, bstart) if bstart > 0 else ""
        guards = " ".join(x.group(0)[:50] for x in list(re.finditer(r"if\s+[^;{]{0,50}\{", body))[:2])
        funcs.append(f(name, go_params(m.group(2)), vis, "nonpayable",
                       text.count("\n", 0, m.start()) + 1, body,
                       mods=clean(m.group(3), 40), guards=guards))
    return {"rel": rel, "purpose": "", "contracts": [("type", m.group(1)) for m in GO_TYPE.finditer(text)],
            "funcs": funcs, "states": sorted({m.group(1) for m in GO_TYPE.finditer(text)}),
            "events": [], "imports": imports_of(text)}


# ---------------------------------------------------------------- TS / JS
TS_FN = re.compile(r"(?m)^\s*(export\s+)?(?:default\s+)?(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)\s*([^{;]*)")
TS_ARROW = re.compile(r"(?m)^\s*(export\s+)?const\s+(\w+)\s*=\s*(?:async\s*)?\(([^)]*)\)\s*=>")
TS_CLASS = re.compile(r"(?m)^\s*(?:export\s+)?class\s+(\w+)")


def parse_ts(text: str, rel: str) -> dict:
    funcs = []
    for rx, is_arrow in ((TS_FN, False), (TS_ARROW, True)):
        for m in rx.finditer(text):
            vis = "public" if m.group(1) else "internal"
            name = m.group(2)
            params = m.group(3)
            line = text.count("\n", 0, m.start()) + 1
            bstart = text.find("{", m.end()) if not is_arrow else m.end()
            body = body_of(text, bstart) if bstart > 0 else ""
            funcs.append(f(name, params, vis, "nonpayable", line, body,
                           mods="arrow" if is_arrow else ""))
    return {"rel": rel, "purpose": "", "contracts": [("class", m.group(1)) for m in TS_CLASS.finditer(text)],
            "funcs": funcs, "states": [], "events": [], "imports": imports_of(text)}


# ---------------------------------------------------------------- Python
PY_FN = re.compile(r"(?m)^\s*(?:async\s+)?def\s+(\w+)\s*\(([^)]*)\)\s*([^:]*)")
PY_CLASS = re.compile(r"(?m)^class\s+(\w+)")


def parse_py(text: str, rel: str) -> dict:
    funcs = []
    for m in PY_FN.finditer(text):
        name = m.group(1)
        vis = "public" if not name.startswith("_") else "internal"
        line = text.count("\n", 0, m.start()) + 1
        body = body_of(text, m.end())
        funcs.append(f(name, go_params(m.group(2)), vis, "nonpayable", line, body,
                       mods=clean(m.group(3), 40)))
    return {"rel": rel, "purpose": "", "contracts": [("class", m.group(1)) for m in PY_CLASS.finditer(text)],
            "funcs": funcs, "states": [], "events": [], "imports": imports_of(text)}


PARSERS = {".move": parse_move, ".rs": parse_rust, ".go": parse_go,
           ".ts": parse_ts, ".tsx": parse_ts, ".js": parse_ts, ".jsx": parse_ts,
           ".py": parse_py}
LANG = {".sol": "solidity", ".move": "move", ".rs": "rust", ".go": "go",
        ".ts": "typescript", ".tsx": "typescript", ".js": "javascript",
        ".jsx": "javascript", ".py": "python"}


HINTS = [("vault", "vault / share accounting"), ("bridge", "bridge / message passing"),
         ("oracle", "price source"), ("pool", "pool accounting"), ("swap", "swap path"),
         ("router", "entry routing"), ("config", "configuration"), ("deploy", "deployment"),
         ("test", "test harness"), ("mock", "mock"), ("sdk", "client SDK"),
         ("instruction", "instruction handler"), ("state", "state object"),
         ("event", "event types"), ("error", "error types"), ("math", "math helper")]


def hint(text: str, rel: str) -> str:
    for line in text.splitlines()[:60]:
        st = line.strip()
        if st.startswith(("//", "#", "*", "/*")) and not st.startswith(("///", "//!", "/**")):
            body = st.lstrip("/*# ").strip()
            if body and not body.lower().startswith(("spdx", "copyright", "license")):
                return body[:120]
    low = rel.lower()
    for key, label in HINTS:
        if key in low:
            return f"{label} (hint from filename; verify)"
    return "purpose not stated (write it before auditing)"


def parse_any(path: Path, root: Path, solidity_parser) -> dict | None:
    ext = path.suffix.lower()
    if ext not in LANG:
        return None
    rel = str(path.relative_to(root))
    text = path.read_text(errors="replace")
    if ext == ".sol":
        return solidity_parser(path, root)
    d = PARSERS[ext](text, rel)
    d["lang"] = LANG[ext]
    if not d.get("purpose"):
        d["purpose"] = hint(text, rel)
    return d

def selfcheck() -> int:
    """Regression gate for the body-extraction contract (2026-11-18 root fix).

    Refuses: a bodiless signature borrowing the next body, calls bleeding across
    function boundaries, and a bracketed return type mistaken for a terminator.
    """
    failures = []
    s1 = "trait T {\n    fn sig_only(&self) -> bool;\n}\nfn real() -> u64 { helper_call(); 7 }\n"
    by = {x["name"]: x for x in parse_rust(s1, "s1.rs")["funcs"]}
    if (by.get("sig_only", {}).get("calls") or ""):
        failures.append("rust: bodiless signature borrowed the following body")
    if (by.get("real", {}).get("body_lines") or "0") == "0":
        failures.append("rust: bodied function lost its body")
    s2 = "fn a() { alpha(); }\nfn b() { beta(); }\n"
    by2 = {x["name"]: x for x in parse_rust(s2, "s2.rs")["funcs"]}
    if "beta" in (by2.get("a", {}).get("calls") or ""):
        failures.append("rust: calls bleed across function boundaries")
    s3 = "fn arr() -> Result<[u8; 32]> { Ok([0; 32]) }\n"
    by3 = parse_rust(s3, "s3.rs")["funcs"]
    if len(by3) != 1 or (by3[0]["body_lines"] or "0") == "0":
        failures.append("rust: bracketed return type mistaken for a declaration terminator")
    s4 = "module m {\n    fun sig_only(x: u64);\n    fun real(x: u64) { let y = x; }\n}"
    by4 = {x["name"]: x for x in parse_move(s4, "s4.move")["funcs"]}
    if (by4.get("sig_only", {}).get("calls") or ""):
        failures.append("move: bodiless signature borrowed the following body")
    s5 = "function sigOnly(uint256 x) external;\nfunction real(uint256 x) external { dep(); }\n"
    k5, b5 = match_body(s5, s5.index(")") + 1)
    k6, b6 = match_body(s5, s5.index("dep") - 2)
    if k5 != "bodiless":
        failures.append("solidity: interface signature not classified bodiless")
    if "dep" not in b6:
        failures.append("solidity: body slice not brace-matched")
    if failures:
        for f in failures:
            print("FAIL:", f)
        return 1
    print("langmap --check: OK (bodiless, bleed, bracket-return, move, solidity)")
    return 0


if __name__ == "__main__":
    import sys as _sys
    if "--check" in _sys.argv:
        _sys.exit(selfcheck())
    print("usage: langmap.py --check")
