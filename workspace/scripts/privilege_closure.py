#!/usr/bin/env python3
"""
privilege_closure.py — is the capability a value exit demands obtainable by an untrusted address?

Why this exists. Every analyzer in the wild asks the same question: "does this sensitive
function have a guard?" That question is the wrong one, and it is the reason a guarded
function gets called "privileged" and dropped. The venue rule is not about guards:

  Code4rena severity classifications, "Centralization risks"
    "All roles assigned by the system are expected to be trustworthy ..."
    "Privilege escalation issues are judged by likelihood and impact."
    "Any execution scenario involving privileged functions ... may be classified up to a
     medium severity level depending on likelihood and impact."

So a claim is accepted because of the ACTOR, not because of the guard: an untrusted address
must be able to reach the harm. Privilege is therefore a closure property of the capability,
not a property of the function:

  closed  capability: only a trusted actor can hold it -> the site is a centralization note.
  open    capability: some permissionless path in the same repo mints, grants, transfers or
          initializes that capability -> the site is UNPRIVILEGED IN EFFECT, and the harm is
          judged like any other unprivileged harm (the escalation path is the evidence).
  self    no capability demanded and the entry is public -> unprivileged directly.

That inversion is what no guard detector computes: it starts from the guard and never asks
who can satisfy it. This script computes it from source and refuses a band it cannot support.

Columns of PRIVILEGE.tsv:
  verdict  file  line  function  container  visibility  value_verbs  guard  capability
  grant_path  band_ceiling  note

Usage:
  python3 scripts/privilege_closure.py --root targets/ember --out .tmp/priv-ember
  python3 scripts/privilege_closure.py --root targets/cetus-bounty --langs move --out .tmp/priv-cetus
  python3 scripts/privilege_closure.py --root targets/ember --site EmberETHVault.sol:647
Exit: 0 analysed, 2 refused (bad root / no language matched / site not found).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import codebook as CB  # noqa: E402  — one language table, one walker, one parser

TARGET_LANGS = ("solidity", "move", "rust", "vyper", "cairo", "sway")
DEFAULT_EXCLUDES = [r"(^|/)(node_modules|_deps|lib/forge-std|lib/openzeppelin|target|out|build|dist|artifacts|cache|\.git)(/|$)",
                    r"(^|/)(tests?|testing|mocks?|fixtures?|interfaces?)/"]

# A value exit: something that moves tokens, authority or native balance. Reading balances is
# not an exit, so `balanceOf` and friends never appear here.
VALUE_VERBS = {
    "solidity": r"\b(transfer|transferFrom|safeTransfer|safeTransferFrom|_transfer|_safeTransfer|sendValue|_mint|_burn|mint|burn|withdraw|withdrawTo|redeem|claim|take|sweep|rescue|delegatecall|selfdestruct|call\s*\{\s*value)\b",
    "vyper": r"\b(send|transfer|raw_call|withdraw|mint|burn|selfdestruct)\b",
    "move": r"\b(coin::take|coin::from_balance|balance::split|balance::withdraw|transfer::public_transfer|transfer::transfer|transfer::share_object|transfer::freeze_object|withdraw|split|join|borrow_global_mut)\b",
    "rust": r"\b(transfer|try_borrow_mut_lamports|invoke|invoke_signed|sol_memcpy|withdraw|close|mint_to|burn)\b",
    "cairo": r"\b(transfer|transfer_from|mint|burn|send_message_to_l1|call_contract_syscall)\b",
    "sway": r"\b(transfer|mint|burn|call|withdraw)\b",
}

# A guard is a demand for a capability. Modifiers are found in the signature, checks in the body.
GUARD_TEXT = re.compile(
    r"(?:only(?:Owner|Role|Admin|Minter|Manager|Keeper|Governance|Operator|Guardian|Relayer)\b"
    r"|requiresAuth\b|restricted\b|\bauth\s*\(|_checkRole\s*\(|hasRole\s*\(|_checkOwner\s*\("
    r"|msg\.sender\s*[!=]=\s*|_msgSender\(\)\s*[!=]=\s*|owner\(\)\s*[!=]=\s*"
    r"|tx\.origin\s*[!=]=\s*"
    r"|tx_context::sender\s*\([^)]*\)\s*[!=]=\s*|assert!\s*\([^;]*sender"
    r"|has_one\s*=\s*|access_control\s*\(|require!\s*\([^;]*authority"
    r"|&\s*(?:[a-z_]+::)*[A-Z]\w*Cap\b|has_role\s*\(|assert!\s*\([^;]*has_role)"
)

# The capability a guard demands, in the order the platform names it.
CAP_KINDS = (
    ("owner", re.compile(r"onlyOwner|_checkOwner|owner\(\)\s*[!=]=|Ownable|transferOwnership")),
    ("role", re.compile(r"onlyRole|hasRole|_checkRole|grantRole|_grantRole|AccessControl|setRole|addRole")),
    ("admin", re.compile(r"onlyAdmin|\badmin\b|Admin\b|DEFAULT_ADMIN")),
    ("capability-object", re.compile(r"(?:Admin|Treasury|Owner|Minter|Manager|Keeper|Guardian|Operator|Authority)\w*Cap\b|\bCap\s*$")),
    ("governance", re.compile(r"onlyGovernance|Governor|governance\b|timelock|Timelock")),
    ("signer", re.compile(r"onlySigner|isValidSignature|ECDSA|signer\b")),
    ("self", re.compile(r".*")),
)

# Every way a capability is handed out. A grant site is *effective* only if an untrusted
# address can call it, so each candidate carries the guard text of its own body.
GRANT_PATTERNS = {
    "owner": re.compile(r"\b(?:transferOwnership|_transferOwnership|transfer_ownership|setOwner|set_owner|changeAdmin|_changeAdmin|renounceOwnership)\s*\("),
    "role": re.compile(r"\b(?:grantRole|_grantRole|_setupRole|setRole|addRole|grant_role|set_role)\s*\("),
    "init": re.compile(r"\b(?:initialize|initializer|reinitializer|__Ownable_init|init_module|init)\s*\("),
    "cap": re.compile(r"\b(?:create_cap|createCap|create_admin_cap|create_treasury_cap|create_owner_cap|new_cap|mint_cap|create_and_transfer)\b"),
}
GRANT_NAMES = re.compile(r"^(transferOwnership|_transferOwnership|transfer_ownership|setOwner|changeAdmin|grantRole|_grantRole|setRole|addRole|initialize|init|init_module|create_cap|createCap|create_admin_cap|create_treasury_cap)$")

EXIT_VERBS = {"withdraw", "withdrawTo", "redeem", "claim", "take", "sweep", "rescue", "burn",
              "delegatecall", "selfdestruct", "sendValue", "close"}
FUNCTION_KINDS = {"function", "constructor", "receive", "fallback", "fun", "fn", "method", "entry"}
# Modifiers that demand nothing beyond a lock or a pause. Everything else in a signature is a
# capability, including a project's own `onlyBridgeAdapter` — a whitelist of guard names is how
# a guard detector reports a guarded function as unprivileged.
SAFE_MODIFIERS = {"nonReentrant", "whenNotPaused", "notPaused", "whenPaused", "initializer",
                  "reinitializer", "onlyInitializing", "lock", "nonReentrantView", "extends"}
KW = {"external", "public", "internal", "private", "view", "pure", "payable", "virtual",
      "override", "returns", "return", "memory", "calldata", "storage", "mut", "ref",
      "nonpayable", "constant", "immutable", "static", "async", "unsafe", "pub", "entry"}
RECIPIENT_NAMES = re.compile(r"\b(?:to|dst|dest|recipient|receiver|beneficiary|payee|owner_?out|withdrawer)\b", re.I)
PUBLIC = re.compile(r"\b(public|external|pub|entry|export)\b", re.I)
PRIVATE = re.compile(r"\b(private|internal)\b", re.I)


def body_of(text: str, start_line: int, end_line: int) -> str:
    lines = text.splitlines()
    return "\n".join(lines[max(0, start_line - 1):max(0, end_line)])


def value_verbs(lang: str, body: str) -> list[str]:
    rx = VALUE_VERBS.get(lang)
    if not rx:
        return []
    seen = []
    for m in re.finditer(rx, body):
        name = m.group(1)
        if name not in seen:
            seen.append(name)
    return seen


def signature_block(text: str, start_line: int, end_line: int) -> str:
    """The declaration, from its first line to the line that opens the body. Modifiers live in
    this window and nowhere else: reading a fixed character window instead is how an earlier
    extractor attributed one function's guard to the next."""
    lines = text.splitlines()
    seg = lines[max(0, start_line - 1):max(0, end_line)]
    out = []
    for ln in seg:
        out.append(ln)
        if "{" in ln:
            break
    return "\n".join(out)


