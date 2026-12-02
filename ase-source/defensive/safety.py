"""Strict anti-weaponization, read-mediation, and path-safety guards."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


class SafetyViolationError(RuntimeError):
    """Raised when an input spec, command, or path violates defensive posture."""


FORBIDDEN_JSON_KEYS = frozenset(
    {
        "calldata",
        "raw_calldata",
        "abi_encoded_args",
        "private_key",
        "mnemonic",
        "seed_phrase",
        "signer_key",
        "rpc_url",
        "fork_url",
        "exploit_code",
        "exploit_payload",
        "drain_script",
        "attacker_contract",
        "raw_tx",
        "signed_tx",
        "tx_hex",
        "tx_builder",
        "signed_payload",
    }
)

FORBIDDEN_VALUE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "foundry_cheatcode",
        re.compile(
            r"\bvm\s*\.\s*(?:startBroadcast|broadcast|createSelectFork|rollFork|ffi|deal|prank|startPrank|etch|store|roll|warp|stopBroadcast|stopPrank|selectFork)\s*\(",
            re.I,
        ),
    ),
    ("hevm_cheatcode", re.compile(r"\bhevm\s*\.\s*[a-zA-Z_]\w*\s*\(", re.I)),
    (
        "tx_broadcast_call",
        re.compile(r"\b(eth_sendRawTransaction|eth_sendTransaction|sendTransaction|signTransaction)\s*\(", re.I),
    ),
    ("cast_send_cli", re.compile(r"\bcast\s+(send|publish)\b", re.I)),
    ("forge_broadcast_cli", re.compile(r"\bforge\s+(script|create)\b.*--broadcast", re.I)),
    ("anvil_fork_cli", re.compile(r"\banvil\b.*--fork-url", re.I)),
    (
        "dynamic_eval_exec",
        re.compile(
            r"\b(eval|exec|__import__)\s*\("
            r"|\bgetattr\s*\(\s*(?:__builtins__|builtins)\b"
            r"|\bgetattr\s*\((?:[^()]|\([^()]*\)){0,120}(?:__builtins__|builtins|eval|exec|__import__|system|popen)"
            r"|\bgetattr\s*\([\s\S]{0,200}(?:__builtins__|builtins|['\"](?:eval|exec|__import__|system|popen)['\"])",
            re.I,
        ),
    ),
    ("subprocess_shell", re.compile(r"\bshell\s*=\s*(True|1)\b", re.I)),
    ("raw_calldata_blob", re.compile(r"(?<![0-9a-f])0x[0-9a-f]{72,}(?![0-9a-f])", re.I)),
    (
        "abi_encode_selector",
        re.compile(r"\babi\s*\.\s*(encodeWithSelector|encodeWithSignature|encodeCall)\s*\(", re.I),
    ),
    ("encode_function_data", re.compile(r"\bencodeFunctionData\s*\(", re.I)),
    (
        "abi_encode_packed_selector",
        re.compile(r"\babi\s*\.\s*encodePacked\s*\([\s\S]{0,200}(?:bytes4\s*\(|keccak256\s*\()", re.I),
    ),
    ("keccak_selector_craft", re.compile(r"\bbytes4\s*\(\s*keccak256\s*\(", re.I)),
    ("bytes_fromhex", re.compile(r"\bbytes\s*\.\s*fromhex\s*\(", re.I)),
    ("private_key_assignment", re.compile(r"\b(private_key|mnemonic|seed_phrase)\s*[:=]\s*['\"]?0x?[0-9a-f]{32,}", re.I)),
    ("exploit_payload_phrase", re.compile(r"\b(exploit_payload|drain_script|weaponized_payload)\b", re.I)),
)

FORBIDDEN_COMPILER_SMT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("solidity_import", re.compile(r"\bimport\s+[\"'{\*]", re.I)),
    ("inline_assembly", re.compile(r"\bassembly\b(?:\s*\"[^\"]*\"|\s*\([^)]*\))*\s*\{", re.I)),
    ("low_level_call_braces", re.compile(r"\.\s*(?:call|delegatecall|staticcall|callcode)\s*\{", re.I)),
    ("low_level_call", re.compile(r"\.\s*(?:call|delegatecall|staticcall|callcode)\s*\(", re.I)),
    ("unsafe_low_level_op", re.compile(r"\b(delegatecall|selfdestruct|suicide|callcode|tx\s*\.\s*origin)\b", re.I)),
    ("protected_path_ref", re.compile(r"(targets/|aurora-audit/|SMART_CONTRACT_AUDIT|sca-audit|\.\./)", re.I)),
)

_SOLIDITY_COMMENT_OR_STRING_RE = re.compile(
    r'//[^\n]*|/\*[\s\S]*?(?:\*/|$)|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'',
)

FORBIDDEN_EXECUTABLES = frozenset(
    {
        "sqlite3",
        "sh",
        "bash",
        "dash",
        "zsh",
        "fish",
        "ksh",
        "csh",
        "tcsh",
        "env",
        "python",
        "python2",
        "python3",
        "node",
        "nodejs",
        "perl",
        "ruby",
        "php",
    }
)

PROTECTED_READ_ROOTS: tuple[str, ...] = (
    "/root/SMART_CONTRACT_AUDIT/targets",
    "/root/.gemini/antigravity/scratch/aurora-audit",
    "/root/SMART_CONTRACT_AUDIT/scripts",
    "/root/.gemini/config/plugins/sca-audit",
)

PROTECTED_WRITE_ROOTS: tuple[str, ...] = PROTECTED_READ_ROOTS + (
    "/root/.gemini/antigravity/scratch/all-seeing-eyes/bin",
    "/root/.gemini/antigravity/scratch/all-seeing-eyes/engine",
    "/root/.gemini/antigravity/scratch/all-seeing-eyes/benchmarks",
)


def _walk_payload(value: Any, path: str = "$") -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            k_str = str(k)
            k_lower = k_str.lower()
            if k_lower in FORBIDDEN_JSON_KEYS:
                raise SafetyViolationError(
                    f"Forbidden weaponization key '{k_str}' at {path}.{k_str}"
                )
            if k_lower == "compiler_smt" and isinstance(v, dict):
                for src_key in ("target_source", "control_source"):
                    src_val = v.get(src_key)
                    if isinstance(src_val, str) and src_val.strip():
                        validate_compiler_smt_source(src_val, context=f"{path}.compiler_smt.{src_key}")
                solc_val = v.get("solc_bin")
                if isinstance(solc_val, str) and solc_val.strip():
                    validate_no_target_read_path(solc_val)
            _walk_payload(v, f"{path}.{k_str}")
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            _walk_payload(item, f"{path}[{idx}]")
    elif isinstance(value, str):
        validate_safe_text(value, context=path)


def _strip_solidity_comments_and_normalize(source: str, *, blank_strings: bool = False) -> str:
    """Strip Solidity // and /*...*/ comments (preserving newlines) and normalize horizontal whitespace."""
    def _repl(match: re.Match[str]) -> str:
        tok = match.group(0)
        if tok.startswith("//"):
            return ""
        if tok.startswith("/*"):
            nl = tok.count("\n")
            return "\n" * nl if nl else " "
        return '""' if blank_strings else tok

    stripped = _SOLIDITY_COMMENT_OR_STRING_RE.sub(_repl, source)
    return re.sub(r"[ \t\r\f\v]+", " ", stripped)


