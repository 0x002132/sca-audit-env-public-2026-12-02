#!/usr/bin/env python3
"""lang_parsers.py - parsers for the source languages the deep map needs.

`repo_scan.py` parses Solidity and Sui Move in depth. This module adds Rust
(Solana programs and general Rust), Go, and a shallow signature parser for the
remaining languages, so the deep map can describe a target that is not only
Solidity.

Every parser returns records in the same shape the Solidity parser uses:

    {
      "name": str, "kind": str, "file": str, "line": int,
      "functions": [ {...} ], "modifiers": [], "state_vars": [], "events": [],
      "errors": [], "structs": [], "enums": [], "using": [],
    }

so the deep map engine can treat every language the same way.

This is a deterministic tool: no network, no corpus calls, no model calls.
"""

from __future__ import annotations

import re

__all__ = [
    "parse_rust_file",
    "parse_go_file",
    "parse_shallow_file",
    "anchor_account_facts",
    "RUST_LIMITATIONS",
    "GO_LIMITATIONS",
]

RUST_LIMITATIONS = [
    "Rust parsing is brace-based: macro bodies other than the recognised assert/panic forms are not expanded, and generic or trait method resolution is not performed.",
    "Rust cross-crate calls are recorded by path prefix only; the callee body is not inlined, so a call into another crate is a trust boundary, not a resolved edge.",
]

GO_LIMITATIONS = [
    "Go parsing is brace-based: build tags, generated files and cgo directives are not evaluated, and interface method dispatch is not resolved.",
]


def _strip_rust(text: str) -> str:
    """Blank Rust comments and string literals, preserving offsets."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                out[i] = " "
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            depth = 0
            while i < n:
                if text[i] == "/" and i + 1 < n and text[i + 1] == "*":
                    depth += 1
                    out[i] = out[i + 1] = " "
                    i += 2
                    continue
                if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
                    depth -= 1
                    out[i] = out[i + 1] = " "
                    i += 2
                    if depth == 0:
                        break
                    continue
                if text[i] != "\n":
                    out[i] = " "
                i += 1
            continue
        if c == '"':
            out[i] = " "
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\":
                    out[i] = " "
                    i += 1
                    if i < n:
                        out[i] = " "
                        i += 1
                    continue
                if text[i] != "\n":
                    out[i] = " "
                i += 1
            if i < n:
                out[i] = " "
                i += 1
            continue
        i += 1
    return "".join(out)


def _strip_go(text: str) -> str:
    """Blank Go comments and interpreted string literals, preserving offsets."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                out[i] = " "
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            while i < n:
                if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
                    out[i] = out[i + 1] = " "
                    i += 2
                    break
                if text[i] != "\n":
                    out[i] = " "
                i += 1
            continue
        if c == '"':
            out[i] = " "
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\":
                    out[i] = " "
                    i += 1
                    if i < n:
                        out[i] = " "
                        i += 1
                    continue
                if text[i] != "\n":
                    out[i] = " "
                i += 1
            if i < n:
                out[i] = " "
                i += 1
            continue
        if c == "`":
            out[i] = " "
            i += 1
            while i < n and text[i] != "`":
                if text[i] != "\n":
                    out[i] = " "
                i += 1
            if i < n:
                out[i] = " "
                i += 1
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