def modifiers_of(block: str) -> list[str]:
    """Every token after the argument list and before the body brace that is not a language
    keyword and not a pure lock/pause. A project's own `onlyBridgeAdapter` belongs here; a
    whitelist of guard names does not, and that is why a guarded function was reported open."""
    b = re.sub(r"//[^\n]*|/\*.*?\*/", "", block, flags=re.S)
    i = b.find("(")
    if i < 0:
        return []
    depth, close = 0, -1
    for j, ch in enumerate(b[i:], i):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                close = j
                break
    if close < 0:
        return []
    tail = b[close + 1:].split("{", 1)[0]
    tail = tail.split(":", 1)[0]  # a Move/Rust return type is not a modifier
    mods = []
    for m in re.finditer(r"([A-Za-z_$][\w$]*)\s*(\([^()]*\))?", tail):
        name = m.group(1)
        if name in KW or name in SAFE_MODIFIERS:
            continue
        mods.append(re.sub(r"\s+", "", m.group(0)))
    return mods


def guard_text(sig: str, body: str, mods: list[str] | None = None) -> str:
    """The guard that demands a capability, as evidence a reader can open. A modifier beats a
    body check because it runs on every path; a body check is still evidence and is kept."""
    if mods:
        return "modifier:" + ",".join(mods)
    for chunk, src in ((sig, "signature"), (body, "body")):
        m = GUARD_TEXT.search(chunk)
        if m:
            # A guard is the whole condition, not the first comparison. The miss that produced
            # this line: RelayHub.transferFrom's `msg.sender != sender && !isOperator(...) && ...`
            # was sampled as `msg.sender !=` and classified an identity check, so a role disjunct
            # that opens the capability was invisible to cap_kind.
            frag = _enclosing_condition(chunk, m.start()) or m.group(0)
            frag = re.sub(r"\s+", " ", frag).strip()
            if len(frag) > 240:
                frag = frag[:240] + " ..."
            return f"{frag} [{src}]"
    return ""


