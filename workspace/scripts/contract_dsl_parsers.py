#!/usr/bin/env python3
"""contract_dsl_parsers.py - bounded parsers for contract DSLs used by RedStone.

The deep map already parses Solidity, Move, Rust and Go.  This module adds the
contract languages that were previously only inventoried: Scrypto (Radix),
Sway (Fuel), Cairo (Starknet), FunC/Tact (TON), and Daml (Canton).

These are deliberately bounded, deterministic source parsers.  They extract the
facts the audit needs -- entry points, visibility, authorization checks,
invariants, storage writes, events and external calls -- and state their limits
instead of pretending to be a compiler.  The output shape matches
``lang_parsers.parse_rust_file`` so ``deepmap.py`` can ingest it unchanged.
"""

from __future__ import annotations

import re

__all__ = [
    "DSL_LANGUAGES",
    "DSL_LIMITATIONS",
    "parse_dsl_file",
]

DSL_LANGUAGES = ("scrypto", "sway", "cairo", "func", "tact", "daml", "typescript", "javascript")

DSL_LIMITATIONS = {
    "scrypto": [
        "Scrypto parsing is a bounded source pass: blueprint macros are not expanded, and component/global calls are not resolved to their target package.",
        "Method authorization is read from `enable_method_auth!`; checks performed indirectly inside callees are not inlined.",
        "Resource movements are inferred from method names (`take`, `put`, `mint`, `burn`, `withdraw`, `deposit`); integer/resource semantics are not modelled.",
    ],
    "sway": [
        "Sway parsing is a bounded source pass: ABI declarations and implementation blocks are merged by function name; generic dispatch is not resolved.",
        "Storage access is read from `storage.<field>` expressions; reads/writes hidden in helper libraries are attributed to the immediate callee only.",
        "Asset movements are inferred from `transfer`, `mint`, `burn`, `msg_amount` and `asset_id`; the Fuel VM's asset semantics are not modelled.",
    ],
    "cairo": [
        "Cairo parsing is a bounded source pass: Starknet component/interface dispatch and generic impl resolution are not expanded.",
        "External entry points are recognised from `#[external(v0)]`, `#[abi(embed_v0)]` and `#[constructor]`; indirect entry points are attributed to the immediate callee only.",
        "Storage writes are read from `self.<field>.write(...)` / `self.<field> = ...`; syscall-level effects are not modelled.",
    ],
    "func": [
        "FunC parsing is a bounded source pass: cell/slice layout and TVM opcode semantics are not modelled.",
        "Entry points are recognised from `recv_internal`, `recv_external` and `get_*` methods; asynchronous message flows are not resolved.",
        "Authorization is inferred from `sender_address` / stored-owner comparisons; checks hidden in helper functions are not inlined.",
    ],
    "tact": [
        "Tact parsing is a bounded source pass: message opcodes and bounced-message semantics are not resolved.",
        "Entry points are recognised from `receive`, `external`, `bounced` and `get fun`; trait/interface dispatch is not expanded.",
        "Asset movements are inferred from `send(SendParameters{...})`; the TON message graph is not resolved.",
    ],
    "daml": [
        "Daml parsing is a bounded source pass: templates and choices are inventoried, but `do` blocks are not fully evaluated.",
        "Authorization is read from `signatory` and `controller` declarations; authority delegated through `exercise` is not inlined.",
        "Contract keys, divulgence and ledger privacy semantics are not modelled.",
    ],
    "typescript": [
        "TypeScript/JavaScript is off-chain relayer/client code; functions and security-sensitive call sites are inventoried, but no EVM execution is modelled.",
        "Dynamic dispatch, closures passed as values, and dependency-injected clients are not resolved.",
    ],
    "javascript": [
        "TypeScript/JavaScript is off-chain relayer/client code; functions and security-sensitive call sites are inventoried, but no EVM execution is modelled.",
        "Dynamic dispatch, closures passed as values, and dependency-injected clients are not resolved.",
    ],
}


# ---------------------------------------------------------------------------
# Lexical helpers
# ---------------------------------------------------------------------------