def _brace_body(code: str, open_idx: int):
    """Return (body, close_idx) for the brace block that starts at open_idx."""
    if open_idx < 0 or open_idx >= len(code) or code[open_idx] != "{":
        return "", -1
    depth = 0
    i = open_idx
    n = len(code)
    while i < n:
        c = code[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return code[open_idx + 1:i], i
        i += 1
    return code[open_idx + 1:], n


def _line_index(text: str):
    starts = [0]
    for ln in text.splitlines():
        starts.append(starts[-1] + len(ln) + 1)

    def line_of(pos: int) -> int:
        lo, hi = 0, len(starts) - 1
        if pos < 0:
            return 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if starts[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1

    return line_of


# Rust ----------------------------------------------------------------------

RUST_FN_RE = re.compile(
    r"(?P<attrs>(?:#\[[^\]]*\]\s*)*)"
    r"(?P<vis>pub(?:\s*\([^)]*\))?\s+)?"
    r"(?P<async>async\s+)?"
    r"(?P<unsafe>unsafe\s+)?"
    r"(?P<extern>extern\s+\"[^\"]*\"\s+)?"
    r"fn\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"(?P<generics><[^>]*>)?"
    r"\s*\(",
    re.MULTILINE,
)

RUST_MACRO_ASSERT = re.compile(r"\bassert!\s*\((?P<cond>[^;]{0,400})")
RUST_MACRO_ASSERT_EQ = re.compile(r"\bassert_eq!\s*\((?P<cond>[^;]{0,400})")
RUST_MACRO_ASSERT_NE = re.compile(r"\bassert_ne!\s*\((?P<cond>[^;]{0,400})")
RUST_MACRO_PANIC = re.compile(r"\bpanic!\s*\(\s*(?P<msg>[^;]{0,240})")
RUST_MACRO_UNWRAP = re.compile(r"\.(?P<call>unwrap|expect)\s*\(")
RUST_ABORT = re.compile(r"\babort\s*\(\s*(?P<code>[^)]*)\)")

# Sui Move written in Rust, and Solana program idioms.
RUST_INVARIANT_ANNOTATION = re.compile(r"#\[\s*require\s*\((?P<cond>[^)]*)\)\s*\]")
RUST_SUI_CALLS = (
    "move_to", "move_from", "borrow_mut", "borrow_global_mut", "borrow_global",
    "public_transfer", "public_freeze_object", "transfer::public_transfer",
    "coin::take", "coin::split", "balance::destroy_zero", "event::emit",
    "tx_context::suspend", "clock::timestamp", "clock::clock_timestamp_ms",
    "table::add", "table::remove", "table::borrow_mut", "object::delete",
    "bag::add", "bag::remove", "object::new", "object::new_with_owner",
    "tx_context::new",
)

RUST_EXTERNAL_CRATE = re.compile(r"\b(?P<crate>[a-z_][a-z0-9_]{2,})::(?P<path>[A-Za-z_][A-Za-z0-9_:]*)\s*\(")
RUST_SOLANA = ("solana_program", "anchor_lang", "spl_token", "spl_token_2022", "pinocchio")

# Rust contract frameworks carry authorization in attributes and macros, not
# only in ordinary function bodies.  These patterns recover the checks that
# would otherwise be invisible to a plain Rust pass.
RUST_REQUIRE_MACRO = re.compile(
    r"\b(?P<macro>require|require_eq|require_keys_eq|require_gt|require_gte|"
    r"require_lt|require_lte)\s*!\s*\(\s*(?P<cond>[^;]{0,320})"
)
RUST_REQUIRE_AUTH = re.compile(
    r"\b(?P<recv>[A-Za-z_][A-Za-z0-9_]*)\s*\.\s*require_auth(?:_for_args)?\s*\("
)
RUST_ACCOUNTS_STRUCT = re.compile(
    r"#\[derive\((?P<derives>[^\]]*)\)\]\s*(?:pub\s+)?struct\s+(?P<name>[A-Za-z_]\w*)\s*\{(?P<body>.*?)\n\s*\}",
    re.S,
)
RUST_ACCOUNT_FIELD = re.compile(
    r"(?P<attrs>(?:#\[[^\]]*\]\s*)*)pub\s+(?P<name>[A-Za-z_]\w*)\s*:\s*(?P<type>[^,\n]+)",
    re.S,
)
RUST_PROGRAM_FN = re.compile(
    r"pub\s+fn\s+(?P<name>[A-Za-z_]\w*)\s*\(\s*ctx\s*:\s*Context\s*<\s*(?P<accounts>[A-Za-z_]\w*)",
    re.S,
)
RUST_ANCHOR_CPI = re.compile(
    r"\b(?:token|token_2022|associated_token|system_program|spl_token|spl_token_2022|"
    r"anchor_spl|solana_program)\s*::\s*(?P<method>[A-Za-z_]\w*)\s*\("
)
RUST_INVOKE = re.compile(r"\binvoke(?:_signed)?\s*\(")
RUST_SOROBAN_STORAGE = re.compile(
    r"\.\s*storage\s*\(\s*\)\s*\.\s*(?:persistent|instance|temporary)\s*\(\s*\)\s*"
    r"\.\s*(?P<op>set|remove|extend_ttl)\s*\("
)
RUST_SOROBAN_TOKEN = re.compile(
    r"\b(?:token|token_client|client)\s*::\s*Client\s*::\s*new\s*\([^)]*\)\s*"
    r"\.\s*(?P<method>[A-Za-z_]\w*)\s*\("
)
RUST_INVOKE_CONTRACT = re.compile(r"\benv\s*\.\s*invoke_contract\s*\(")
RUST_CASPER_RUNTIME = re.compile(r"\bruntime\s*::\s*(?P<method>[A-Za-z_]\w*)\s*\(")
RUST_STYLUS_AUTH = re.compile(
    r"\b(?:msg\s*::\s*sender|self\s*\.\s*vm\s*\(\s*\)\s*\.\s*msg_sender)\s*\("
)
RUST_STORAGE_WRITE = re.compile(
    r"\.\s*(?P<op>set|write|put|remove)\s*\(\s*(?P<key>[^,)]{0,120})"
)

ANCHOR_CONSTRAINT = re.compile(r"\bconstraint\s*=\s*(?P<expr>[^,)]{0,240})")
ANCHOR_HAS_ONE = re.compile(r"\bhas_one\s*=\s*(?P<field>[A-Za-z_]\w*)")
ANCHOR_OWNER = re.compile(r"\bowner\s*=\s*(?P<expr>[^,)]{0,200})")
ANCHOR_SEEDS = re.compile(r"\bseeds\s*=\s*\[(?P<seeds>[^\]]*)\]")


def _split_attr_items(text: str) -> list[str]:
    """Split an Anchor attribute on top-level commas only."""
    parts: list[str] = []
    depth = 0
    cur: list[str] = []
    for ch in text:
        if ch in "([{<":
            depth += 1
        elif ch in ")]}>":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            item = "".join(cur).strip()
            if item:
                parts.append(item)
            cur = []
        else:
            cur.append(ch)
    item = "".join(cur).strip()
    if item:
        parts.append(item)
    return parts


def anchor_account_facts(code: str) -> dict:
    """Map Anchor `#[derive(Accounts)]` structs to signer/constraint facts.

    Account attributes can contain nested brackets (`seeds = [...]`), so this
    walks the struct field list with an attribute-aware scanner instead of a
    single regex.
    """
    result: dict[str, dict] = {}
    for dm in re.finditer(r"#\[derive\((?P<derives>[^)]*)\)\]", code):
        if "Accounts" not in (dm.group("derives") or ""):
            continue
        sm = re.search(r"\bstruct\s+(?P<name>[A-Za-z_]\w*)(?:\s*<[^{]*>)?\s*\{", code[dm.end():])
        if not sm:
            continue
        struct_name = sm.group("name")
        brace = dm.end() + sm.end() - 1
        end = _match(code, brace, "{", "}")
        if end < 0:
            continue
        body = code[brace + 1:end]
        facts = {"signers": [], "guards": [], "accounts": [], "inits": []}
        pos = 0
        while pos < len(body):
            while pos < len(body) and body[pos] in " \t\r\n,":
                pos += 1
            if pos >= len(body):
                break
            attrs = []
            while body.startswith("#[", pos):
                close = _match(body, pos + 1, "[", "]")
                if close < 0:
                    break
                attrs.append(body[pos + 2:close])
                pos = close + 1
                while pos < len(body) and body[pos] in " \t\r\n":
                    pos += 1
            fm = re.match(r"(?:pub\s+)?(?P<name>[A-Za-z_]\w*)\s*:\s*(?P<type>[^,\n]+)", body[pos:])
            if not fm:
                # Skip an unrecognised token rather than aborting the struct.
                nl = body.find(",", pos)
                if nl < 0:
                    break
                pos = nl + 1
                continue
            name = fm.group("name")
            typ = re.sub(r"\s+", " ", fm.group("type")).strip()
            account_parts = []
            for attr in attrs:
                attr = attr.strip()
                if attr.startswith("account(") and attr.endswith(")"):
                    account_parts.append(attr[len("account("):-1])
                else:
                    account_parts.append(attr)
            attr_text = ", ".join(account_parts)
            facts["accounts"].append(name)
            if re.search(r"\bSigner\s*<", typ):
                facts["signers"].append(name)
                facts["guards"].append(f"auth: {name} must be a signer")
            for item in _split_attr_items(attr_text):
                low = item.lower()
                if low.startswith("constraint"):
                    expr = item.split("=", 1)[1].strip() if "=" in item else item
                    facts["guards"].append(f"constraint {name}: {expr}")
                elif low.startswith("has_one"):
                    expr = item.split("=", 1)[1].strip() if "=" in item else item
                    facts["guards"].append(f"has_one {name}: {expr}")
                elif low.startswith("owner"):
                    expr = item.split("=", 1)[1].strip() if "=" in item else item
                    facts["guards"].append(f"owner {name}: {expr}")
                elif low.startswith("seeds"):
                    expr = item.split("=", 1)[1].strip() if "=" in item else item
                    facts["guards"].append(f"seeds {name}: {expr}")
                elif low in {"init", "init_if_needed"} or low.startswith("init_if_needed"):
                    facts["inits"].append(name)
            pos += fm.end()
        result[struct_name] = facts
    return result


def _enrich_rust_contract_facts(code: str, record: dict) -> None:
    """Add Anchor / Soroban / Casper / Stylus facts to a Rust record."""
    anchors = anchor_account_facts(code)
    by_name = {fn["name"]: fn for fn in record.get("functions", [])}

    # Anchor program entry points map directly to their Context<Accounts> type.
    for pm in RUST_PROGRAM_FN.finditer(code):
        fn = by_name.get(pm.group("name"))
        if not fn:
            continue
        accounts = pm.group("accounts")
        fn.setdefault("modifiers", []).append(f"accounts:{accounts}")
        facts = anchors.get(accounts)
        if not facts:
            continue
        for guard in facts["guards"]:
            if guard not in fn["guards"]:
                fn["guards"].append(guard)
        for account in facts["accounts"]:
            fn.setdefault("reads", []).append({"name": account})

    for fn in record.get("functions", []):
        body = fn.pop("_body", "") if "_body" in fn else ""
        # The Rust parser already scanned the whole file for the function;
        # recover its body once more from the stored source slice when needed.
        if not body:
            continue
        for rm in RUST_REQUIRE_MACRO.finditer(body):
            cond = re.sub(r"\s+", " ", rm.group("cond")).strip()
            if cond and cond not in fn["guards"]:
                fn["guards"].append(cond)
        for am in RUST_REQUIRE_AUTH.finditer(body):
            guard = f"auth: {am.group('recv')}.require_auth()"
            if guard not in fn["guards"]:
                fn["guards"].append(guard)
        if re.search(r"\.\s*verify_timestamp\s*\(", body):
            guard = "verify_timestamp(update timestamp and minimum interval)"
            if guard not in fn["guards"]:
                fn["guards"].append(guard)
        if re.search(r"UpdateTimestampVerifier\s*::\s*verifier\s*\(", body):
            guard = "auth: verified against trusted updater set"
            if guard not in fn["guards"]:
                fn["guards"].append(guard)
        for cm in RUST_ANCHOR_CPI.finditer(body):
            call = {"receiver": cm.group(0).split("::")[0].strip(), "method": cm.group("method"), "external": True}
            if call not in fn["calls"]:
                fn["calls"].append(call)
        if RUST_INVOKE.search(body):
            call = {"receiver": "solana", "method": "invoke", "external": True}
            if call not in fn["calls"]:
                fn["calls"].append(call)
        for sm in RUST_SOROBAN_STORAGE.finditer(body):
            fn["writes"].append({"name": "env.storage", "field": sm.group("op")})
        for tm in RUST_SOROBAN_TOKEN.finditer(body):
            call = {"receiver": "token", "method": tm.group("method"), "external": True}
            if call not in fn["calls"]:
                fn["calls"].append(call)
        if RUST_INVOKE_CONTRACT.search(body):
            call = {"receiver": "env", "method": "invoke_contract", "external": True}
            if call not in fn["calls"]:
                fn["calls"].append(call)
        for cm in RUST_CASPER_RUNTIME.finditer(body):
            meth = cm.group("method")
            if meth in {"get_caller", "get_caller_address"}:
                guard = f"auth: runtime::{meth}()"
                if guard not in fn["guards"]:
                    fn["guards"].append(guard)
            fn["calls"].append({"receiver": "runtime", "method": meth, "external": True})
        if RUST_STYLUS_AUTH.search(body):
            guard = "auth: msg::sender()"
            if guard not in fn["guards"]:
                fn["guards"].append(guard)
        for wm in RUST_STORAGE_WRITE.finditer(body):
            rec = {"name": "storage", "field": wm.group("op")}
            if rec not in fn["writes"]:
                fn["writes"].append(rec)

RUST_STATE_RE = re.compile(
    r"(?P<vis>pub\s+)?(?P<mut>mut\s+)?(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*:\s*(?P<type>[A-Za-z_][A-Za-z0-9_:<>\s,]*?)\s*(?==\s*[^=]|,\s*$|\n\s*\}|\n\s*pub)",
    re.MULTILINE,
)
RUST_CONST_RE = re.compile(r"\bpub\s+const\s+(?P<name>[A-Z_][A-Z0-9_]*)\s*:\s*(?P<type>[^=;]+)")
RUST_STRUCT_RE = re.compile(r"\b(?:pub\s+)?struct\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*)")
RUST_ENUM_RE = re.compile(r"\b(?:pub\s+)?enum\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*)")
RUST_TRAIT_RE = re.compile(r"\b(?:pub\s+)?trait\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*)")
RUST_EVENT_RE = re.compile(r"\b(?:pub\s+)?struct\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*Event)\b")


def parse_rust_file(rel: str, text: str):
    """Parse one Rust file into contract-shaped records."""
    code = _strip_rust(text)
    line_of = _line_index(text)

    record = {
        "name": rel.rsplit("/", 1)[-1].rsplit(".", 1)[0],
        "kind": "rust module",
        "file": rel, "line": 1, "bases": [],
        "functions": [], "modifiers": [], "state_vars": [], "events": [],
        "errors": [], "structs": [], "enums": [], "using": [],
    }

    for m in RUST_STRUCT_RE.finditer(code):
        record["structs"].append({"name": m.group("name"), "line": line_of(m.start())})
    for m in RUST_ENUM_RE.finditer(code):
        record["enums"].append({"name": m.group("name"), "line": line_of(m.start())})
    for m in RUST_TRAIT_RE.finditer(code):
        record["using"].append({"line": line_of(m.start()), "using": f"trait {m.group('name')}"})
    for m in RUST_EVENT_RE.finditer(code):
        record["events"].append({"name": m.group("name"), "line": line_of(m.start()), "params": ""})

    for m in RUST_CONST_RE.finditer(code):
        record["state_vars"].append({
            "type": m.group("type").strip(), "name": m.group("name"),
            "visibility": "public const", "line": line_of(m.start()),
        })

    known_functions = []
    for m in RUST_FN_RE.finditer(code):
        name = m.group("name")
        open_idx = code.find("(", m.end() - 1)
        if open_idx < 0:
            continue
        # find the matching close paren, then the body
        depth = 0
        i = open_idx
        n = len(code)
        while i < n:
            if code[i] == "(":
                depth += 1
            elif code[i] == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        if i >= n:
            continue
        header = code[m.start():i + 1]
        body_open = code.find("{", i)
        ret_arrow = code.find("->", i)
        # A normal return type (`-> Result<(), Error>`) sits before the body
        # brace.  Only an explicit closure return type (`-> impl Fn(...) {`)
        # can put a brace in the header; in that case skip to the next brace.
        if body_open >= 0 and 0 <= ret_arrow < body_open and re.search(
            r"\bFn\s*\(", code[ret_arrow:body_open]
        ):
            body_open = code.find("{", body_open + 1)
        body, close_idx = _brace_body(code, body_open) if body_open >= 0 else ("", -1)
        attrs = m.group("attrs") or ""
        vis = "public" if m.group("vis") else "private"
        entry = {
            "kind": "function",
            "name": name,
            "visibility": vis,
            "params": re.sub(r"\s+", " ", header[header.find("(") + 1:-1]).strip(),
            "modifiers": [],
            "returns": re.sub(r"\s+", " ", header[header.rfind(")") + 1:]).strip(),
            "line": line_of(m.start()),
            "end_line": line_of(close_idx) if close_idx > 0 else line_of(m.start()),
            "async": bool(m.group("async")),
            "unsafe": bool(m.group("unsafe")),
            "attributes": re.findall(r"#\[\s*([A-Za-z_][A-Za-z0-9_:]*)\s*([^\]]*)\]", attrs),
            "guards": [], "emits": [], "revert_errors": [], "calls": [], "bare_calls": [],
            "writes": [], "reads": [], "try_catch": False, "assembly": False,
            "panic_messages": [], "abort_codes": [],
            "_body": body,
            "language": "rust",
        }
        for g in RUST_INVARIANT_ANNOTATION.finditer(attrs):
            entry["guards"].append(re.sub(r"\s+", " ", g.group("cond")).strip())
        for rx in (RUST_MACRO_ASSERT, RUST_MACRO_ASSERT_EQ, RUST_MACRO_ASSERT_NE):
            for g in rx.finditer(body):
                entry["guards"].append(re.sub(r"\s+", " ", g.group("cond")).strip())
        for g in RUST_MACRO_PANIC.finditer(body):
            entry["revert_errors"].append("panic")
            entry["panic_messages"].append(re.sub(r"\s+", " ", g.group("msg")).strip())
        for g in RUST_ABORT.finditer(body):
            entry["revert_errors"].append("abort")
            entry["abort_codes"].append(re.sub(r"\s+", " ", g.group("code")).strip())
        for g in RUST_MACRO_UNWRAP.finditer(body):
            entry["revert_errors"].append(g.group("call"))
        for call in RUST_SUI_CALLS:
            if re.search(r"\b" + re.escape(call) + r"\s*\(", body):
                entry["calls"].append({"receiver": call.split("::")[0], "method": call.split("::")[-1]})
        for g in RUST_EXTERNAL_CRATE.finditer(body):
            crate = g.group("crate")
            if crate in RUST_SOLANA or g.group("path").startswith(("solana_program", "spl_", "anchor")):
                entry["calls"].append({"receiver": crate, "method": g.group("path"), "external": True})
        if "unsafe" in body and not entry["unsafe"]:
            entry["unsafe_block"] = True
        if re.search(r"\bunwrap_mut\s*\(", body):
            entry["bare_calls"].append("unwrap_mut")
        record["functions"].append(entry)
        known_functions.append(name)

    _enrich_rust_contract_facts(code, record)

    local_set = set(known_functions)
    for fn in record["functions"]:
        # bare calls to sibling functions inside the same file
        body_calls = set()
        for m in re.finditer(r"(?<![.:])\b([a-z_][A-Za-z0-9_]*)\s*\(", code):
            nm = m.group(1)
            if nm in local_set and nm != fn["name"]:
                body_calls.add(nm)
        fn["bare_calls"] = sorted(body_calls)
    return [record]


# Go -------------------------------------------------------------------------

GO_FUNC_RE = re.compile(
    r"(?P<recv>\((?P<recvtype>[A-Za-z_][A-Za-z0-9_]*)\s+\*?(?P<recvname>[A-Za-z_][A-Za-z0-9_]*)\)\s*)?"
    r"func\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\("
)

GO_IFACE_RE = re.compile(r"\btype\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s+interface\s*\{")
GO_STRUCT_RE = re.compile(r"\btype\s+(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s+struct\s*\{")
GO_PANIC_RE = re.compile(r"\bpanic\s*\(\s*(?P<msg>[^)\n]{0,240})")
GO_RECOVER_RE = re.compile(r"\brecover\s*\(\s*\)")
GO_ASSERT_RE = re.compile(r"\bif\s+err\s*!=\s*nil\s*\{")
GO_REQUIRE_RE = re.compile(r"\brequire\.\w+\s*\(")
GO_METHOD_CALL_RE = re.compile(r"\b(?P<recv>[a-zA-Z_][A-Za-z0-9_]*)\.(?P<method>[A-Za-z_][A-Za-z0-9_]*)\s*\(")
GO_GO_ROUTINE_RE = re.compile(r"\bgo\s+(?:func\s*)?\(")
GO_EXTERNAL_RE = re.compile(r"\b(?:http|grpc|exec|os|net)\.[A-Za-z_][A-Za-z0-9_]*\s*\(")
GO_INTERFACE_ASSERT = re.compile(r"var\s+_\s+(?P<iface>[A-Za-z_][A-Za-z0-9_.]*)\s*=\s*(?P<impl>[^=]+)=")


def parse_go_file(rel: str, text: str):
    """Parse one Go file into contract-shaped records."""
    code = _strip_go(text)
    line_of = _line_index(text)

    record = {
        "name": rel.rsplit("/", 1)[-1].rsplit(".", 1)[0],
        "kind": "go package",
        "file": rel, "line": 1, "bases": [],
        "functions": [], "modifiers": [], "state_vars": [], "events": [],
        "errors": [], "structs": [], "enums": [], "using": [],
    }
    for m in GO_IFACE_RE.finditer(code):
        record["using"].append({"line": line_of(m.start()), "using": f"interface {m.group('name')}"})
    for m in GO_STRUCT_RE.finditer(code):
        record["structs"].append({"name": m.group("name"), "line": line_of(m.start())})
    for m in GO_INTERFACE_ASSERT.finditer(code):
        record["using"].append({
            "line": line_of(m.start()),
            "using": f"implements {m.group('iface')}",
            "implementation": re.sub(r"\s+", " ", m.group("impl")).strip(),
        })

    for m in GO_FUNC_RE.finditer(code):
        open_idx = code.find("(", m.end() - 1)
        depth = 0
        i = open_idx
        n = len(code)
        while i < n:
            if code[i] == "(":
                depth += 1
            elif code[i] == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        if i >= n:
            continue
        header = code[m.start():i + 1]
        body_open = code.find("{", i)
        body, close_idx = _brace_body(code, body_open)
        name = m.group("name")
        recv_type = m.group("recvtype")
        entry = {
            "kind": "function",
            "name": name,
            "visibility": "public" if name[:1].isupper() else "private",
            "params": re.sub(r"\s+", " ", header[header.find("(") + 1:-1]).strip(),
            "modifiers": [],
            "returns": re.sub(r"\s+", " ", code[i + 1:body_open]).strip() if body_open > 0 else "",
            "line": line_of(m.start()),
            "end_line": line_of(close_idx) if close_idx > 0 else line_of(m.start()),
            "receiver": recv_type,
            "guards": [], "emits": [], "revert_errors": [], "calls": [], "bare_calls": [],
            "writes": [], "reads": [], "try_catch": False, "assembly": False,
            "language": "go",
        }
        for g in GO_ASSERT_RE.finditer(body):
            entry["guards"].append("err != nil")
        for g in GO_PANIC_RE.finditer(body):
            entry["revert_errors"].append("panic")
            entry["panic_messages"].append(re.sub(r"\s+", " ", g.group("msg")).strip())
        if GO_RECOVER_RE.search(body):
            entry["recovers"] = True
        for g in GO_METHOD_CALL_RE.finditer(body):
            entry["calls"].append({"receiver": g.group("recv"), "method": g.group("method")})
        for g in GO_EXTERNAL_RE.finditer(body):
            entry["calls"].append({"receiver": g.group(0).split(".")[0], "method": g.group(0).split(".")[1], "external": True})
        if GO_GO_ROUTINE_RE.search(body):
            entry["spawns_goroutine"] = True
        record["functions"].append(entry)
    return [record]


# Shallow -------------------------------------------------------------------

SHALLOW_PATTERNS = {
    "vyper": re.compile(r"^\s*def\s+(?P<name>[A-Za-z_]\w*)\s*\((?P<params>[^)]*)\)", re.MULTILINE),
    "cairo": re.compile(r"^\s*fn\s+(?P<name>[A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*\((?P<params>[^)]*)\)", re.MULTILINE),
    "typescript": re.compile(
        r"^\s*(?:export\s+)?(?:async\s+)?function\s+(?P<name>[A-Za-z_$][\w$]*)\s*\((?P<params>[^)]*)\)",
        re.MULTILINE,
    ),
    "javascript": re.compile(
        r"^\s*(?:export\s+)?(?:async\s+)?function\s+(?P<name>[A-Za-z_$][\w$]*)\s*\((?P<params>[^)]*)\)",
        re.MULTILINE,
    ),
    "python": re.compile(r"^\s*(?:async\s+)?def\s+(?P<name>[A-Za-z_]\w*)\s*\((?P<params>[^)]*)\)", re.MULTILINE),
}

SHALLOW_CLASS_PATTERNS = {
    "typescript": re.compile(r"^\s*(?:export\s+)?(?:abstract\s+)?class\s+(?P<name>[A-Za-z_$][\w$]*)", re.MULTILINE),
    "javascript": re.compile(r"^\s*(?:export\s+)?class\s+(?P<name>[A-Za-z_$][\w$]*)", re.MULTILINE),
    "python": re.compile(r"^\s*class\s+(?P<name>[A-Za-z_]\w*)", re.MULTILINE),
}


def parse_shallow_file(rel: str, text: str, language: str):
    """Signature-only parse for the languages the deep map inventories.

    The result is deliberately marked shallow: the deep map records these
    functions as inventory, not as analysed logic.
    """
    code = text
    fn_rx = SHALLOW_PATTERNS.get(language)
    cls_rx = SHALLOW_CLASS_PATTERNS.get(language)
    record = {
        "name": rel.rsplit("/", 1)[-1].rsplit(".", 1)[0],
        "kind": f"{language} file",
        "file": rel, "line": 1, "bases": [],
        "functions": [], "modifiers": [], "state_vars": [], "events": [],
        "errors": [], "structs": [], "enums": [], "using": [],
        "shallow": True,
    }
    if fn_rx:
        for m in fn_rx.finditer(code):
            record["functions"].append({
                "kind": "function",
                "name": m.group("name"),
                "visibility": "unknown",
                "params": re.sub(r"\s+", " ", m.group("params")).strip(),
                "modifiers": [], "line": code[:m.start()].count("\n") + 1,
                "guards": [], "emits": [], "revert_errors": [], "calls": [],
                "bare_calls": [], "writes": [], "reads": [],
                "try_catch": False, "assembly": False,
                "language": language,
                "shallow": True,
            })
    if cls_rx:
        for m in cls_rx.finditer(code):
            record["structs"].append({"name": m.group("name"), "line": code[:m.start()].count("\n") + 1})
    return [record]