def _enclosing_condition(text: str, pos: int) -> str:
    """The balanced `if (...)` / `require(...)` condition that contains `pos`, else ''."""
    start = max(text.rfind("if (", 0, pos), text.rfind("if(", 0, pos), text.rfind("require(", 0, pos))
    if start < 0:
        return ""
    open_at = text.find("(", start)
    depth = 0
    for i in range(open_at, min(len(text), open_at + 600)):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[open_at + 1:i]
    return ""


def param_names(sig: str) -> list[str]:
    """The parameter names of a signature, so a guard can be read against what the CALLER names."""
    open_at = sig.find("(")
    if open_at < 0:
        return []
    depth, close_at = 0, -1
    for i in range(open_at, len(sig)):
        if sig[i] == "(":
            depth += 1
        elif sig[i] == ")":
            depth -= 1
            if depth == 0:
                close_at = i
                break
    if close_at < 0:
        return []
    out = []
    for part in re.split(r",(?![^()]*\))", sig[open_at + 1:close_at]):
        tokens = re.findall(r"[A-Za-z_$][\w$]*", part)
        if len(tokens) >= 2:
            out.append(tokens[-1])
    return out


def named_disjunct(guard: str, name: str) -> bool:
    """True when a caller-named argument is compared to the same party the caller is compared to:
    `msg.sender == X || params.recipient == X` binds nobody, because the caller chooses the alias."""
    if not name:
        return False
    # The parameter may be named directly or through a member (`params.recipient`), and the
    # comparison may put it on either side. Only `==` opens a guard: `msg.sender != sender`
    # demands that the caller BE the sender (self-only), while `params.recipient == X` lets any
    # caller name X. An OR is required unless the equality is directly against the caller.
    p = rf"{re.escape(name)}(?:\.[A-Za-z_$][\w$]*)*"
    other = r"[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*"
    eq = re.search(rf"(?:{p})\s*==\s*{other}|{other}\s*==\s*(?:{p})\b", guard)
    if not eq:
        return False
    if "||" in guard:
        return True
    return bool(re.search(rf"msg\.sender\s*==\s*(?:{p})|(?:{p})\s*==\s*msg\.sender", guard))