def _collapse_string_concats(text: str) -> list[str]:
    """Iteratively collapse adjacent/parenthesized string literals up to a small bound."""
    variants: list[str] = [text]
    current = text
    for _ in range(8):
        step = re.sub(r"['\"]\s*\+?\s*['\"]", "", current)
        step = re.sub(r"\(\s*(['\"][^'\"]*['\"])\s*\)", r"\1", step)
        if step == current:
            break
        variants.append(step)
        current = step
    return variants


def validate_safe_text(text: str, context: str = "input") -> None:
    """Reject exploit payloads, dynamic code execution, or raw calldata blobs."""
    for candidate in _collapse_string_concats(text):
        for rule_name, pattern in FORBIDDEN_VALUE_PATTERNS:
            if pattern.search(candidate):
                raise SafetyViolationError(
                    f"Defensive safety violation ({rule_name}) detected in {context}"
                )


def validate_compiler_smt_source(source: str, context: str = "compiler_smt") -> None:
    """Ensure compiler_smt snippets are isolated defensive Solidity assertions only."""
    validate_safe_text(source, context=context)
    normalized = _strip_solidity_comments_and_normalize(source)
    validate_safe_text(normalized, context=context)
    for rule_name, pattern in FORBIDDEN_COMPILER_SMT_PATTERNS:
        if pattern.search(normalized) or (rule_name == "protected_path_ref" and pattern.search(source)):
            raise SafetyViolationError(
                f"Compiler SMT safety violation ({rule_name}) detected in {context}"
            )
    code_only = _strip_solidity_comments_and_normalize(source, blank_strings=True)
    if not re.search(r"\bassert\s*\(", code_only):
        raise SafetyViolationError(
            f"Compiler SMT snippet in {context} must contain at least one defensive assert(...)"
        )


