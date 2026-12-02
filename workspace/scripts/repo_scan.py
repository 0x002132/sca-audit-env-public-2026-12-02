#!/usr/bin/env python3
"""repo_scan.py - direct source-level repository scanner.

Maps a target repository from its actual source: folders, files, languages,
layers, contracts, inheritance, imports, functions, modifiers, state,
events, errors, external calls, call/flow graphs, invariant candidates and
coverage accounting. Solidity and Sui Move are parsed in depth; every other
language is inventoried and layered. Output is one JSON document with a stable
SHA-256.

This is a deterministic tool: no network, no corpus calls, no model calls.

Usage:
  python3 scripts/repo_scan.py --source <repo-root> --out <file.json> [--include-vendor] [--max-flows 2000]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

try:
    from move_parse import LIMITATIONS as MOVE_LIMITATIONS
    from move_parse import build_move_graph, parse_move_file
except ImportError:  # pragma: no cover - move support is optional for non-Move runs
    MOVE_LIMITATIONS = []
    build_move_graph = None
    parse_move_file = None

SCHEMA = "repo-scan/1"

DEFAULT_EXCLUDE_DIRS = {
    ".git", "node_modules", "artifacts", "cache", "out", "broadcast", "coverage",
    "typechain-types", "dist", "build", "target", ".next", ".nuxt", ".tox",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".venv", "venv",
}

LANG_BY_EXT = {
    ".sol": "solidity", ".vy": "vyper", ".rs": "rust", ".go": "go",
    ".move": "move", ".cairo": "cairo", ".ts": "typescript", ".tsx": "typescript",
    ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".py": "python", ".sh": "shell", ".bash": "shell", ".json": "json",
    ".yaml": "yaml", ".yml": "yaml", ".toml": "toml", ".md": "docs",
    ".txt": "text", ".env": "config",
    # RedStone's non-EVM contract DSLs.
    ".sw": "sway", ".fc": "func", ".func": "func", ".tact": "tact",
    ".daml": "daml",
}

SOL_LAYER_RULES = (
    ("test-harness", ("contracts/testing/", "testing/", "mocks/", "mock/")),
    ("interfaces", ("/interfaces/", "interfaces/")),
    ("libraries", ("/libraries/", "libraries/")),
    ("deployment-scripts", ("/script/", "/scripts/", "script/", "scripts/")),
    ("tests", ("test/", "tests/")),
)


def language_of(rel: str) -> str:
    name = rel.rsplit("/", 1)[-1]
    if name.endswith(".t.sol"):
        return "solidity"
    if name.endswith(".s.sol"):
        return "solidity"
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return LANG_BY_EXT.get(ext, "other")


def refine_language(rel: str, text: str) -> str:
    """Disambiguate source languages that share an extension.

    Radix Scrypto is Rust syntax with blueprint macros; treating it as plain
    Rust loses the method-authorization table that is the security boundary.
    Keep it as its own language so the deep map declares and analyses it.
    """
    lang = language_of(rel)
    if lang == "rust" and (
        "enable_method_auth!" in text
        or "#[blueprint]" in text
        or "ScryptoVmV1Api" in text
        or "prepare_to_globalize" in text
    ):
        return "scrypto"
    return lang


def is_test_path(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return (
        "/test/" in rel or rel.startswith("test/") or rel.startswith("tests/")
        or "/tests/" in rel or name.endswith(".t.sol") or ".test." in name
        or ".spec." in name
    )


def classify_layer(rel: str, kind: str | None, contract_names: list[str]) -> str:
    joined = "/".join(contract_names)
    if is_test_path(rel):
        return "test-harness" if rel.endswith(".sol") or "/testing/" in rel else "tests"
    for layer, needles in SOL_LAYER_RULES:
        if any(n in rel for n in needles):
            if layer == "tests" and not is_test_path(rel):
                continue
            if layer in {"test-harness", "interfaces", "libraries", "deployment-scripts"}:
                return layer
            if layer == "tests":
                return layer
    if kind == "interface":
        return "interfaces"
    if kind == "library":
        return "libraries"
    probes = joined or rel.rsplit("/", 1)[-1]
    low = probes.lower()
    if any(k in low for k in ("parkinglot", "queue", "accounting", "bookkeeping")):
        return "accounting-queues"
    if any(k in low for k in ("config", "registry", "validator", "governance", "admin")):
        return "config-registry"
    if any(k in low for k in ("proxy", "upgradeable", "erc1967", "uups")):
        return "proxy-upgradeability"
    if "strategy" in low or "adapter" in low or "oracle" in low or "feed" in low:
        return "strategy-integration"
    if any(k in low for k in ("token", "erc20", "erc721", "erc1155")):
        return "tokens"
    if "vault" in low:
        return "vault-core"
    if any(k in low for k in ("liquidity", "protocol", "swap", "share")):
        return "liquidity-core"
    if rel.endswith((".md", ".txt")):
        return "docs"
    return "core"


# ---------------------------------------------------------------------------
# Solidity parsing helpers
# ---------------------------------------------------------------------------

def blank_comments_and_strings(text: str) -> str:
    """Blank comments and string contents, preserving offsets and newlines."""
    out = list(text)
    i, n = 0, len(text)
    state = None
    while i < n:
        c = text[i]
        if state is None:
            if c == "/" and i + 1 < n and text[i + 1] == "/":
                out[i] = " "; out[i + 1] = " "; state = "//"; i += 2; continue
            if c == "/" and i + 1 < n and text[i + 1] == "*":
                out[i] = " "; out[i + 1] = " "; state = "/*"; i += 2; continue
            if c in ('"', "'", "`"):
                state = c; out[i] = " "; i += 1; continue
            i += 1; continue
        if state == "//":
            if c == "\n":
                state = None
            else:
                out[i] = " "
            i += 1; continue
        if state == "/*":
            if c == "*" and i + 1 < n and text[i + 1] == "/":
                out[i] = " "; out[i + 1] = " "; state = None; i += 2; continue
            if c != "\n":
                out[i] = " "
            i += 1; continue
        if c == "\\":
            out[i] = " "
            if i + 1 < n and text[i + 1] != "\n":
                out[i + 1] = " "
            i += 2; continue
        if c == state:
            out[i] = " "; state = None; i += 1; continue
        if c != "\n":
            out[i] = " "
        i += 1
    return "".join(out)


def match_pair(code: str, start: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    i = start
    n = len(code)
    while i < n:
        c = code[i]
        if c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def split_top_level(code: str, start: int, end: int):
    """Split a contract body into top-level statements/blocks."""
    items = []
    seg_start = start
    i = start
    depth = 0
    while i < end:
        c = code[i]
        if c in "([{":
            if c == "{":
                if depth == 0:
                    header = code[seg_start:i]
                    close = match_pair(code, i, "{", "}")
                    if close < 0:
                        close = end - 1
                    items.append(("block", header, seg_start, i, close))
                    seg_start = close + 1
                    i = close + 1
                    continue
            depth += 1
        elif c in ")]}":
            depth = max(0, depth - 1)
        elif c == ";" and depth == 0:
            items.append(("stmt", code[seg_start:i], seg_start, i, i))
            seg_start = i + 1
        i += 1
    return items


KEYWORDS_TAIL = {
    "external", "public", "internal", "private", "pure", "view", "payable",
    "virtual", "override", "returns", "function",
}


def _split_top_level(text: str, delimiter: str = ",") -> list[str]:
    parts, start, depth = [], 0, 0
    for idx, char in enumerate(text):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth = max(0, depth - 1)
        elif char == delimiter and depth == 0:
            parts.append(text[start:idx])
            start = idx + 1
    parts.append(text[start:])
    return [part.strip() for part in parts if part.strip()]


def _typed_param(raw: str) -> dict:
    cleaned = re.sub(
        r"\b(indexed|memory|storage|calldata|payable)\b", " ", raw or ""
    ).strip()
    tokens = cleaned.split()
    if not tokens:
        return {"type": "", "name": ""}
    if len(tokens) == 1:
        return {"type": tokens[0], "name": ""}
    name = tokens[-1] if re.fullmatch(r"[A-Za-z_]\w*", tokens[-1]) else ""
    type_tokens = tokens[:-1] if name else tokens
    return {"type": " ".join(type_tokens).strip(), "name": name}


def parse_function_header(header: str):
    h = header.strip()
    kind = name = None
    pstart = -1
    m = re.search(r"\bfunction\s+([A-Za-z_]\w*)\s*\(", h)
    if m:
        kind, name, pstart = "function", m.group(1), h.index("(", m.start())
    else:
        m = re.search(r"\bmodifier\s+([A-Za-z_]\w*)\s*\(", h)
        if m:
            kind, name, pstart = "modifier", m.group(1), h.index("(", m.start())
        elif re.search(r"\bconstructor\s*\(", h):
            kind, name, pstart = "constructor", "constructor", h.index("(", h.index("constructor"))
        elif re.search(r"\breceive\s*\(", h):
            kind, name, pstart = "receive", "receive", h.index("(", h.index("receive"))
        elif re.search(r"\bfallback\s*\(", h):
            kind, name, pstart = "fallback", "fallback", h.index("(", h.index("fallback"))
    if kind is None:
        return None
    pend = match_pair(h, pstart, "(", ")")
    if pend < 0:
        return None
    params_raw = h[pstart + 1:pend]
    tail = h[pend + 1:]
    visibility = "default"
    for v in ("external", "public", "internal", "private"):
        if re.search(r"\b" + v + r"\b", tail):
            visibility = v
            break
    mutability = ""
    for v in ("pure", "view", "payable"):
        if re.search(r"\b" + v + r"\b", tail):
            mutability = v
            break
    returns = ""
    rm = re.search(r"\breturns\s*\(", tail)
    if rm:
        rp = pend + 1 + tail.index("(", rm.start())
        rpe = match_pair(h, rp, "(", ")")
        if rpe > 0:
            returns = h[rp + 1:rpe]
        tail = tail[:rm.start()] + " " + (tail[rpe - (pend + 1) + 1:] if rpe > 0 else "")
    modifiers = []
    for token in re.findall(r"([A-Za-z_]\w*)\s*(\([^)]*\))?", tail):
        word = token[0]
        if word and word not in KEYWORDS_TAIL:
            modifiers.append(word)
    params = [p.strip() for p in params_raw.split(",") if p.strip()]
    return {
        "kind": kind, "name": name, "visibility": visibility, "mutability": mutability,
        "modifiers": modifiers, "params": len(params), "params_raw": params_raw.strip(),
        "params_typed": [_typed_param(p) for p in _split_top_level(params_raw)],
        "returns": returns.strip(),
        "returns_typed": [_typed_param(r) for r in _split_top_level(returns)],
    }


WRITE_RE = re.compile(
    r"\b{name}\b\s*(?:\[[^\]]*\]\s*)?(?:\+\+|--|\+=|-=|\*=|/=|=)(?!=)"
)
PUSH_RE = re.compile(r"\b{name}\s*\.\s*(?:push|pop)\s*\(")
DELETE_RE = re.compile(r"\bdelete\s+{name}\b")
GUARD_HELPER_RE = re.compile(r"^_(?:check|require|validate|ensure|auth|only|nonReentrant|verify|assert)", re.I)


def analyze_body(body: str, state_names: list[str], local_names=()):
    result = {
        "guards": [], "emits": [], "revert_errors": [], "calls": [], "bare_calls": [],
        "locals": [], "writes": [], "reads": [], "try_catch": False, "assembly": False,
    }
    for m in re.finditer(r"\brequire\s*\(", body):
        s = m.end() - 1
        e = match_pair(body, s, "(", ")")
        if e > 0:
            result["guards"].append(re.sub(r"\s+", " ", body[s + 1:e]).strip())
    for m in re.finditer(r"\bif\s*\(", body):
        s = m.end() - 1
        e = match_pair(body, s, "(", ")")
        if e > 0:
            after = body[e + 1:e + 140]
            if re.search(r"\brevert\b", after) or "revert " in after:
                result["guards"].append(re.sub(r"\s+", " ", body[s + 1:e]).strip())
    for m in re.finditer(r"\brevert\s+([A-Za-z_]\w*)\s*\(", body):
        result["revert_errors"].append(m.group(1))
    for m in re.finditer(r"\bemit\s+([A-Za-z_]\w*)\s*\(", body):
        result["emits"].append(m.group(1))
    seen_calls = set()
    for m in re.finditer(r"([A-Za-z_]\w*(?:\([^()]*\))?)\s*\.\s*([A-Za-z_]\w*)\s*\(", body):
        lhs = m.group(1)
        fn = m.group(2)
        key = f"{lhs}.{fn}"
        if key in seen_calls:
            continue
        seen_calls.add(key)
        result["calls"].append({"receiver": lhs, "method": fn})
    seen_locals = set()
    for m in re.finditer(
        r"(?:^|[;{}])\s*([A-Z][A-Za-z0-9_.]*(?:\[\])?)\s+"
        r"(?:(?:memory|storage|calldata)\s+)?([a-z_][A-Za-z0-9_]*)\s*(?:=|;)",
        body,
    ):
        key = (m.group(1), m.group(2))
        if key in seen_locals:
            continue
        seen_locals.add(key)
        result["locals"].append({"type": m.group(1), "name": m.group(2)})
    local_set = {n for n in local_names if n}
    for m in re.finditer(r"\b([A-Za-z_]\w*)\s*\(", body):
        name = m.group(1)
        # Underscore-prefixed helpers are the common internal/inherited call
        # convention. They are resolved against the contract and its bases in
        # build_scan; unresolved candidates are not emitted as edges.
        if (name in local_set or name.startswith("_")) and name not in result["bare_calls"]:
            result["bare_calls"].append(name)
    for name in state_names:
        writes = len(re.findall(WRITE_RE.pattern.format(name=re.escape(name)), body))
        writes += len(re.findall(PUSH_RE.pattern.format(name=re.escape(name)), body))
        writes += len(re.findall(DELETE_RE.pattern.format(name=re.escape(name)), body))
        reads = len(re.findall(r"\b" + re.escape(name) + r"\b", body))
        if writes:
            result["writes"].append({"name": name, "count": writes})
        if reads - writes > 0:
            result["reads"].append({"name": name, "count": reads - writes})
    if re.search(r"\btry\b", body):
        result["try_catch"] = True
    if re.search(r"\bassembly\b", body):
        result["assembly"] = True
    return result


CONTRACT_RE = re.compile(
    r"(?:^|\s)(abstract\s+)?(contract|library|interface)\s+([A-Za-z_]\w*)\s*(?:is\s+([^{]+?))?\s*\{",
    re.MULTILINE,
)


def parse_sol_file(rel: str, text: str):
    """Return a list of contract records for one Solidity file (two-pass)."""
    code = blank_comments_and_strings(text)
    line_starts = [0]
    for ln in text.splitlines():
        line_starts.append(line_starts[-1] + len(ln) + 1)

    def line_of(pos: int) -> int:
        lo, hi = 0, len(line_starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if line_starts[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1

    records = []
    for m in CONTRACT_RE.finditer(code):
        kind = m.group(2)
        name = m.group(3)
        bases = [b.strip().split("(")[0].strip() for b in (m.group(4) or "").split(",") if b.strip()]
        open_brace = code.index("{", m.end() - 1)
        close_brace = match_pair(code, open_brace, "{", "}")
        if close_brace < 0:
            close_brace = len(code) - 1
        record = {
            "name": name, "kind": ("abstract contract" if m.group(1) else kind),
            "file": rel, "line": line_of(m.start()), "bases": bases,
            "functions": [], "modifiers": [], "state_vars": [], "events": [],
            "errors": [], "structs": [], "enums": [], "using": [],
        }
        # pass A: collect declarations and pending bodies in source order
        pending = []
        declarations = []
        for it_kind, seg, seg_start, brace_pos, close_pos in split_top_level(code, open_brace + 1, close_brace):
            s = re.sub(r"\s+", " ", seg).strip()
            if not s:
                continue
            if it_kind == "block":
                fh = parse_function_header(seg)
                if fh:
                    body = code[brace_pos + 1:close_pos] if 0 <= brace_pos < close_pos else ""
                    pending.append((fh, body, seg_start, close_pos))
                    continue
                sm = re.search(r"\bstruct\s+([A-Za-z_]\w*)", seg)
                if sm:
                    record["structs"].append({"name": sm.group(1), "line": line_of(seg_start)})
                    continue
                em = re.search(r"\benum\s+([A-Za-z_]\w*)", seg)
                if em:
                    record["enums"].append({"name": em.group(1), "line": line_of(seg_start)})
                    continue
                continue
            if s.startswith("event "):
                em = re.match(r"event\s+([A-Za-z_]\w*)\s*\(([^)]*)\)", s)
                if em:
                    record["events"].append({"name": em.group(1), "line": line_of(seg_start), "params": em.group(2).strip()})
                continue
            if s.startswith("error "):
                em = re.match(r"error\s+([A-Za-z_]\w*)", s)
                if em:
                    record["errors"].append({"name": em.group(1), "line": line_of(seg_start)})
                continue
            if s.startswith("using "):
                record["using"].append({"line": line_of(seg_start), "using": s})
                continue
            if re.match(r"^(function|constructor|receive|fallback|modifier)\b", s):
                fh = parse_function_header(seg)
                if fh:
                    declarations.append((fh, line_of(seg_start)))
                continue
            sv = re.match(
                r"^(mapping\s*\(.*?\)|(?:[A-Za-z_]\w*(?:\[\])?)(?:\s*\.\s*[A-Za-z_]\w*)?)\s+((?:(?:public|private|internal|constant|immutable|override|transient)\s+)*)([A-Za-z_]\w*)\s*(?:=.*)?$",
                s,
            )
            if sv:
                record["state_vars"].append({
                    "type": sv.group(1), "name": sv.group(3),
                    "visibility": sv.group(2).strip(), "line": line_of(seg_start),
                })
        # pass B: analyze bodies with the complete state list and local call names
        state_names = [v["name"] for v in record["state_vars"]]
        local_names = set()
        for fh, _body, _ss, _cp in pending:
            if fh["kind"] in {"function", "modifier"}:
                local_names.add(fh["name"])
        modifiers_by_name = {}
        for fh, body, seg_start, close_pos in pending:
            analysis = analyze_body(body, state_names, local_names)
            entry = {
                **fh, "line": line_of(seg_start), "end_line": line_of(close_pos),
                "guards": analysis["guards"], "emits": analysis["emits"],
                "revert_errors": analysis["revert_errors"], "calls": analysis["calls"],
                "bare_calls": analysis["bare_calls"], "locals": analysis["locals"],
                "writes": analysis["writes"], "reads": analysis["reads"],
                "try_catch": analysis["try_catch"], "assembly": analysis["assembly"],
            }
            if fh["kind"] == "modifier":
                modifiers_by_name[fh["name"]] = entry
                record["modifiers"].append(entry)
            else:
                record["functions"].append(entry)
        # A modifier often delegates its check to an internal helper:
        # OpenZeppelin's ``onlyOwner`` calls ``_checkOwner``, and ReentrancyGuard's
        # ``nonReentrant`` calls ``_nonReentrantBefore``. Propagate the helper's
        # guards so an inherited modifier is not treated as unguarded.
        functions_by_name = {fn["name"]: fn for fn in record["functions"]}
        for mod in record["modifiers"]:
            if mod.get("guards"):
                continue
            propagated = []
            queue = list(mod.get("bare_calls") or [])
            seen = set()
            while queue and len(seen) < 12:
                callee = queue.pop(0)
                if callee in seen:
                    continue
                seen.add(callee)
                if not GUARD_HELPER_RE.match(callee):
                    continue
                target = functions_by_name.get(callee)
                if not target:
                    continue
                for guard in target.get("guards") or []:
                    if guard not in propagated:
                        propagated.append(guard)
                for nested in target.get("bare_calls") or []:
                    if nested not in seen:
                        queue.append(nested)
            if propagated:
                mod["guards"] = propagated
        for fn in record["functions"]:
            mod_guards = []
            for mod_name in fn.get("modifiers", []):
                mod = modifiers_by_name.get(mod_name)
                if not mod:
                    continue
                for g in mod["guards"]:
                    mod_guards.append({"modifier": mod_name, "condition": g})
            fn["modifier_guards"] = mod_guards
        # Function declarations without a body (interfaces, abstract contracts)
        # still carry a signature and are call-graph targets. They are appended
        # after body analysis so an implementation with the same name wins.
        implemented = {(fn["name"], fn.get("params_raw")) for fn in record["functions"]}
        for fh, decl_line in declarations:
            if fh["kind"] == "modifier":
                if any(mod["name"] == fh["name"] for mod in record["modifiers"]):
                    continue
                record["modifiers"].append({
                    **fh, "line": decl_line, "end_line": decl_line,
                    "guards": [], "emits": [], "revert_errors": [], "calls": [],
                    "bare_calls": [], "locals": [], "writes": [], "reads": [],
                    "try_catch": False, "assembly": False, "declaration": True,
                })
                continue
            declaration_key = (fh["name"], fh.get("params_raw"))
            if declaration_key in implemented:
                continue
            implemented.add(declaration_key)
            record["functions"].append({
                **fh, "line": decl_line, "end_line": decl_line,
                "guards": [], "emits": [], "revert_errors": [], "calls": [],
                "bare_calls": [], "locals": [], "writes": [], "reads": [],
                "try_catch": False, "assembly": False, "declaration": True,
            })
        records.append(record)
    return records


IMPORT_RE = re.compile(r'\bimport\s+(?:\{[^}]*\}\s+from\s+)?["\']([^"\']+)["\']')


# The languages the scanner parses into functions, flows, call edges, invariant
# candidates and events. A file of any other source language is inventoried and
# layered, but the map does not describe it.
DEEP_PARSED_LANGUAGES = ("solidity", "move")

# The source languages the scanner recognises. A target that holds files of one
# of them gets a map only when that language is parsed deeply.
SOURCE_LANGUAGES = (
    "solidity",
    "move",
    "rust",
    "go",
    "cairo",
    "vyper",
    "typescript",
    "javascript",
    "python",
)


def unparsed_language_limitations(files):
    """One limitation per source language the scanner could not parse.

    The map of a target that holds Rust or Go files does not describe those
    files, and the run has to say so before it can claim it covered the target.
    """
    counts = Counter(f["language"] for f in files.values())
    out = []
    for language in sorted(SOURCE_LANGUAGES):
        count = counts.get(language, 0)
        if not count or language in DEEP_PARSED_LANGUAGES:
            continue
        out.append(
            f"The {count} {language} files of this target are inventoried and layered, but they are not parsed into "
            f"functions, flows, call edges, invariant candidates or events; the machine map does not describe them."
        )
    return out


def build_scan(source: Path, include_vendor: bool, max_flows: int):
    files = {}
    layers = Counter()
    dirs = defaultdict(lambda: Counter())
    sol_records = []
    move_records = []
    parse_warnings = []
    vendor_imports = set()
    imports = []
    total_bytes = 0

    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(source).as_posix()
        parts = rel.split("/")
        if any(part in DEFAULT_EXCLUDE_DIRS for part in parts[:-1]):
            continue
        try:
            raw = path.read_bytes()
        except OSError as exc:
            parse_warnings.append(f"unreadable: {rel}: {exc}")
            continue
        total_bytes += len(raw)
        lang = language_of(rel)
        sha = hashlib.sha256(raw).hexdigest()
        entry = {"language": lang, "bytes": len(raw), "sha256": sha}
        is_vendor = parts[0] in {"lib", "vendor"}
        if is_vendor and not include_vendor:
            entry["layer"] = "vendor"
            files[rel] = entry
            layers["vendor"] += 1
            dirs["/".join(parts[:-1]) or "."]["vendor"] += 1
            continue
        contract_names = []
        if lang == "solidity":
            text = raw.decode("utf-8", errors="replace")
            try:
                records = parse_sol_file(rel, text)
            except Exception as exc:  # noqa: BLE001
                records = []
                parse_warnings.append(f"solidity parse failed: {rel}: {exc}")
            for rec in records:
                contract_names.append(rec["name"])
                sol_records.append(rec)
            if not records:
                parse_warnings.append(f"solidity file with no contract declaration parsed: {rel}")
            for im in IMPORT_RE.finditer(text):
                target = im.group(1)
                if target.startswith(".") or target.startswith("contracts"):
                    imports.append({"from": rel, "to": target})
                else:
                    vendor_imports.add(target)
                    imports.append({"from": rel, "to": target, "vendor": True})
            entry["contracts"] = [r["name"] for r in records]
        elif lang == "move" and parse_move_file is not None:
            text = raw.decode("utf-8", errors="replace")
            try:
                mrecs = parse_move_file(rel, text)
            except Exception as exc:  # noqa: BLE001
                mrecs = []
                parse_warnings.append(f"move parse failed: {rel}: {exc}")
            for rec in mrecs:
                rec["layer"] = classify_layer(rel, "module", [rec["module"]])
                contract_names.append(rec["name"])
                move_records.append(rec)
            if not mrecs:
                parse_warnings.append(f"move file with no module declaration parsed: {rel}")
            for rec in mrecs:
                for use in rec["uses"]:
                    imports.append({"from": rel, "to": use["path"]})
            entry["contracts"] = [r["name"] for r in mrecs]
        entry["layer"] = classify_layer(rel, None, contract_names)
        files[rel] = entry
        layers[entry["layer"]] += 1
        dir_key = "/".join(parts[:-1]) or "."
        dirs[dir_key][entry["layer"]] += 1

    contracts_by_name = {}
    contract_candidates = defaultdict(list)
    functions_by_name = defaultdict(list)
    events_by_name = defaultdict(list)
    for rec in sol_records:
        rec["layer"] = classify_layer(rec["file"], rec["kind"], [rec["name"]])
        contract_candidates[rec["name"]].append(rec)
        contracts_by_name.setdefault(rec["name"], rec)
        for idx, fn in enumerate(rec["functions"]):
            fn["contract"] = rec["name"]
            fn["layer"] = rec["layer"]
            fn["file"] = rec["file"]
            functions_by_name[fn["name"]].append(fn)
        for ev in rec["events"]:
            ev["contract"] = rec["name"]
            ev["file"] = rec["file"]
            events_by_name[ev["name"]].append(ev)

    # inheritance graph
    inheritance = []
    for rec in sol_records:
        for base in rec["bases"]:
            target = contracts_by_name.get(base)
            inheritance.append({
                "child": rec["name"], "base": base,
                "resolved": target["file"] if target else None,
            })

    # call graph resolution
    base_cache = {}

    def bases_of(rec, seen=None):
        key = (rec["name"], rec["file"])
        if key in base_cache:
            return base_cache[key]
        seen = set(seen or ())
        if key in seen:
            return []
        seen.add(key)
        out = []
        for base in rec.get("bases") or []:
            candidates = contract_candidates.get(base) or []
            same_file = [c for c in candidates if c["file"] == rec["file"]]
            chosen = same_file[0] if same_file else (candidates[0] if candidates else None)
            if not chosen or chosen is rec or chosen in out:
                continue
            out.append(chosen)
            for item in bases_of(chosen, seen):
                if item not in out:
                    out.append(item)
        base_cache[key] = out
        return out

    def function_targets(rec, method):
        targets = []
        for candidate in [rec, *bases_of(rec)]:
            for candidate_fn in candidate.get("functions") or []:
                if candidate_fn.get("name") == method:
                    targets.append((candidate, candidate_fn))
        return targets

    def contract_for_type(type_name, caller_file):
        raw = str(type_name or "").split("[")[0].strip()
        if not raw:
            return None, "empty_type"
        if raw[0].islower():
            return None, "non_contract_type"
        candidates = contract_candidates.get(raw) or []
        if not candidates:
            return None, "unknown_type"
        same_file = [c for c in candidates if c["file"] == caller_file]
        if len(same_file) == 1:
            return same_file[0], None
        if len(candidates) == 1:
            return candidates[0], None
        # Vendor trees often carry several copies of the same interface. Prefer
        # the shallowest path, then the first lexical path, and mark the choice
        # so a consumer can distinguish it from a unique resolution.
        chosen = sorted(candidates, key=lambda c: (c["file"].count("/"), c["file"]))[0]
        return chosen, "ambiguous_type"

    def receiver_types(rec, fn):
        names = {}
        for candidate in [*reversed(bases_of(rec)), rec]:
            for var in candidate.get("state_vars") or []:
                names[var["name"]] = str(var.get("type") or "").split("[")[0].strip()
        for param in fn.get("params_typed") or []:
            if param.get("name"):
                names[param["name"]] = str(param.get("type") or "").split("[")[0].strip()
        for local in fn.get("locals") or []:
            names[local["name"]] = str(local.get("type") or "").split("[")[0].strip()
        return names

    def cast_type(receiver):
        match = re.match(r"^([A-Za-z_]\w*)\s*\(", receiver or "")
        return match.group(1) if match else None

    inherited_modifier_guards = 0
    for rec in sol_records:
        own_modifiers = {mod["name"] for mod in rec.get("modifiers") or []}
        base_modifiers = {}
        for base in bases_of(rec):
            for mod in base.get("modifiers") or []:
                mod.setdefault("file", base.get("file"))
                base_modifiers.setdefault(mod["name"], mod)
        for fn in rec["functions"]:
            for mod_name in fn.get("modifiers") or []:
                if mod_name in own_modifiers:
                    continue
                base_mod = base_modifiers.get(mod_name)
                if not base_mod:
                    continue
                existing = {
                    (item.get("modifier"), item.get("condition"))
                    for item in fn.get("modifier_guards") or []
                }
                for condition in base_mod.get("guards") or []:
                    if (mod_name, condition) in existing:
                        continue
                    fn.setdefault("modifier_guards", []).append({
                        "modifier": mod_name,
                        "condition": condition,
                        "inherited_from": base_mod.get("file"),
                    })
                    inherited_modifier_guards += 1

    call_edges = []
    seen_edges = set()

    def add_edge(rec, fn, receiver, method, target, kind, reason=None, ambiguity=None):
        target_contract, target_fn = target if target else (None, None)
        key = (
            rec["file"], fn["name"], fn["line"], receiver, method,
            target_contract.get("name") if target_contract else None,
            target_fn.get("name") if target_fn else None, kind,
        )
        if key in seen_edges:
            return
        seen_edges.add(key)
        call_edges.append({
            "from_contract": rec["name"], "from_function": fn["name"],
            "from_file": rec["file"], "from_line": fn["line"], "from_layer": rec["layer"],
            "receiver": receiver, "method": method,
            "resolved": ({
                "kind": kind,
                "contract": target_contract["name"],
                "file": target_contract["file"],
                "layer": target_contract.get("layer"),
                "method": target_fn["name"],
                "ambiguity": ambiguity,
            } if target_contract and target_fn else None),
            "reason": reason,
        })

    for rec in sol_records:
        for fn in rec["functions"]:
            rtypes = receiver_types(rec, fn)
            for call in fn["calls"]:
                recv, method = call["receiver"], call["method"]
                target, kind, reason, ambiguity = None, None, None, None
                if recv in {"this", rec["name"]}:
                    targets = [t for t in function_targets(rec, method)]
                    if targets:
                        target, kind = targets[0], "internal"
                elif recv == "super":
                    targets = [t for t in function_targets(rec, method) if t[0] is not rec]
                    if targets:
                        target, kind = targets[0], "inherited"
                else:
                    declared = cast_type(recv) or rtypes.get(recv)
                    direct_name = bool(declared and declared in contract_candidates)
                    if not declared and recv in contract_candidates:
                        declared = recv
                        direct_name = True
                    if declared:
                        target_contract, type_reason = contract_for_type(declared, rec["file"])
                        if target_contract:
                            targets = function_targets(target_contract, method)
                            if targets:
                                target = targets[0]
                                kind = "external" if direct_name else "typed"
                                ambiguity = type_reason
                            else:
                                reason = "no_target_method"
                        else:
                            reason = type_reason
                    elif recv in {"msg", "tx", "address", "payable", "abi", "console", "vm", "string", "bytes"} or recv.startswith("address(") or recv.startswith("payable("):
                        reason = "non_contract_receiver"
                if target is None and not reason:
                    targets = function_targets(rec, method)
                    if targets and (not recv or recv in {"self", "this", rec["name"]}):
                        target, kind = targets[0], "internal"
                if target is None and not reason:
                    hits = [
                        (contracts_by_name[f2["contract"]], f2)
                        for f2 in functions_by_name.get(method, [])
                        if f2["contract"] != rec["name"]
                    ]
                    if len(hits) == 1:
                        target, kind = hits[0], "resolved-name"
                    elif len(hits) > 1:
                        reason = "ambiguous_name"
                    else:
                        reason = "unknown_receiver"
                add_edge(rec, fn, recv, method, target, kind or "unresolved", reason, ambiguity)
            for bname in fn.get("bare_calls", []):
                targets = function_targets(rec, bname)
                if targets:
                    add_edge(rec, fn, "self", bname, targets[0], "internal")
                else:
                    add_edge(rec, fn, "self", bname, None, "unresolved", "no_internal_target")

    # flows
    flows = []
    for rec in sol_records:
        if rec["kind"] == "interface":
            continue
        for fn in rec["functions"]:
            if fn["visibility"] not in {"external", "public"}:
                continue
            steps = [{"ref": f"{rec['file']}:{fn['line']}", "operation": f"{rec['name']}.{fn['name']} entrypoint ({fn['visibility']}{', ' + fn['mutability'] if fn['mutability'] else ''})"}]
            for g in fn["guards"][:6]:
                steps.append({"ref": f"{rec['file']}:{fn['line']}", "operation": f"guard: {g[:160]}"})
            for mg in fn.get("modifier_guards", [])[:6]:
                steps.append({"ref": f"{rec['file']}:{fn['line']}", "operation": f"modifier guard [{mg['modifier']}]: {mg['condition'][:140]}"})
            for w in fn["writes"][:8]:
                steps.append({"ref": f"{rec['file']}:{fn['line']}", "operation": f"state write: {w['name']}"})
            for e in fn["emits"][:6]:
                steps.append({"ref": f"{rec['file']}:{fn['line']}", "operation": f"emit {e}"})
            callees = [c for c in call_edges if c["from_contract"] == rec["name"] and c["from_function"] == fn["name"]]
            for ca in callees[:10]:
                if ca["resolved"]:
                    r = ca["resolved"]
                    steps.append({"ref": (r.get("file") or rec["file"]), "operation": f"{'call' if r['kind'] != 'internal' else 'internal call'} {r['contract']}.{r['method']}"})
                else:
                    steps.append({"ref": rec["file"], "operation": f"external/unresolved call {ca['receiver']}.{ca['method']}"})
            flows.append({
                "id": f"flow-{rec['name']}-{fn['name']}",
                "name": f"{rec['name']}.{fn['name']}",
                "contract": rec["name"], "layer": rec["layer"],
                "entrypoint": f"{rec['file']}:{fn['line']}",
                "mutability": fn["mutability"], "visibility": fn["visibility"],
                "call_dependencies": sorted({(c["resolved"] or {}).get("contract", c["receiver"]) for c in callees}),
                "steps": steps,
            })
            if len(flows) >= max_flows:
                break
        if len(flows) >= max_flows:
            break
    flow_truncated = len(flows) >= max_flows

    # invariant candidates
    invariants = []
    for rec in sol_records:
        state_names = [v["name"] for v in rec["state_vars"]]
        for fn in rec["functions"]:
            for g in fn["guards"]:
                touched = [n for n in state_names if re.search(r"\b" + re.escape(n) + r"\b", g)]
                if touched and re.search(r"(<=|>=|<|>|==|!=)", g):
                    invariants.append({
                        "id": f"inv-{rec['name']}-{fn['name']}-{len(invariants)}",
                        "kind": "guard-inequality", "contract": rec["name"], "function": fn["name"],
                        "statement": g[:200], "refs": [f"{rec['file']}:{fn['line']}"] , "state": touched,
                    })
    # name-driven accounting relations
    for rec in sol_records:
        names = {v["name"] for v in rec["state_vars"]}
        writers = defaultdict(list)
        for fn in rec["functions"]:
            for w in fn["writes"]:
                writers[w["name"]].append(f"{rec['file']}:{fn['line']}")
        pairs = [
            ({"totalAssets"}, {"totalSupply", "totalShares", "totalDeposits"}, "assets-back shares/liability invariant"),
            ({"claimable", "pending"}, {"escrow", "holdback", "locked", "reserved"}, "escrowed-liability backing invariant"),
            ({"totalShares"}, {"totalAssets"}, "share-to-asset solvency invariant"),
        ]
        for left, right, label in pairs:
            hit_l = names & left
            hit_r = names & right
            if hit_l and hit_r:
                refs = []
                for n in hit_l | hit_r:
                    refs.extend(writers.get(n, [])[:2])
                invariants.append({
                    "id": f"inv-{rec['name']}-acct-{len(invariants)}", "kind": "accounting-relation",
                    "contract": rec["name"], "function": None,
                    "statement": f"{sorted(hit_l)} must remain consistent with {sorted(hit_r)} ({label})",
                    "refs": sorted(set(refs))[:6], "state": sorted(hit_l | hit_r),
                })

    # Move front end: modules, capabilities, entry points, flows, math/oracle sites
    move = None
    if move_records and build_move_graph is not None:
        move = build_move_graph(move_records, max_flows=max_flows)
        for name, rec in move["contracts"].items():
            rec.setdefault("language", "move")
            contracts_by_name[name] = rec
            for fn in rec["functions"]:
                fn["contract"] = name
                fn["layer"] = rec["layer"]
                fn["file"] = rec["file"]
                fn.setdefault("language", "move")
                functions_by_name[fn["name"]].append(fn)
            for ev in rec["events"]:
                ev["contract"] = name
                ev["file"] = rec["file"]
                events_by_name[ev["name"]].append(ev)
        # Move edges are produced by build_move_graph without the file/line
        # columns the shared call-edge shape uses. Attach them here so a
        # consumer can bind every edge to a function node without guessing.
        for edge in move["call_edges"]:
            src = move["contracts"].get(edge.get("from_contract")) or {}
            if not edge.get("from_file"):
                edge["from_file"] = src.get("file")
            if not edge.get("from_layer"):
                edge["from_layer"] = src.get("layer")
            if not edge.get("from_line"):
                edge["from_line"] = next(
                    (fn.get("line") for fn in src.get("functions") or []
                     if fn.get("name") == edge.get("from_function")),
                    None,
                )
            edge.setdefault("language", "move")
        call_edges.extend(move["call_edges"])
        flows.extend(move["flows"])
        invariants.extend(move["invariants"])
        move_event_sites = sum(len(v) for v in move["events"].values())

    # coverage
    func_total = sum(len(r["functions"]) for r in sol_records)
    move_func_total = move["functions"] if move else 0
    move_entry_total = move["entry_functions"] if move else 0
    func_ext = sum(1 for r in sol_records for f in r["functions"] if f["visibility"] in {"external", "public"})
    state_total = sum(len(r["state_vars"]) for r in sol_records)
    event_total = sum(len(r["events"]) for r in sol_records)
    assembly_files = sorted({r["file"] for r in sol_records if any(f["assembly"] for f in r["functions"])})
    try_files = sorted({r["file"] for r in sol_records if any(f["try_catch"] for f in r["functions"])})

    scan = {
        "schema": SCHEMA,
        "source_root": str(source.resolve()),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "commit": git_head(source),
        "totals": {
            "files": len(files), "bytes": total_bytes,
            "by_language": dict(Counter(f["language"] for f in files.values())),
            "contracts": sum(1 for r in sol_records if r["kind"] in {"contract", "abstract contract"}) + (move["modules"] if move else 0),
            "libraries": sum(1 for r in sol_records if r["kind"] == "library"),
            "interfaces": sum(1 for r in sol_records if r["kind"] == "interface"),
            "functions": func_total + move_func_total, "external_functions": func_ext + move_entry_total,
            "state_vars": state_total + (move["state_vars"] if move else 0), "events": event_total + (move_event_sites if move else 0),
            "flows": len(flows), "invariant_candidates": len(invariants),
            "modules": move["modules"] if move else 0,
            "entry_functions": move_entry_total,
            "function_declarations": sum(1 for r in sol_records for f in r["functions"] if f.get("declaration")),
            "call_edges": len(call_edges),
            "resolved_edges": sum(1 for e in call_edges if e.get("resolved")),
            "unresolved_edges": sum(1 for e in call_edges if not e.get("resolved")),
            "inherited_modifier_guards": inherited_modifier_guards,
        },
        "layers": dict(layers.most_common()),
        "directories": {d: {"files": sum(c.values()), "layers": dict(c)} for d, c in sorted(dirs.items())},
        "files": files,
        "contracts": {**{r["name"]: r for r in sol_records}, **((move or {}).get("contracts") or {})},
        "contract_records": sol_records,
        "move_records": list((move or {}).get("contracts", {}).values()),
        "contract_index": {f"{r['name']}@{r['file']}": r for r in sol_records},
        "imports": imports,
        "vendor_imports": sorted(vendor_imports),
        "inheritance": inheritance,
        "call_edges": call_edges,
        "flows": flows,
        "events": {name: [{"contract": e["contract"], "file": e["file"], "line": e["line"]} for e in evs] for name, evs in sorted(events_by_name.items())},
        "invariant_candidates": invariants,
        "move": {
            "entry_points": move["entry_points"] if move else [],
            "capabilities": move["capabilities"] if move else {},
            "math_sites": move["math_sites"] if move else [],
            "oracle_sites": move["oracle_sites"] if move else [],
            "friend_declarations": move["friend_declarations"] if move else 0,
        },
        "coverage": {
            "files_scanned": len(files),
            "solidity_files": sum(1 for f in files.values() if f["language"] == "solidity"),
            "move_files": sum(1 for f in files.values() if f["language"] == "move"),
            "move_modules": move["modules"] if move else 0,
            "move_entry_functions": move_entry_total,
            "files_with_assembly": assembly_files,
            "files_with_try_catch": try_files,
            "flow_truncated": flow_truncated,
            "call_edges_total": len(call_edges),
            "call_edges_resolved": sum(1 for e in call_edges if e.get("resolved")),
            "call_edges_unresolved": sum(1 for e in call_edges if not e.get("resolved")),
            "call_edge_kinds": dict(Counter((e.get("resolved") or {}).get("kind") or "unresolved" for e in call_edges)),
            "unresolved_reasons": dict(Counter(e.get("reason") or "unresolved" for e in call_edges if not e.get("resolved"))),
            "parse_warnings": parse_warnings[:200],
            "parse_warning_count": len(parse_warnings),
        },
        "limitations": [
            "Regex/brace-based Solidity parsing: constructs generated by macros or non-standard syntax may be missed; assembly internals are not parsed.",
            *unparsed_language_limitations(files),
            "Inheritance linearization and storage slots are approximate (declaration order per contract, bases recorded but not C3-resolved).",
            "Call edges are name-resolved heuristics: dynamic dispatch, interface-typed variables and delegatecall targets may be unresolved.",
            "Vendor imports (lib/, node_modules) are inventoried as external dependencies and not deep-parsed unless --include-vendor is used.",
            "Flows are per-entrypoint summaries capped by --max-flows; truncated flags are recorded in coverage.",
        ] + list(MOVE_LIMITATIONS),
    }
    body = json.dumps(scan, sort_keys=True, separators=(",", ":")).encode()
    scan["sha256"] = hashlib.sha256(body).hexdigest()
    return scan


def git_head(source: Path):
    try:
        out = subprocess.run(
            ["git", "-C", str(source), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=20, check=False,
        )
        return out.stdout.strip() or None
    except Exception:  # noqa: BLE001
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Direct source-level repository scanner")
    ap.add_argument("--source", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--include-vendor", action="store_true")
    ap.add_argument("--max-flows", type=int, default=2000)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    source = Path(args.source)
    if not source.is_dir():
        print(f"error: source not a directory: {source}", file=sys.stderr)
        return 2
    scan = build_scan(source, args.include_vendor, args.max_flows)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(scan, indent=1, sort_keys=True))
    if not args.quiet:
        t = scan["totals"]
        print(f"repo_scan {SCHEMA} -> {out}")
        print(f"  files={t['files']} bytes={t['bytes']} languages={t['by_language']}")
        print(f"  contracts={t['contracts']} libraries={t['libraries']} interfaces={t['interfaces']}")
        print(f"  functions={t['functions']} external/public={t['external_functions']} state_vars={t['state_vars']} events={t['events']}")
        print(f"  flows={t['flows']} invariant_candidates={t['invariant_candidates']} warnings={scan['coverage']['parse_warning_count']}")
        print(f"  layers={scan['layers']}")
        print(f"  sha256={scan['sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