def cap_kind(guard: str, sig: str, body: str) -> str:
    g = guard.lower()
    if not guard:
        return "self"
    m = re.search(r"&\s*(?:[a-z_]+::)*([A-Z]\w*Cap)\b", sig)
    if m:
        return "cap:" + m.group(1)
    if "has_role" in g:
        return "role:ACL"
    m = re.search(r"only([A-Za-z_]+)", guard)
    if m:
        name = m.group(1)
        return "owner" if name.lower() in ("owner", "ownable") else f"role:{name}"
    if "tx.origin" in g:
        return "eoa"
    if "hasrole" in g or "_checkrole" in g or "onlyrole" in g or "grantrole" in g:
        return "role:AccessControl"
    if "owner()" in g or "ownable" in g:
        return "owner"
    if re.search(r"admin", g):
        return "role:Admin"
    # A guard that also asks "is this caller an operator" is not an identity check: the role
    # disjunct opens the capability even when every other comparison is about msg.sender.
    # Measured miss: RelayHub.transferFrom (`msg.sender != sender && !isOperator(sender,msg.sender)
    # && erc20Views[id] != msg.sender`) was classified capability-closed from the identity branch.
    if "isoperator" in g or "_isoperator" in g or "operatorrole" in g or "operator_" in g:
        return "role:Operator"
    if "msg.sender" in g or "_msgsender" in g or "tx_context::sender" in g or "sender" in g:
        # A caller-supplied parameter on the other side of the same comparison opens the guard:
        # any address can name the party it demands. Measured miss 2026-11-26: V4Vault.liquidate
        # guards `msg.sender == loanOwner || params.recipient == loanOwner`, and the report called
        # it capability-closed, which told the arm that a permissionless liquidation needed a role.
        if any(named_disjunct(guard, p) for p in param_names(sig)):
            return "identity-open"
        return "identity"
    return "custom"


def recipient_kind(args: list[str], body: str) -> tuple[str, str]:
    """Where the value goes. A deposit to the caller is by design; a transfer to an address the
    caller names is the shape a claim needs. Heuristic, and the column says so."""
    names = []
    for a in args:
        n = re.sub(r"^.*?\b([A-Za-z_$][\w$]*)\s*$", r"\1", a.split(":")[0].strip())
        n = n.replace("*", "").replace("&", "").strip()
        if n:
            names.append(n)
    for n in names:
        if RECIPIENT_NAMES.fullmatch(n):
            if re.search(rf"(?:transfer|safeTransfer|_mint|public_transfer|transfer::transfer|transfer_from)\s*\([^;{{}}]*\b{re.escape(n)}\b", body):
                return "param", n
    mv = re.search(r"transfer::public_transfer\s*\([^,]+,\s*([A-Za-z_][\w]*)\s*\)", body)
    if mv and mv.group(1) in names:
        return "param", mv.group(1)
    if re.search(r"(?:transfer|safeTransfer|_mint|public_transfer|transfer::transfer)\s*\(\s*(?:msg\.sender|sender)\b", body):
        return "self", "caller"
    if re.search(r"\b(?:receiver|recipient|beneficiary)\b", body) and re.search(r"(?:transfer|safeTransfer|_mint)\s*\(", body):
        return "state-or-local", ""
    return "unknown", ""


def public_entry(visibility: str, sig: str, lang: str) -> bool:
    if visibility == "private":
        return False
    if lang == "move":
        return bool(re.search(r"\bpublic\s+(?:entry\s+)?fun\b|\bentry\s+fun\b", sig))
    if lang == "rust":
        return bool(re.search(r"\bpub\s+fn\b", sig))
    return bool(PUBLIC.search(sig)) or visibility == "public"


def _guarded_names(defs: list[dict], texts: dict[str, str]) -> dict[str, dict]:
    """name -> first definition that carries a guard. Used for capability FORWARDING: a setter
    that only validates and then calls `vault.setOperator(msg.sender, ...)` has no guard in its
    own body, but the capability is enforced by the callee. Reading only the caller's body is how
    a forwarded capability looks free."""
    out = {}
    for d in defs:
        if d["kind"] not in FUNCTION_KINDS:
            continue
        block = signature_block(texts[d["file"]], d["line"], d["end_line"])
        body = body_of(texts[d["file"]], d["line"], d["end_line"])
        g = guard_text(d["signature"], body, modifiers_of(block))
        if g and d["name"] not in out:
            out[d["name"]] = {"file": d["file"], "line": d["line"], "guard": g}
    return out