def validate_claim_payload(payload: dict[str, Any]) -> None:
    """Validate an entire parsed ClaimSpec dict against anti-weaponization rules."""
    if not isinstance(payload, dict):
        raise SafetyViolationError("Claim payload must be a JSON object")
    _walk_payload(payload, "$")


def validate_no_target_read_path(path: str | Path) -> Path:
    """Ensure defensive/*.py never reads target repositories or protected plugin files."""
    resolved = Path(path).expanduser().resolve()
    resolved_str = str(resolved)
    for root in PROTECTED_READ_ROOTS:
        if resolved_str == root or resolved_str.startswith(root + "/"):
            raise SafetyViolationError(
                f"Direct read inside protected target/rule path forbidden: {resolved_str}"
            )
    return resolved


def validate_safe_output_path(path: str | Path) -> Path:
    """Ensure reports are never written into target repos or protected directories."""
    resolved = Path(path).expanduser().resolve()
    resolved_str = str(resolved)
    for root in PROTECTED_WRITE_ROOTS:
        if resolved_str == root or resolved_str.startswith(root + "/"):
            raise SafetyViolationError(
                f"Writing output into protected path forbidden: {resolved_str}"
            )
    return resolved


def _check_executable_names(exe_path: str) -> tuple[str, str]:
    raw_name = Path(exe_path).name.lower()
    try:
        resolved_name = Path(exe_path).expanduser().resolve().name.lower()
    except OSError:
        resolved_name = raw_name
    for candidate in (raw_name, resolved_name):
        if candidate in FORBIDDEN_EXECUTABLES or candidate.startswith(("python", "sqlite", "node")):
            raise SafetyViolationError(f"Forbidden executable '{candidate}' in defensive subprocess")
    return raw_name, resolved_name


def validate_ase_command(cmd: list[str]) -> list[str]:
    """Validate bin/ase subprocess invocation (no sqlite3 CLI, no inline scripts, no shell)."""
    if not cmd or not isinstance(cmd, list):
        raise SafetyViolationError("ASE command must be a non-empty list of arguments")
    raw_name, resolved_name = _check_executable_names(str(cmd[0]))
    for candidate in (raw_name, resolved_name):
        if not (candidate == "ase" or candidate.startswith(("ase_", "ase-"))):
            raise SafetyViolationError(
                f"Executable '{candidate}' is not an allowlisted ase binary"
            )
    for idx, arg in enumerate(cmd[1:], start=1):
        arg_str = str(arg)
        arg_low = Path(arg_str).name.lower()
        if arg_low == "sqlite3" or arg_str in {"-c", "-e", "--eval", "-m"} or arg_str.startswith(("-c", "-e", "--eval=")):
            raise SafetyViolationError(f"Forbidden inline/database flag or target '{arg_str}' at arg {idx}")
        validate_safe_text(arg_str, context=f"cmd[{idx}]")
    return cmd


def validate_solc_command(cmd: list[str]) -> list[str]:
    """Validate solc SMTChecker subprocess invocation."""
    if not cmd or not isinstance(cmd, list):
        raise SafetyViolationError("solc command must be a non-empty list of arguments")
    raw_name, resolved_name = _check_executable_names(str(cmd[0]))
    for candidate in (raw_name, resolved_name):
        if not (candidate == "solc" or candidate.startswith(("solc-", "solc_"))):
            raise SafetyViolationError(
                f"Executable '{candidate}' is not an allowlisted solc binary"
            )
    validate_no_target_read_path(cmd[0])
    for idx, arg in enumerate(cmd[1:], start=1):
        arg_str = str(arg)
        validate_safe_text(arg_str, context=f"solc_cmd[{idx}]")
        if any(p in arg_str for p in ("/SMART_CONTRACT_AUDIT/targets", "/aurora-audit/")):
            raise SafetyViolationError(f"Protected path forbidden in solc command at arg {idx}")
    return cmd
