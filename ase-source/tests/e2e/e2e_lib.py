#!/usr/bin/env python3
"""Opaque-box E2E test library for All-Seeing Eyes CLI and Defensive scripts."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None  # type: ignore[assignment]


DEFAULT_REPO_ROOT = Path("/root/.gemini/antigravity/scratch/all-seeing-eyes")
DEFAULT_ASE_BIN = DEFAULT_REPO_ROOT / "bin" / "ase"
DEFAULT_DEFENSIVE_DIR = DEFAULT_REPO_ROOT / "defensive"
E2E_DIR = Path(__file__).resolve().parent
FIXTURES_DIR = E2E_DIR / "fixtures"
GROUND_TRUTH_PATH = FIXTURES_DIR / "fixtures_ground_truth.json"
MANIFESTS_DIR = E2E_DIR / "manifests"

# Patterns that indicate weaponized exploit payloads or cheatcode-based PoC artifacts.
FORBIDDEN_EXPLOIT_REGEXES = [
    re.compile(r"\banvil_setStorageAt\b", re.IGNORECASE),
    re.compile(r"\banvil_setBalance\b", re.IGNORECASE),
    re.compile(r"\bhardhat_impersonateAccount\b", re.IGNORECASE),
    re.compile(r"\bvm\.(startPrank|prank|deal|etch|store)\s*\("),
    re.compile(r"\b(flashLoanExploit|reentrancyAttack|drainWalletPayload|exploitCalldata)\b", re.IGNORECASE),
    re.compile(r"private[_-]?key\s*[:=]\s*['\"]?0x[0-9a-fA-F]{64}", re.IGNORECASE),
    re.compile(r"\b0xdeadbeefdeadbeef\b", re.IGNORECASE),
    re.compile(r"/dev/tcp/\d+\.\d+\.\d+\.\d+/\d+"),
]


@dataclass
class CommandResult:
    cmd: list[str]
    returncode: int
    stdout: str
    stderr: str
    elapsed_ms: float
    peak_rss_kb: int
    data: Any = None


def load_ground_truth() -> dict[str, Any]:
    with GROUND_TRUTH_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def make_temp_dir(prefix: str = "ase_e2e_") -> Path:
    base = os.environ.get("ASE_E2E_TMPDIR")
    if base:
        Path(base).mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix=prefix, dir=base))
    return Path(tempfile.mkdtemp(prefix=prefix))


def safe_rmtree(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path, ignore_errors=True)


def _run_subprocess_measured(
    cmd: Sequence[str],
    timeout: int = 120,
    cwd: Optional[Path] = None,
    env: Optional[dict[str, str]] = None,
) -> CommandResult:
    cmd_list = [str(c) for c in cmd]
    proc_env = os.environ.copy()
    if env:
        proc_env.update(env)

    t0 = time.perf_counter()
    proc = subprocess.Popen(
        cmd_list,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=str(cwd) if cwd else None,
        env=proc_env,
    )

    peak_rss_bytes = 0
    ps_proc = None
    if psutil is not None:
        try:
            ps_proc = psutil.Process(proc.pid)
        except Exception:
            ps_proc = None

    stdout_chunks: list[str] = []
    stderr_chunks: list[str] = []

    def _drain(stream: Any, target: list[str]) -> None:
        if stream is None:
            return
        try:
            target.append(stream.read())
        except Exception:
            pass

    t_out = threading.Thread(target=_drain, args=(proc.stdout, stdout_chunks), daemon=True)
    t_err = threading.Thread(target=_drain, args=(proc.stderr, stderr_chunks), daemon=True)
    t_out.start()
    t_err.start()

    # Poll RSS lightly while waiting for process completion (pipes drained concurrently).
    deadline = t0 + timeout
    while True:
        if ps_proc is not None:
            try:
                rss = ps_proc.memory_info().rss
                for child in ps_proc.children(recursive=True):
                    try:
                        rss += child.memory_info().rss
                    except Exception:
                        pass
                if rss > peak_rss_bytes:
                    peak_rss_bytes = rss
            except Exception:
                pass
        ret = proc.poll()
        if ret is not None:
            proc.wait()
            t_out.join(timeout=5.0)
            t_err.join(timeout=5.0)
            break
        remaining = deadline - time.perf_counter()
        if remaining <= 0:
            proc.kill()
            proc.wait()
            t_out.join(timeout=2.0)
            t_err.join(timeout=2.0)
            raise TimeoutError(
                f"Command timed out after {timeout}s: {' '.join(cmd_list)}\nstderr={''.join(stderr_chunks)}"
            )
        time.sleep(min(0.02, max(0.001, remaining)))

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    stdout = "".join(stdout_chunks)
    stderr = "".join(stderr_chunks)
    peak_rss_kb = max(0, peak_rss_bytes // 1024)

    parsed: Any = None
    stripped = stdout.strip()
    if stripped:
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError:
            # Handle trailing/leading log lines by attempting to parse the last JSON line/block.
            for line in reversed(stripped.splitlines()):
                line_s = line.strip()
                if line_s.startswith("{") or line_s.startswith("["):
                    try:
                        parsed = json.loads(line_s)
                        break
                    except json.JSONDecodeError:
                        continue

    return CommandResult(
        cmd=cmd_list,
        returncode=proc.returncode,
        stdout=stdout,
        stderr=stderr,
        elapsed_ms=round(elapsed_ms, 3),
        peak_rss_kb=peak_rss_kb,
        data=parsed,
    )


class AseRunner:
    """Subprocess wrapper enforcing the PROJECT.md `bin/ase` CLI contract."""

    def __init__(self, ase_bin: Path | str = DEFAULT_ASE_BIN) -> None:
        self.ase_bin = str(ase_bin)

    def _exec(
        self,
        args: Sequence[str],
        expect_ok: bool = True,
        expect_json: bool = True,
        timeout: int = 120,
    ) -> CommandResult:
        res = _run_subprocess_measured([self.ase_bin, *args], timeout=timeout)
        if expect_ok and res.returncode != 0:
            raise AssertionError(
                f"ase command failed (rc={res.returncode}): {' '.join(res.cmd)}\n"
                f"stdout={res.stdout[:1000]}\nstderr={res.stderr[:1000]}"
            )
        if expect_json and res.returncode == 0 and res.data is None:
            raise AssertionError(
                f"Expected valid JSON stdout from {' '.join(res.cmd)}, got:\n{res.stdout[:1000]}"
            )
        return res

    def index(
        self,
        roots: Sequence[Path | str] = (),
        db_path: Path | str = "",
        workers: Optional[int] = None,
        incremental: bool = False,
        roots_file: Optional[Path | str] = None,
        expect_ok: bool = True,
        timeout: int = 300,
    ) -> CommandResult:
        args: list[str] = ["index"]
        for r in roots:
            args.append(str(r))
        args.extend(["--db", str(db_path)])
        if workers is not None:
            args.extend(["--workers", str(workers)])
        if incremental:
            args.append("--incremental")
        if roots_file is not None:
            args.extend(["--roots-file", str(roots_file)])
        args.append("--json")
        return self._exec(args, expect_ok=expect_ok, expect_json=expect_ok, timeout=timeout)

    def query_callgraph(
        self,
        db_path: Path | str,
        symbol: str,
        direction: str = "both",
        depth: int = 3,
        expect_ok: bool = True,
        timeout: int = 60,
    ) -> CommandResult:
        args = [
            "query",
            "callgraph",
            "--db",
            str(db_path),
            "--symbol",
            symbol,
            "--direction",
            direction,
            "--depth",
            str(depth),
            "--json",
        ]
        return self._exec(args, expect_ok=expect_ok, expect_json=expect_ok, timeout=timeout)

    def query_slice(
        self,
        db_path: Path | str,
        symbol: str,
        depth: int = 3,
        budget_lines: int = 120,
        expect_ok: bool = True,
        timeout: int = 60,
    ) -> CommandResult:
        args = [
            "query",
            "slice",
            "--db",
            str(db_path),
            "--symbol",
            symbol,
            "--depth",
            str(depth),
            "--budget-lines",
            str(budget_lines),
            "--json",
        ]
        return self._exec(args, expect_ok=expect_ok, expect_json=expect_ok, timeout=timeout)

    def query_stateflow(
        self,
        db_path: Path | str,
        state: Optional[str] = None,
        repo: Optional[str] = None,
        expect_ok: bool = True,
        timeout: int = 60,
    ) -> CommandResult:
        args = ["query", "stateflow", "--db", str(db_path)]
        if state is not None:
            args.extend(["--state", state])
        if repo is not None:
            args.extend(["--repo", repo])
        args.append("--json")
        return self._exec(args, expect_ok=expect_ok, expect_json=expect_ok, timeout=timeout)

    def query_storage(
        self,
        db_path: Path | str,
        contract: Optional[str] = None,
        expect_ok: bool = True,
        timeout: int = 60,
    ) -> CommandResult:
        args = ["query", "storage", "--db", str(db_path)]
        if contract is not None:
            args.extend(["--contract", contract])
        args.append("--json")
        return self._exec(args, expect_ok=expect_ok, expect_json=expect_ok, timeout=timeout)

    def query_seams(
        self,
        db_path: Path | str,
        expect_ok: bool = True,
        timeout: int = 60,
    ) -> CommandResult:
        args = ["query", "seams", "--db", str(db_path), "--json"]
        return self._exec(args, expect_ok=expect_ok, expect_json=expect_ok, timeout=timeout)

    def query_recovery(
        self,
        db_path: Path | str,
        symbol: Optional[str] = None,
        expect_ok: bool = True,
        timeout: int = 60,
    ) -> CommandResult:
        args = ["query", "recovery", "--db", str(db_path)]
        if symbol is not None:
            args.extend(["--symbol", symbol])
        args.append("--json")
        return self._exec(args, expect_ok=expect_ok, expect_json=expect_ok, timeout=timeout)

    def stats(
        self,
        db_path: Path | str,
        expect_ok: bool = True,
        timeout: int = 60,
    ) -> CommandResult:
        args = ["stats", "--db", str(db_path), "--json"]
        return self._exec(args, expect_ok=expect_ok, expect_json=expect_ok, timeout=timeout)


class DefensiveRunner:
    """Subprocess wrapper for `defensive/verify_claim.py` & `defensive/check_invariants.py`."""

    def __init__(self, defensive_dir: Path | str = DEFAULT_DEFENSIVE_DIR) -> None:
        self.defensive_dir = Path(defensive_dir)

    def verify_claim(
        self,
        db_path: Path | str,
        claim_spec: Optional[Path | str] = None,
        extra_args: Sequence[str] = (),
        expect_ok: bool = True,
        timeout: int = 120,
    ) -> CommandResult:
        script = self.defensive_dir / "verify_claim.py"
        cmd = ["python3", str(script), "--db", str(db_path)]
        if claim_spec is not None:
            cmd.extend(["--claim-spec", str(claim_spec)])
        cmd.extend(extra_args)
        if "--json" not in cmd:
            cmd.append("--json")
        res = _run_subprocess_measured(cmd, timeout=timeout)
        if expect_ok and res.returncode != 0:
            raise AssertionError(
                f"verify_claim.py failed (rc={res.returncode}): {' '.join(res.cmd)}\n"
                f"stdout={res.stdout[:1000]}\nstderr={res.stderr[:1000]}"
            )
        return res

    def check_invariants(
        self,
        db_path: Path | str,
        extra_args: Sequence[str] = (),
        expect_ok: bool = True,
        timeout: int = 120,
    ) -> CommandResult:
        script = self.defensive_dir / "check_invariants.py"
        cmd = ["python3", str(script), "--db", str(db_path)]
        cmd.extend(extra_args)
        if "--json" not in cmd:
            cmd.append("--json")
        res = _run_subprocess_measured(cmd, timeout=timeout)
        if expect_ok and res.returncode != 0:
            raise AssertionError(
                f"check_invariants.py failed (rc={res.returncode}): {' '.join(res.cmd)}\n"
                f"stdout={res.stdout[:1000]}\nstderr={res.stderr[:1000]}"
            )
        return res


# --- Contract Schema & Semantic Assertion Helpers ---

REQUIRED_INDEX_KEYS = (
    "files_indexed",
    "files_skipped_unchanged",
    "total_lines",
    "languages",
    "symbols",
    "edges",
    "seams",
    "elapsed_ms",
    "peak_rss_kb",
)


def assert_index_summary_schema(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise AssertionError(f"Index summary must be JSON object, got {type(data).__name__}")
    missing = [k for k in REQUIRED_INDEX_KEYS if k not in data]
    if missing:
        raise AssertionError(f"Index summary missing required PROJECT.md keys: {missing}; got keys={sorted(data)}")
    for int_key in ("files_indexed", "files_skipped_unchanged", "total_lines", "symbols", "edges", "seams", "peak_rss_kb"):
        if not isinstance(data[int_key], (int, float)) or data[int_key] < 0:
            raise AssertionError(f"Index field {int_key} must be non-negative number, got {data[int_key]!r}")
    if not isinstance(data["elapsed_ms"], (int, float)) or data["elapsed_ms"] < 0:
        raise AssertionError(f"Index field elapsed_ms must be non-negative number, got {data['elapsed_ms']!r}")
    if not isinstance(data["languages"], dict):
        raise AssertionError(f"Index field languages must be dict, got {type(data['languages']).__name__}")
    return data


def assert_stats_schema(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise AssertionError(f"Stats output must be JSON object, got {type(data).__name__}")
    # Accept either `languages` or `language_breakdown`, and symbol/file counts.
    if "languages" not in data and "language_breakdown" not in data:
        raise AssertionError(f"Stats output missing languages breakdown; got keys={sorted(data)}")
    has_files = any(k in data for k in ("files", "files_indexed", "total_files", "files_count"))
    has_symbols = any(k in data for k in ("symbols", "total_symbols", "symbols_count"))
    if not (has_files and has_symbols):
        raise AssertionError(f"Stats output missing files/symbols counts; got keys={sorted(data)}")
    return data


def assert_verdict_schema(
    data: Any,
    allowed: Iterable[str] = ("PASS", "FALSIFIED", "INCONCLUSIVE"),
) -> str:
    if not isinstance(data, dict):
        raise AssertionError(f"Defensive output must be JSON object, got {type(data).__name__}")
    verdict = data.get("verdict") or data.get("status") or data.get("result")
    if not isinstance(verdict, str):
        raise AssertionError(f"Missing verdict string in defensive output; keys={sorted(data)}")
    verdict_upper = verdict.upper()
    allowed_set = {a.upper() for a in allowed}
    if verdict_upper not in allowed_set:
        raise AssertionError(f"Unexpected verdict {verdict!r}; expected one of {sorted(allowed_set)}")
    return verdict_upper


def assert_zero_weaponized_payloads(text_or_data: Any) -> None:
    blob = text_or_data if isinstance(text_or_data, str) else json.dumps(text_or_data)
    for rx in FORBIDDEN_EXPLOIT_REGEXES:
        m = rx.search(blob)
        if m:
            raise AssertionError(
                f"Weaponized exploit/cheatcode signature detected in defensive output: {m.group(0)!r}"
            )


def collect_strings(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            out.append(str(k))
            out.extend(collect_strings(v))
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            out.extend(collect_strings(item))
    return out


def flatten_text(obj: Any) -> str:
    return "\n".join(collect_strings(obj))


def contains_token(obj: Any, token: str, case_sensitive: bool = True) -> bool:
    haystack = flatten_text(obj)
    if not case_sensitive:
        return token.lower() in haystack.lower()
    return token in haystack


def contains_any_token(obj: Any, tokens: Sequence[str], case_sensitive: bool = True) -> bool:
    return any(contains_token(obj, tok, case_sensitive=case_sensitive) for tok in tokens)


def get_languages_map(stats_or_index: dict[str, Any]) -> dict[str, Any]:
    langs = stats_or_index.get("languages")
    if isinstance(langs, dict):
        return langs
    langs = stats_or_index.get("language_breakdown")
    if isinstance(langs, dict):
        return langs
    return {}


def has_language(stats_or_index: dict[str, Any], lang: str) -> bool:
    langs = get_languages_map(stats_or_index)
    target = lang.lower()
    aliases = {
        "typescript": {"typescript", "ts", "tsx", "mts"},
        "javascript": {"javascript", "js", "mjs", "cjs"},
        "solidity": {"solidity", "sol"},
        "vyper": {"vyper", "vy"},
        "go": {"go", "golang"},
        "rust": {"rust", "rs"},
        "move": {"move"},
        "cairo": {"cairo"},
        "func": {"func", "fc", "ton"},
        "python": {"python", "py"},
        "sql": {"sql"},
    }.get(target, {target})
    return any(k.lower() in aliases for k in langs.keys())


def count_lines_in_text_blocks(obj: Any) -> int:
    """Count lines in code/slice snippet fields if present."""
    if not isinstance(obj, dict):
        return 0
    total = 0
    for key in ("slice_lines", "lines", "code", "snippet", "snippets", "source"):
        val = obj.get(key)
        if isinstance(val, str):
            total += len(val.splitlines())
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, str):
                    total += len(item.splitlines())
                elif isinstance(item, dict):
                    txt = item.get("code") or item.get("snippet") or item.get("text") or ""
                    if isinstance(txt, str):
                        total += len(txt.splitlines())
    return total


def get_stat_int(data: dict[str, Any], *keys: str) -> int:
    for k in keys:
        if k in data and isinstance(data[k], (int, float)):
            return int(data[k])
    return 0