def grant_sites(defs: list[dict], texts: dict[str, str], kind: str,
                guarded: dict[str, dict] | None = None) -> list[dict]:
    """Every site that can hand out `kind`. `open` means the handing-out itself needs no
    capability beyond the caller's own address. Two refusals keep it honest:
      - a public `initializer` is an INIT WINDOW, not a free grant: the capability goes to the
        first caller, so it is reported as such and never banded without deployment evidence;
      - a setter that forwards to a guarded callee is CLOSED, because the callee enforces it.
    The role name comes from the guard (`onlyBridgeAdapter` -> setBridgeAdapter), so a project's
    own modifier is searched by its own name instead of being assumed trusted."""
    role = kind.split(":", 1)[1] if kind.startswith("role:") else ""
    cap_name = kind.split(":", 1)[1] if kind.startswith("cap:") else ""
    guarded = guarded or {}
    out = []
    for d in defs:
        if d["kind"] not in FUNCTION_KINDS:
            continue
        name, sig = d["name"], d["signature"]
        if re.search(r"(_for_test|_for_testing|^test_|_test$)", name):
            continue  # a test helper is not a deployment path
        if kind == "owner":
            if not re.search(r"^(transferOwnership|_transferOwnership|transfer_ownership|setOwner|changeAdmin|_changeAdmin|initialize|init|init_module)$", name):
                continue
        elif kind.startswith("role"):
            if not (re.search(r"grantRole|_grantRole|_setupRole|grant_role", name)
                    or (role and re.search(re.escape(role), name, re.I)
                        and re.search(r"^(set|add|grant|update|change|_grant|_set)", name, re.I))):
                continue
        elif kind == "init":
            if not re.search(r"initialize|init_module|^init$", name):
                continue
        elif kind == "cap":
            if not re.search(r"create|mint|new|init", name, re.I):
                continue
        if cap_name:
            own_body = body_of(texts[d["file"]], d["line"], d["end_line"])
            if not re.search(rf"\b{re.escape(cap_name)}\s*{{", own_body):
                continue
        block = signature_block(texts[d["file"]], d["line"], d["end_line"])
        if "{" not in block:
            continue  # interface / abstract declaration: a promise, not an implementation
        body = body_of(texts[d["file"]], d["line"], d["end_line"])
        mods = modifiers_of(block)
        g = guard_text(sig, body, mods)
        entry = public_entry(d["visibility"], sig, d["language"])
        init_window = bool(re.search(r"^(initialize|init|init_module)$", name)) and not g
        delegated = ""
        if entry and not g:
            for cm in re.finditer(r"(?<!emit\s)\b([A-Za-z_$][\w$]*)\s*\(", body):
                callee = guarded.get(cm.group(1))
                if callee:
                    delegated = f"{callee['file']}:{callee['line']} {cm.group(1)}"
                    break
        out.append({"file": d["file"], "line": d["line"], "name": name, "entry": entry,
                    "guard": g, "open": entry and not g and not delegated and not init_window,
                    "init_window": init_window, "delegated": delegated})
    return out