def _strip_like(text: str, line_markers=("//",), block=("/*", "*/"), strings=('"', "'")) -> str:
    """Blank comments and string bodies while preserving offsets/newlines."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        matched = False
        for lm in line_markers:
            if text.startswith(lm, i):
                j = text.find("\n", i)
                j = n if j < 0 else j
                for k in range(i, j):
                    out[k] = " "
                i = j
                matched = True
                break
        if matched:
            continue
        if block and text.startswith(block[0], i):
            j = text.find(block[1], i + len(block[0]))
            j = n if j < 0 else j + len(block[1])
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
            continue
        if text[i] in strings:
            quote = text[i]
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == quote:
                    j += 1
                    break
                j += 1
            for k in range(i + 1, min(j, n)):
                if out[k] != "\n":
                    out[k] = " "
            i = j
            continue
        i += 1
    return "".join(out)


def _match(code: str, open_idx: int, open_ch: str, close_ch: str) -> int:
    if open_idx < 0 or open_idx >= len(code) or code[open_idx] != open_ch:
        return -1
    depth = 0
    for i in range(open_idx, len(code)):
        if code[i] == open_ch:
            depth += 1
        elif code[i] == close_ch:
            depth -= 1
            if depth == 0:
                return i
    return -1


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, max(0, pos)) + 1


def _clean(value: str, limit: int = 260) -> str:
    return re.sub(r"\s+", " ", value or "").strip()[:limit]


# ---------------------------------------------------------------------------
# Language specifications
# ---------------------------------------------------------------------------

# The function pattern captures an optional attribute block, a visibility
# marker where the language has one, the name, and the opening parenthesis.
FN_PATTERNS = {
    "scrypto": re.compile(
        r"(?P<attrs>(?:#\[[^\]]*\]\s*)*)(?P<vis>pub\s+)?fn\s+(?P<name>[A-Za-z_]\w*)"
        r"(?:\s*<[^<>()]*>)?\s*\(",
        re.MULTILINE,
    ),
    "sway": re.compile(
        r"(?P<attrs>(?:#\[[^\]]*\]\s*)*)(?P<vis>pub\s+)?fn\s+(?P<name>[A-Za-z_]\w*)"
        r"(?:\s*<[^<>()]*>)?\s*\(",
        re.MULTILINE,
    ),
    "cairo": re.compile(
        r"(?P<attrs>(?:#\[[^\]]*\]\s*)*)(?P<vis>pub\s+)?fn\s+(?P<name>[A-Za-z_]\w*)"
        r"(?:\s*<[^<>()]*>)?\s*\(",
        re.MULTILINE,
    ),
    "func": re.compile(
        r"^(?P<attrs>\s*)(?P<ret>\([^)]*\)|[A-Za-z_][\w:<>?, ]*)\s+"
        r"(?P<name>recv_internal|recv_external|get_[A-Za-z_]\w*|[A-Za-z_]\w*)\s*\(",
        re.MULTILINE,
    ),
    "tact": re.compile(
        r"(?P<attrs>(?:@[^\n]+\s*)*)(?:(?P<kind>receive|external|bounced|get\s+fun|fun)\s*)"
        r"(?:\([^)]*\)\s*)?(?P<name>[A-Za-z_]\w*)?\s*\(",
        re.MULTILINE,
    ),
}

# Keywords that look like calls but are not external interactions.
_CALL_STOP = {
    "if", "for", "while", "match", "return", "let", "const", "assert", "require",
    "assert_eq", "assert_ne", "panic", "format", "print", "emit", "event", "vec",
    "some", "none", "ok", "err", "unwrap", "expect", "new", "from", "into",
    "self", "super", "crate", "std", "core", "alloc", "module", "use",
}

_CALL_PATTERN = re.compile(
    r"\b(?P<recv>[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\s*(?:::|\.)\s*"
    r"(?P<meth>[A-Za-z_]\w*)\s*(?:<[^;(){}]*>)?\s*\("
)
_METHOD_ONLY_PATTERN = re.compile(
    r"\.\s*(?P<meth>transfer|transfer_from|mint|burn|withdraw|deposit|take|put|"
    r"send|call|invoke|create|exercise|fetch|archive|split|join)\s*\("
)
_EVENT_PATTERNS = [
    re.compile(r"\bemit\s*\(\s*(?:[A-Za-z_]\w*::)*\s*(?P<name>[A-Za-z_]\w*)"),
    re.compile(r"\bevent::emit\s*\(\s*(?P<name>[A-Za-z_]\w*)"),
    re.compile(r"\bemit\s+(?P<name>[A-Za-z_]\w*)\s*(?:\{|<|\()"),
]
_GUARD_PATTERNS = [
    re.compile(r"\b(?:require|ensure|verify)\s*!\s*\(\s*(?P<cond>[^;]{0,300})"),
    re.compile(r"\b(?:require|ensure|verify)\s*\(\s*(?P<cond>[^;]{0,300})"),
    re.compile(r"\bassert_eq\s*!\s*\(\s*(?P<cond>[^;]{0,300})"),
    re.compile(r"\bassert_ne\s*!\s*\(\s*(?P<cond>[^;]{0,300})"),
    re.compile(r"\bassert\s*!\s*\(\s*(?P<cond>[^;]{0,300})"),
    re.compile(r"\bassert\s*\(\s*(?P<cond>[^;]{0,300})"),
    re.compile(r"\bthrow_unless\s*\(\s*(?P<cond>[^;,)]{0,300})"),
    re.compile(r"\bthrow_if\s*\(\s*(?P<cond>[^;,)]{0,300})"),
    re.compile(r"\b(?:require|assert)\s*\((?:[^,]+,\s*)?(?P<cond>[^;,)]{0,300})"),
    re.compile(r"\b(?:check_timestamp|verify_timestamp|check_last_update_block_timestamp)\s*\((?P<cond>[^;]{0,240})"),
]
_AUTH_PATTERNS = [
    re.compile(r"(?P<a>(?:\.\s*)?require_auth(?:_for_args)?\s*\([^)]*\))"),
    re.compile(r"(?P<a>msg_sender\s*\([^)]*\)\s*(?:\.\s*unwrap\s*\(\s*\))?\s*(?:==|!=)[^;\n]{0,160})"),
    re.compile(r"(?P<a>get_caller_address\s*\([^)]*\)\s*(?:==|!=)[^;\n]{0,160})"),
    re.compile(r"(?P<a>sender_address\s*(?:==|!=)[^;\n]{0,160})"),
    re.compile(r"(?P<a>\b(?:only_owner|onlyOwner|only_role|has_role|is_owner|is_governor|auth)\s*\([^;\n]{0,160})"),
    re.compile(r"(?P<a>\bcheck_updater\s*\([^)]*\))"),
    re.compile(r"(?P<a>restrict_to\s*:\s*\[[^\]]*\])"),
    re.compile(r"(?P<a>controller\s+[^\n]{0,180})"),
    re.compile(r"(?P<a>signatory\s+[^\n]{0,180})"),
]
_WRITE_PATTERNS = [
    re.compile(r"\b(?:self|storage|state)\.(?P<field>[A-Za-z_]\w*)\s*=\s*(?!=)"),
    re.compile(r"\b(?:self|storage|state)\.(?P<field>[A-Za-z_]\w*)\.write\s*\("),
    re.compile(r"\bstore_data\s*\("),
    re.compile(r"\bstorage\.[A-Za-z_]\w*\.(?:write|set|put)\s*\("),
]

TOKEN_METHODS = {
    "transfer", "transfer_from", "transfer_checked", "mint", "mint_to", "burn",
    "burn_from", "withdraw", "deposit", "take", "put", "send", "call", "invoke",
    "invoke_signed", "create", "exercise", "fetch", "archive", "split", "join",
}

EXTERNAL_MODULES = {
    "token", "token_2022", "associated_token", "system_program", "spl_token",
    "anchor_spl", "solana_program", "env", "runtime", "self.env", "msg",
    "call_contract_syscall", "send_raw_message", "system", "clock",
}


# ---------------------------------------------------------------------------
# Scrypto authorization table
# ---------------------------------------------------------------------------

_SCRYPTO_METHOD = re.compile(
    r"(?P<name>[A-Za-z_]\w*)\s*=>\s*"
    r"(?:(?P<public>PUBLIC)|restrict_to\s*:\s*\[(?P<roles>[^\]]*)\])",
    re.S,
)


def _scrypto_auth_map(code: str) -> dict[str, str]:
    """Read `enable_method_auth!` with brace matching, not a non-greedy regex."""
    mapping: dict[str, str] = {}
    marker = "enable_method_auth!"
    start = 0
    while True:
        idx = code.find(marker, start)
        if idx < 0:
            break
        brace = code.find("{", idx + len(marker))
        end = _match(code, brace, "{", "}") if brace >= 0 else -1
        if end < 0:
            break
        block = code[brace + 1:end]
        for m in _SCRYPTO_METHOD.finditer(block):
            if m.group("public"):
                mapping[m.group("name")] = "PUBLIC"
            else:
                roles = _clean(m.group("roles") or "")
                mapping[m.group("name")] = f"restrict_to [{roles}]" if roles else "restrict_to []"
        start = end + 1
    return mapping


# ---------------------------------------------------------------------------
# Module/template names
# ---------------------------------------------------------------------------

_MODULE_PATTERNS = {
    "scrypto": re.compile(r"#\[blueprint\]\s*mod\s+(?P<name>[A-Za-z_]\w*)"),
    "cairo": re.compile(r"#\[starknet::contract\]\s*mod\s+(?P<name>[A-Za-z_]\w*)"),
    "tact": re.compile(r"\bcontract\s+(?P<name>[A-Za-z_]\w*)"),
    "sway": re.compile(r"\b(?:contract|library)\s*;"),
    "func": re.compile(r"\b(?:recv_internal|recv_external)\b"),
}


def _module_name(language: str, code: str, rel: str) -> str:
    pat = _MODULE_PATTERNS.get(language)
    if pat:
        m = pat.search(code)
        if m and "name" in (m.groupdict() or {}):
            return m.group("name")
    return rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]


# ---------------------------------------------------------------------------
# Core parser
# ---------------------------------------------------------------------------

def _facts_from_body(body: str) -> dict:
    guards: list[str] = []
    auth: list[str] = []
    calls: list[dict] = []
    events: list[str] = []
    writes: list[dict] = []

    for rx in _GUARD_PATTERNS:
        for m in rx.finditer(body):
            cond = _clean(m.group("cond"))
            if not cond or cond in guards:
                continue
            # `rule!(require(res))` is a role definition, not a function guard.
            if "=>" in cond or cond.startswith("_") or "rule!" in cond:
                continue
            if re.fullmatch(r"[A-Za-z_]\w*\)*", cond):
                continue
            guards.append(cond)

    for rx in _AUTH_PATTERNS:
        for m in rx.finditer(body):
            value = _clean(m.group("a"))
            if value and value not in auth:
                auth.append(value)

    for m in _CALL_PATTERN.finditer(body):
        recv, meth = m.group("recv"), m.group("meth")
        if recv.lower() in _CALL_STOP or meth.lower() in _CALL_STOP:
            continue
        external = recv.split("::")[0] in EXTERNAL_MODULES or meth in TOKEN_METHODS
        call = {"receiver": recv, "method": meth, "external": external}
        if call not in calls:
            calls.append(call)
    for m in _METHOD_ONLY_PATTERN.finditer(body):
        meth = m.group("meth")
        call = {"receiver": "self", "method": meth, "external": meth in TOKEN_METHODS}
        if call not in calls:
            calls.append(call)

    for rx in _EVENT_PATTERNS:
        for m in rx.finditer(body):
            name = m.group("name")
            if name and name not in events:
                events.append(name)

    for rx in _WRITE_PATTERNS:
        for m in rx.finditer(body):
            field = m.groupdict().get("field") or "storage"
            rec = {"name": "state", "field": field}
            if rec not in writes:
                writes.append(rec)

    return {"guards": guards, "auth": auth, "calls": calls, "emits": events, "writes": writes}


def _parse_function_header(code: str, m: re.Match, language: str) -> dict | None:
    name = m.group("name")
    if not name:
        return None
    paren = code.find("(", m.start("name") + len(name))
    if paren < 0:
        return None
    close = _match(code, paren, "(", ")")
    if close < 0:
        return None
    body_open = code.find("{", close)
    semi = code.find(";", close, body_open if body_open >= 0 else len(code))
    if body_open < 0 or (0 <= semi < body_open):
        body, close_idx = "", close
    else:
        close_idx = _match(code, body_open, "{", "}")
        body = code[body_open + 1:close_idx] if close_idx > 0 else ""

    attrs = m.groupdict().get("attrs") or ""
    is_pub = bool(re.search(r"\bpub\b", m.groupdict().get("vis") or "")) or bool(
        re.search(r"#\[(?:external|public|payable|abi)", attrs)
    ) or language in {"cairo"} and bool(re.search(r"#\[(?:external|abi|constructor)", attrs))

    if language == "func":
        # FunC functions are entry points when they are recv_* or get_*; the
        # return type is part of the match, not a visibility keyword.
        is_pub = name.startswith(("recv_", "get_"))

    if language == "tact":
        kind = (m.groupdict().get("kind") or "").strip()
        is_pub = bool(kind)

    return {
        "kind": "function",
        "name": name,
        "visibility": "public" if is_pub else "private",
        "params": _clean(code[paren + 1:close]),
        "modifiers": re.findall(r"#\[([^\]]+)\]", attrs),
        "line": _line_of(code, m.start()),
        "end_line": _line_of(code, close_idx) if close_idx > 0 else _line_of(code, m.start()),
        "guards": [],
        "emits": [],
        "revert_errors": [],
        "calls": [],
        "bare_calls": [],
        "writes": [],
        "reads": [],
        "try_catch": False,
        "assembly": False,
        "attributes": re.findall(r"#\[([^\]]+)\]", attrs),
        "language": language,
        "_body": body,
        "_start": m.start(),
    }


def _storage_fields(language: str, code: str) -> list[dict]:
    fields: list[dict] = []
    if language == "sway":
        m = re.search(r"\bstorage\s*\{(?P<body>.*?)\n\s*\}", code, re.S)
        if m:
            for line in m.group("body").splitlines():
                fm = re.match(r"\s*([A-Za-z_]\w*)\s*:\s*([^,]+)", line)
                if fm:
                    fields.append({"name": fm.group(1), "type": _clean(fm.group(2)), "line": _line_of(code, m.start())})
    elif language == "cairo":
        m = re.search(r"#\[storage\]\s*struct\s+Storage\s*\{(?P<body>.*?)\n\s*\}", code, re.S)
        if m:
            for line in m.group("body").splitlines():
                fm = re.match(r"\s*([A-Za-z_]\w*)\s*:\s*([^,]+)", line)
                if fm:
                    fields.append({"name": fm.group(1), "type": _clean(fm.group(2)), "line": _line_of(code, m.start())})
    elif language == "tact":
        m = re.search(r"\bcontract\s+\w+\s*\{(?P<body>.*?)\n\s*\}", code, re.S)
        if m:
            for line in m.group("body").splitlines():
                fm = re.match(r"\s*([A-Za-z_]\w*)\s*:\s*([^;]+);", line)
                if fm and fm.group(1) not in {"init", "receive", "fun"}:
                    fields.append({"name": fm.group(1), "type": _clean(fm.group(2)), "line": _line_of(code, m.start())})
    elif language == "scrypto":
        for sm in re.finditer(r"\bstruct\s+(?P<name>[A-Za-z_]\w*)\s*\{(?P<body>.*?)\n\s*\}", code, re.S):
            for line in sm.group("body").splitlines():
                fm = re.match(r"\s*(?:pub\s+)?([A-Za-z_]\w*)\s*:\s*(.+?),?\s*$", line)
                if fm:
                    fields.append({"name": fm.group(1), "type": _clean(fm.group(2)), "line": _line_of(code, sm.start())})
    return fields


def _parse_daml(rel: str, text: str, code: str) -> list[dict]:
    records: list[dict] = []
    template_rx = re.compile(
        r"\b(?P<kind>template|interface)\s+(?P<name>[A-Za-z_]\w*)"
        r"(?:\s+with(?P<fields>.*?))?\s+where\b",
        re.S,
    )
    choice_rx = re.compile(
        r"\b(?P<nonconsuming>nonconsuming\s+)?choice\s+(?P<name>[A-Za-z_]\w*)\s*:\s*(?P<ret>[^\n]+?)"
        r"(?:\s+with\s+(?P<args>.*?))?\bcontroller\s+(?P<controller>.*?)\s+do\b",
        re.S,
    )
    for tm in template_rx.finditer(code):
        name = tm.group("name")
        kind = tm.group("kind")
        body_start = tm.end()
        next_template = re.search(r"\n(?:template|interface)\s+", code[body_start:])
        body = code[body_start: body_start + next_template.start() if next_template else len(code)]
        rec = {
            "name": name, "kind": kind, "file": rel,
            "line": _line_of(code, tm.start()), "bases": [],
            "functions": [], "modifiers": [], "state_vars": [], "events": [],
            "errors": [], "structs": [], "enums": [], "using": [],
        }
        for line in (tm.group("fields") or "").splitlines():
            fm = re.match(r"\s*([A-Za-z_]\w*)\s*:\s*([^\n]+)", line)
            if fm:
                rec["state_vars"].append({"name": fm.group(1), "type": _clean(fm.group(2)), "line": rec["line"]})
        ensure = re.search(r"\bensure\s+(?P<cond>[^\n]+)", body)
        template_guard = _clean(ensure.group("cond")) if ensure else ""
        for cm in choice_rx.finditer(body):
            cname = cm.group("name")
            ctrl = _clean(cm.group("controller"))
            args = [a.strip() for a in (cm.group("args") or "").splitlines() if a.strip()]
            guards = [f"controller {ctrl}"] if ctrl else []
            if template_guard:
                guards.append(template_guard)
            fn = {
                "kind": "choice", "name": cname, "visibility": "public",
                "params": _clean(", ".join(args)), "modifiers": [],
                "line": _line_of(code, tm.start() + cm.start()), "end_line": _line_of(code, tm.start() + cm.end()),
                "guards": guards, "emits": [], "revert_errors": [], "calls": [],
                "bare_calls": [], "writes": [], "reads": [],
                "try_catch": False, "assembly": False, "language": "daml",
                "nonconsuming": bool(cm.group("nonconsuming")),
            }
            for cmeth in re.finditer(r"\b(create|exercise|fetch|archive)\b", cm.group(0)):
                fn["calls"].append({"receiver": "ledger", "method": cmeth.group(1), "external": True})
            rec["functions"].append(fn)
        records.append(rec)
    if not records:
        records.append({
            "name": rel.rsplit("/", 1)[-1].rsplit(".", 1)[0], "kind": "daml module",
            "file": rel, "line": 1, "bases": [], "functions": [], "modifiers": [],
            "state_vars": [], "events": [], "errors": [], "structs": [], "enums": [], "using": [],
        })
    return records


TS_FN = re.compile(
    r"(?:(?:@[^\n]+\n)[ \t]*)*(?P<vis>export\s+)?(?:async\s+)?function\s+"
    r"(?P<name>[A-Za-z_$][\w$]*)\s*(?:<[^>]*>)?\s*\(",
    re.MULTILINE,
)
TS_ARROW = re.compile(
    r"(?P<vis>export\s+)?(?:const|let|var)\s+(?P<name>[A-Za-z_$][\w$]*)\s*"
    r"(?::[^=\n]+)?=\s*(?:async\s*)?\([^)]*\)\s*=>\s*\{",
    re.MULTILINE,
)
TS_METHOD = re.compile(
    r"^[ \t]*(?:(?:@[^\n]+\n)[ \t]*)*"
    r"(?:(?:public|private|protected|static|async|override|readonly|get|set)\s+)*"
    r"(?P<name>[A-Za-z_$][\w$]*)\s*\(",
    re.MULTILINE,
)
TS_CLASS = re.compile(r"\bclass\s+(?P<name>[A-Za-z_$][\w$]*)")
TS_SECURITY_CALLS = (
    "sign", "signTransaction", "signMessage", "sendTransaction", "writeContract",
    "sendRawTransaction", "fetch", "request", "connect", "deploy", "upgrade",
    "setPrivateKey", "privateKey", "mnemonic", "process.env", "Wallet",
)


def _parse_ts_file(rel: str, text: str, language: str) -> list[dict]:
    code = _strip_like(text, line_markers=("//",), block=("/*", "*/"), strings=('"', "'", "`"))
    record = {
        "name": rel.rsplit("/", 1)[-1].rsplit(".", 1)[0],
        "kind": f"{language} module", "file": rel, "line": 1, "bases": [],
        "functions": [], "modifiers": [], "state_vars": [], "events": [],
        "errors": [], "structs": [], "enums": [], "using": [],
    }
    for cm in TS_CLASS.finditer(code):
        record["structs"].append({"name": cm.group("name"), "line": _line_of(code, cm.start())})

    seen: set[tuple[int, str]] = set()
    for rx in (TS_FN, TS_ARROW, TS_METHOD):
        for m in rx.finditer(code):
            name = m.group("name")
            # Method regex also matches `if (...)`, `for (...)`, etc.
            if name in {"if", "for", "while", "switch", "catch", "function", "return", "constructor"}:
                continue
            paren = code.find("(", m.start("name") + len(name))
            if paren < 0:
                continue
            close = _match(code, paren, "(", ")")
            if close < 0:
                continue
            body_open = code.find("{", close)
            if body_open < 0:
                continue
            # Arrow functions put `=>` between the params and the body.
            between = code[close + 1:body_open]
            if rx is TS_ARROW and "=>" not in between:
                continue
            if rx is TS_METHOD and "=>" in between:
                continue
            if (m.start(), name) in seen:
                continue
            seen.add((m.start(), name))
            body_end = _match(code, body_open, "{", "}")
            body = code[body_open + 1:body_end] if body_end > 0 else ""
            facts = _facts_from_body(body)
            guards = list(facts["guards"])
            for im in re.finditer(r"if\s*\(\s*!\s*(?P<cond>[^)]{0,200})\)\s*\{?\s*(?:throw|return)", body):
                cond = _clean(im.group("cond"))
                if cond:
                    guards.append(f"reject unless {cond}")
            fn = {
                "kind": "function", "name": name,
                "visibility": "public" if (m.groupdict().get("vis") or "").strip().startswith("export") or rx is TS_METHOD else "private",
                "params": _clean(code[paren + 1:close]), "modifiers": [],
                "line": _line_of(code, m.start()), "end_line": _line_of(code, body_end) if body_end > 0 else _line_of(code, m.start()),
                "guards": guards, "emits": facts["emits"], "revert_errors": [],
                "calls": facts["calls"], "bare_calls": [], "writes": facts["writes"],
                "reads": [], "try_catch": "try" in body, "assembly": False,
                "language": language,
            }
            for sc in TS_SECURITY_CALLS:
                if sc in body and not any(c.get("method") == sc for c in fn["calls"]):
                    fn["calls"].append({"receiver": "offchain", "method": sc, "external": True})
            record["functions"].append(fn)
    return [record]


def parse_dsl_file(rel: str, text: str, language: str) -> list[dict]:
    """Parse one contract-DSL file into the deep-map record shape."""
    if language in {"typescript", "javascript"}:
        return _parse_ts_file(rel, text, language)
    if language == "daml":
        code = _strip_like(text, line_markers=("--",), block=("{-", "-}"), strings=('"',))
        return _parse_daml(rel, text, code)

    if language == "func":
        code = _strip_like(text, line_markers=(";;",), block=("{-", "-}"), strings=('"',))
    else:
        code = _strip_like(text, line_markers=("//",), block=("/*", "*/"), strings=('"', "'"))

    name = _module_name(language, code, rel)
    record = {
        "name": name, "kind": f"{language} module", "file": rel,
        "line": 1, "bases": [], "functions": [], "modifiers": [],
        "state_vars": _storage_fields(language, code), "events": [],
        "errors": [], "structs": [], "enums": [], "using": [],
    }

    for sm in re.finditer(r"\bstruct\s+(?P<name>[A-Za-z_]\w*)", code):
        record["structs"].append({"name": sm.group("name"), "line": _line_of(code, sm.start())})

    for m in FN_PATTERNS[language].finditer(code):
        fn = _parse_function_header(code, m, language)
        if not fn:
            continue
        facts = _facts_from_body(fn.pop("_body", ""))
        fn["guards"].extend(facts["guards"])
        fn["guards"].extend(f"auth: {a}" for a in facts["auth"] if f"auth: {a}" not in fn["guards"])
        fn["calls"].extend(facts["calls"])
        fn["emits"].extend(facts["emits"])
        fn["writes"].extend(facts["writes"])
        record["functions"].append(fn)

    # Interface implementations are external entry points even when the
    # language does not spell `pub` on the function.
    public_ranges: list[tuple[int, int]] = []
    if language == "sway":
        for im in re.finditer(r"\bimpl\s+[A-Za-z_]\w*\s+for\s+Contract\s*\{", code):
            end = _match(code, code.find("{", im.start()), "{", "}")
            if end > 0:
                public_ranges.append((im.start(), end))
        for cm in re.finditer(r"\bconfigurable\s*\{(?P<body>.*?)\n\s*\}", code, re.S):
            for line in cm.group("body").splitlines():
                fm = re.match(r"\s*([A-Za-z_]\w*)\s*:\s*([^=]+)=\s*([^,]+)", line)
                if fm:
                    record["state_vars"].append({
                        "name": fm.group(1), "type": _clean(fm.group(2)),
                        "value": _clean(fm.group(3)), "visibility": "configurable",
                        "line": _line_of(code, cm.start()),
                    })
    elif language == "cairo":
        for im in re.finditer(r"#\[abi\(embed_v0\)\]\s*impl\s+[A-Za-z_]\w*\s+of\s+[A-Za-z_]\w*\s*\{", code):
            end = _match(code, code.find("{", im.start()), "{", "}")
            if end > 0:
                public_ranges.append((im.start(), end))

    if public_ranges:
        for fn in record["functions"]:
            start = fn.pop("_start", -1)
            if any(lo <= start <= hi for lo, hi in public_ranges):
                fn["visibility"] = "public"
    else:
        for fn in record["functions"]:
            fn.pop("_start", None)

    if language == "scrypto":
        for cm in re.finditer(r"\b(?:pub\s+)?const\s+(?P<name>[A-Z_][A-Z0-9_]*)\s*:\s*(?P<type>[^=;]+)=\s*(?P<value>[^;]+)", code):
            record["state_vars"].append({
                "name": cm.group("name"), "type": _clean(cm.group("type")),
                "value": _clean(cm.group("value")), "visibility": "const",
                "line": _line_of(code, cm.start()),
            })
        auth_map = _scrypto_auth_map(code)
        for fn in record["functions"]:
            if not fn["name"].startswith(("new", "instantiate")):
                auth = auth_map.get(fn["name"])
                if auth:
                    fn["guards"].append(f"auth: {auth}")
                elif fn["visibility"] == "public":
                    fn["guards"].append("auth: method not listed in enable_method_auth (review)")
        if re.search(r"prepare_to_globalize\s*\(\s*OwnerRole::None", code):
            record["modifiers"].append("OwnerRole::None")
        for rm in re.finditer(r"role\s+(?P<role>[A-Za-z_]\w*)\s*=>", code):
            record["modifiers"].append(f"role: {rm.group('role')}")

    return [record]