def analyse(root: Path, langs: list[str], excludes: list[str], max_bytes: int) -> dict:
    files, skipped = CB.walk(root, excludes, max_bytes)
    files = [(rel, lang, body) for rel, lang, body in files if lang in langs]
    if not files:
        CB.ref(2, f"no files of {','.join(langs)} under {root}")

    texts = {rel: body for rel, _, body in files}
    defs: list[dict] = []
    for rel, lang, body in files:
        found, _ = CB.parse_file(rel, lang, body)
        defs.extend(found)

    # Pre-compute every grant site once: the closure question is repo-wide, not per file.
    guarded = _guarded_names(defs, texts)
    grants = {kind: grant_sites(defs, texts, kind, guarded) for kind in ("owner", "role", "init", "cap")}

    # Capability closure is a CLOSURE, not one hop: OperatorCap is handed out by a function that
    # itself demands AdminCap, which a public initializer hands to its first caller. One hop would
    # call that closed. Depth is capped and loops are cut by the trail.
    memo: dict[str, list[dict]] = {}

    def candidates_for(kind: str) -> list[dict]:
        if kind in memo:
            return memo[kind]
        if kind.startswith(("role:", "cap:")):
            c = grants.get(kind) or grant_sites(defs, texts, kind, guarded)
        else:
            c = grants.get(kind, []) or grants.get("init", []) if kind in ("owner", "init") else grants.get(kind, [])
        memo[kind] = c
        return c

    def site(c: dict) -> str:
        return f"{c['file']}:{c['line']} {c['name']}"

    def resolve(kind: str, depth: int = 0, trail: tuple = ()) -> tuple[str, str, str, str]:
        if depth > 3 or kind in trail:
            return ("capability-closed", "", "not-payable", f"acquisition chain for {kind} loops or exceeds depth 3")
        if kind in ("identity", "custom", "eoa"):
            return ("capability-closed", "", "not-payable", f"guard of kind {kind} is an identity/custom check: it closes the site only if the compared symbol is not settable")
        if kind == "identity-open":
            return ("capability-open", "", "high-or-critical",
                    "the guard compares the caller to a party, but a caller-named argument satisfies the same comparison: any address can pass it")
        cands = candidates_for(kind)
        open_sites = [c for c in cands if c["open"]]
        init_windows = [c for c in cands if c["init_window"]]
        if open_sites:
            c = open_sites[0]
            return ("capability-open", site(c), "high-or-critical",
                    f"{kind} is handed out by {site(c)} with no capability of its own")
        if init_windows:
            c = init_windows[0]
            return ("capability-init-window", site(c), "no-band-without-deployment-evidence",
                    f"{kind} goes to the FIRST caller of a public initializer at {site(c)}")
        for c in cands:
            g2 = c.get("guard") or ""
            if not g2:
                continue
            k2 = cap_kind(g2, "", "")
            if k2 in ("identity", "custom", "eoa", kind):
                continue
            v2 = resolve(k2, depth + 1, trail + (kind,))
            if v2[0] in ("capability-open", "capability-init-window"):
                return (v2[0], v2[1], v2[2],
                        f"{kind} <- {site(c)} (demands {k2}); {v2[3]}")
        return ("capability-closed", "", "not-payable",
                f"{kind}: every acquisition site in this scope is itself guarded")

    rows = []
    for d in defs:
        if d["kind"] not in FUNCTION_KINDS:
            continue
        lang = d["language"]
        sig, name = d["signature"], d["name"]
        block = signature_block(texts[d["file"]], d["line"], d["end_line"])
        body = body_of(texts[d["file"]], d["line"], d["end_line"])
        verbs = value_verbs(lang, body)
        if not verbs:
            continue
        if re.search(r"\b(view|pure)\b", block):
            continue
        mods = modifiers_of(block)
        g = guard_text(sig, body, mods)
        cap = cap_kind(g, sig, body)
        entry = public_entry(d["visibility"], sig, lang)
        if d["kind"] == "constructor":
            entry = False
        recipient, recipient_name = recipient_kind(d["args"], body)
        priority = ("candidate" if recipient in ("param", "state-or-local")
                    or any(v in EXIT_VERBS for v in verbs) else "by-design")

        if g and re.search(r"tx\.origin", g):
            verdict, path, ceiling = "guard-weak", "", "high-or-critical"
            note = "tx.origin guard: an untrusted contract relays the call (EOA boundary)"
        elif not g and entry:
            verdict, path = "unprivileged", ""
            ceiling = "high-or-critical" if priority == "candidate" else "by-design-entry"
            note = ("value leaves to an address the caller names" if priority == "candidate"
                    else "public entry that moves the caller's own value")
        elif not entry:
            verdict, path, ceiling = "unknown", "", "no-band"
            note = "non-public entry: reachability not established here; use scripts/reach.py"
        else:
            verdict, path, ceiling, note = resolve(cap)

        rows.append({
            "verdict": verdict, "priority": priority, "file": d["file"], "line": d["line"],
            "function": name, "container": d["container"] or "-", "visibility": d["visibility"],
            "value_verbs": ",".join(verbs), "recipient": recipient + (f":{recipient_name}" if recipient_name else ""),
            "guard": g or "-", "capability": cap, "grant_path": path or "-",
            "band_ceiling": ceiling, "note": note, "language": lang,
        })

    tally = {}
    for r in rows:
        tally[r["verdict"]] = tally.get(r["verdict"], 0) + 1
    return {"root": str(root), "files": len(files), "definitions": len(defs),
            "sites": rows, "tally": tally, "skipped": len(skipped),
            "grants": {k: len(v) for k, v in grants.items()}}


def write_tsv(result: dict, out: Path) -> Path:
    cols = ["verdict", "file", "line", "function", "container", "visibility", "value_verbs",
            "guard", "capability", "grant_path", "band_ceiling", "note", "language"]
    out.mkdir(parents=True, exist_ok=True)
    p = out / "PRIVILEGE.tsv"
    body = "\t".join(cols) + "\n" + "\n".join(
        "\t".join(str(r.get(c, "")) for c in cols) for r in result["sites"]) + "\n"
    p.write_text(body, encoding="utf-8")
    (out / "PRIVILEGE.json").write_text(json.dumps(
        {k: result[k] for k in ("root", "files", "definitions", "tally", "skipped", "grants")}
        | {"sites": result["sites"]}, indent=1), encoding="utf-8")
    return p


def render(result: dict, out: Path) -> str:
    order = ["unprivileged", "guard-weak", "capability-open", "capability-closed", "unknown"]
    lines = [f"privilege_closure: {result['root']} — {result['files']} file(s), "
             f"{result['definitions']} definition(s), {len(result['sites'])} value exit(s)", ""]
    lines.append("verdict\tcount\tband ceiling")
    for v in order:
        if v in result["tally"]:
            ceiling = next((r["band_ceiling"] for r in result["sites"] if r["verdict"] == v), "-")
            lines.append(f"{v}\t{result['tally'][v]}\t{ceiling}")
    lines.append("")
    lines.append("grants seen: " + ", ".join(f"{k}={v}" for k, v in sorted(result["grants"].items())) if result["grants"] else "grants seen: none")
    # The three lists a reader needs: what is unprivileged in effect, what is closed, what things
    # the tool could not settle. Silence about `unknown` is how a guard detector lies.
    for label, want in (("UNPRIVILEGED (no capability)", {"unprivileged"}), ("OPEN (guard, capability reachable)", {"capability-open"}), ("WEAK GUARD", {"guard-weak"})):
        rows = [r for r in result["sites"] if r["verdict"] in want]
        lines.append("")
        lines.append(f"{label}: {len(rows)}")
        for r in rows[:12]:
            lines.append(f"  {r['file']}:{r['line']} {r['function']}  [{r['value_verbs']}]  {r['note']}")
        if len(rows) > 12:
            lines.append(f"  ... {len(rows) - 12} more in PRIVILEGE.tsv")
    unknown = [r for r in result["sites"] if r["verdict"] == "unknown"]
    lines.append("")
    lines.append(f"UNSETTLED: {len(unknown)}" + (" — each needs reach.py or a manual read, never a guessed band" if unknown else ""))
    for r in unknown[:8]:
        lines.append(f"  {r['file']}:{r['line']} {r['function']}  {r['note']}")
    closed = [r for r in result["sites"] if r["verdict"] == "capability-closed"]
    lines.append("")
    lines.append(f"CLOSED (trusted role, band ceiling not-payable): {len(closed)}")
    for r in closed[:6]:
        lines.append(f"  {r['file']}:{r['line']} {r['function']}  {r['guard']}  {r['grant_path']}")
    lines.append("")
    lines.append(f"wrote {out / 'PRIVILEGE.tsv'}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--langs", default="")
    ap.add_argument("--max-bytes", type=int, default=2_000_000)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--site", default="", help="file:line to print one site's reasoning")
    a = ap.parse_args()

    root = Path(a.root)
    if not root.is_dir():
        return CB.ref(2, f"not a directory: {root}")
    langs = [x.strip() for x in a.langs.split(",") if x.strip()] or list(TARGET_LANGS)
    result = analyse(root, langs, DEFAULT_EXCLUDES, a.max_bytes)
    out = Path(a.out)
    write_tsv(result, out)

    if a.site:
        want = a.site.split(":")
        rows = [r for r in result["sites"] if (len(want) == 1 and want[0] in r["file"])
                or (len(want) == 2 and want[0] in r["file"] and str(r["line"]) == want[1])]
        if not rows:
            return CB.ref(2, f"site not found: {a.site}")
        for r in rows:
            print(json.dumps(r, indent=1))
        return 0
    if a.json:
        print(json.dumps(result, indent=1))
    else:
        print(render(result, out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
