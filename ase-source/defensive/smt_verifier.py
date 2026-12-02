"""Bounded Z3 SMT abstract state-transition & negative-control prover,
with optional `solc-0.8.30` Z3 BMC/CHC SMTChecker compiler mode.

Uses Python `ast.parse(..., mode="eval")` over a strict mathematical AST subset—
zero `eval()` or `exec()` calls. Gracefully degrades if `z3-solver` or
`solc-0.8.30` is absent or times out.
"""

from __future__ import annotations

import ast
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from defensive.models import (
    DEFAULT_BMC_TIMEOUT_MS,
    DEFAULT_CHC_TIMEOUT_MS,
    AbstractModelSpec,
    CompilerSmtSpec,
    SmtResult,
)
from defensive.safety import (
    _strip_solidity_comments_and_normalize,
    validate_compiler_smt_source,
    validate_solc_command,
)

try:
    import z3  # type: ignore

    Z3_AVAILABLE = True
except ImportError:  # pragma: no cover
    z3 = None
    Z3_AVAILABLE = False


class FormulaParseError(ValueError):
    """Raised when an abstract_model formula uses unsupported or invalid syntax."""


_BITVEC_RE = re.compile(r"^BitVec\(\s*(\d+)\s*\)$")
_COUNTEREXAMPLE_KV_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(-?\d+|true|false|0x[0-9a-fA-F]+)\s*$")
_LOOP_CONSTRUCT_RE = re.compile(r"\b(?:for|while)\s*\(|\bdo\s*\{")


def _has_solidity_loop(source: str) -> bool:
    """Detect loop constructs in Solidity source after stripping comments and string literals."""
    code_only = _strip_solidity_comments_and_normalize(source, blank_strings=True)
    return _LOOP_CONSTRUCT_RE.search(code_only) is not None


def _declare_var(name: str, sort_str: str) -> Any:
    s = sort_str.strip()
    if s == "Int":
        return z3.Int(name)
    if s == "Bool":
        return z3.Bool(name)
    if s == "Real":
        return z3.Real(name)
    m = _BITVEC_RE.match(s)
    if m:
        bits = int(m.group(1))
        if bits < 1 or bits > 512:
            raise FormulaParseError(f"BitVec width out of bounds (1..512): {bits}")
        return z3.BitVec(name, bits)
    raise FormulaParseError(f"Unsupported Z3 variable sort '{sort_str}' for '{name}'")


def _compile_ast(node: ast.AST, env: dict[str, Any]) -> Any:
    if isinstance(node, ast.Expression):
        return _compile_ast(node.body, env)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            return z3.BoolVal(node.value)
        if isinstance(node.value, int):
            return node.value
        raise FormulaParseError(f"Unsupported constant type: {type(node.value).__name__}")

    if isinstance(node, ast.Name):
        if node.id == "True":
            return z3.BoolVal(True)
        if node.id == "False":
            return z3.BoolVal(False)
        if node.id in env:
            return env[node.id]
        raise FormulaParseError(f"Undeclared symbol '{node.id}' in abstract_model")

    if isinstance(node, ast.UnaryOp):
        operand = _compile_ast(node.operand, env)
        if isinstance(node.op, ast.Not):
            return z3.Not(operand)
        if isinstance(node.op, ast.USub):
            return -operand
        if isinstance(node.op, ast.UAdd):
            return +operand
        raise FormulaParseError(f"Unsupported unary op: {type(node.op).__name__}")

    if isinstance(node, ast.BoolOp):
        vals = [_compile_ast(v, env) for v in node.values]
        if isinstance(node.op, ast.And):
            return z3.And(*vals)
        if isinstance(node.op, ast.Or):
            return z3.Or(*vals)
        raise FormulaParseError(f"Unsupported bool op: {type(node.op).__name__}")

    if isinstance(node, ast.BinOp):
        left = _compile_ast(node.left, env)
        right = _compile_ast(node.right, env)
        op = node.op
        if isinstance(op, ast.Add):
            return left + right
        if isinstance(op, ast.Sub):
            return left - right
        if isinstance(op, ast.Mult):
            return left * right
        if isinstance(op, ast.FloorDiv):
            if isinstance(right, int) and right == 0:
                raise FormulaParseError("Division by zero in abstract_model")
            if isinstance(left, int) and isinstance(right, int):
                return left // right
            return left / right
        if isinstance(op, ast.Div):
            if isinstance(right, int) and right == 0:
                raise FormulaParseError("Division by zero in abstract_model")
            if isinstance(left, int) and isinstance(right, int):
                return z3.IntVal(left) / z3.IntVal(right)
            return left / right
        if isinstance(op, ast.Mod):
            if isinstance(right, int) and right == 0:
                raise FormulaParseError("Modulo by zero in abstract_model")
            return left % right
        if isinstance(op, ast.BitAnd):
            return left & right
        if isinstance(op, ast.BitOr):
            return left | right
        if isinstance(op, ast.BitXor):
            return left ^ right
        if isinstance(op, ast.LShift):
            return left << right
        if isinstance(op, ast.RShift):
            return left >> right
        raise FormulaParseError(f"Unsupported binary op: {type(op).__name__}")

    if isinstance(node, ast.Compare):
        left = _compile_ast(node.left, env)
        clauses: list[Any] = []
        for op, comp in zip(node.ops, node.comparators):
            right = _compile_ast(comp, env)
            if isinstance(op, ast.Eq):
                clauses.append(left == right)
            elif isinstance(op, ast.NotEq):
                clauses.append(left != right)
            elif isinstance(op, ast.Lt):
                clauses.append(left < right)
            elif isinstance(op, ast.LtE):
                clauses.append(left <= right)
            elif isinstance(op, ast.Gt):
                clauses.append(left > right)
            elif isinstance(op, ast.GtE):
                clauses.append(left >= right)
            else:
                raise FormulaParseError(f"Unsupported comparison op: {type(op).__name__}")
            left = right
        return clauses[0] if len(clauses) == 1 else z3.And(*clauses)

    if isinstance(node, ast.IfExp):
        test = _compile_ast(node.test, env)
        body = _compile_ast(node.body, env)
        orelse = _compile_ast(node.orelse, env)
        return z3.If(test, body, orelse)

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.keywords:
            raise FormulaParseError("Only simple whitelisted function calls without keywords are allowed")
        fname = node.func.id
        args = [_compile_ast(arg, env) for arg in node.args]
        if fname in {"And", "and_"}:
            return z3.And(*args)
        if fname in {"Or", "or_"}:
            return z3.Or(*args)
        if fname in {"Not", "not_"} and len(args) == 1:
            return z3.Not(args[0])
        if fname == "Implies" and len(args) == 2:
            return z3.Implies(args[0], args[1])
        if fname in {"If", "ite"} and len(args) == 3:
            return z3.If(args[0], args[1], args[2])
        if fname == "Distinct" and len(args) >= 2:
            return z3.Distinct(*args)
        if fname == "abs" and len(args) == 1:
            return z3.If(args[0] >= 0, args[0], -args[0])
        if fname == "min" and len(args) == 2:
            return z3.If(args[0] <= args[1], args[0], args[1])
        if fname == "max" and len(args) == 2:
            return z3.If(args[0] >= args[1], args[0], args[1])
        if fname == "ULT" and len(args) == 2:
            return z3.ULT(args[0], args[1])
        if fname == "ULE" and len(args) == 2:
            return z3.ULE(args[0], args[1])
        if fname == "UGT" and len(args) == 2:
            return z3.UGT(args[0], args[1])
        if fname == "UGE" and len(args) == 2:
            return z3.UGE(args[0], args[1])
        raise FormulaParseError(f"Unsupported or invalid arity for helper '{fname}'")

    raise FormulaParseError(f"Disallowed AST node '{type(node).__name__}'")


def compile_formula(expr: str, env: dict[str, Any]) -> Any:
    """Safely parse and compile a mathematical formula string into a Z3 expression."""
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise FormulaParseError(f"Invalid formula syntax '{expr}': {exc}") from exc
    z3_exceptions = (ZeroDivisionError, ValueError, TypeError, OverflowError, ArithmeticError)
    if Z3_AVAILABLE and z3 is not None:
        z3_exceptions = z3_exceptions + (z3.Z3Exception,)
    try:
        compiled = _compile_ast(tree, env)
        if isinstance(compiled, bool):
            return z3.BoolVal(compiled)
        return compiled
    except FormulaParseError:
        raise
    except z3_exceptions as exc:
        raise FormulaParseError(f"Invalid formula expression '{expr}': {exc}") from exc


def _extract_model(model: Any, env: dict[str, Any]) -> dict[str, Any]:
    witness: dict[str, Any] = {}
    for name, sym in sorted(env.items()):
        val = model.eval(sym, model_completion=True)
        if z3.is_bool(val):
            witness[name] = z3.is_true(val)
        elif z3.is_int_value(val):
            witness[name] = val.as_long()
        elif z3.is_bv_value(val):
            witness[name] = val.as_long()
        else:
            witness[name] = str(val)
    return witness


def _check_transition(
    *,
    env: dict[str, Any],
    preconditions: list[str],
    transitions: list[str],
    invariant: str,
    timeout_ms: int,
) -> tuple[str, dict[str, Any]]:
    solver = z3.Solver()
    solver.set("timeout", timeout_ms)
    try:
        for cond in preconditions:
            solver.add(compile_formula(cond, env))
        for step in transitions:
            solver.add(compile_formula(step, env))
        inv_expr = compile_formula(invariant, env)
        solver.add(z3.Not(inv_expr))
        res = solver.check()
    except FormulaParseError:
        raise
    except (ZeroDivisionError, ValueError, TypeError, OverflowError, ArithmeticError, z3.Z3Exception) as exc:
        raise FormulaParseError(f"Z3 constraint construction error: {exc}") from exc

    if res == z3.sat:
        return "SAT", _extract_model(solver.model(), env)
    if res == z3.unsat:
        return "UNSAT", {}
    return "UNKNOWN", {}


def _wrap_solidity_snippet(source: str) -> str:
    stripped = source.strip()
    if "pragma solidity" in stripped:
        return stripped + "\n"
    return "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.30;\n\n" + stripped + "\n"


def _parse_solc_counterexample(output: str) -> dict[str, Any]:
    witness: dict[str, Any] = {}
    in_ce = False
    for line in output.splitlines():
        if "Counterexample:" in line:
            in_ce = True
            continue
        if in_ce:
            if line.startswith("Note:") or line.startswith("Warning:") or line.startswith("Info:") or "-->" in line or "Transaction trace:" in line:
                if witness:
                    break
                continue
            m = _COUNTEREXAMPLE_KV_RE.match(line)
            if m:
                k, raw_v = m.group(1), m.group(2)
                if raw_v == "true":
                    witness[k] = True
                elif raw_v == "false":
                    witness[k] = False
                elif raw_v.startswith("0x"):
                    witness[k] = int(raw_v, 16)
                else:
                    witness[k] = int(raw_v)
            elif witness and not line.strip():
                break
    return witness


def _run_solc_snippet(
    source: str,
    *,
    engine: str,
    timeout_ms: int,
    solc_bin: Path,
    context_label: str,
) -> tuple[str, dict[str, Any], str]:
    validate_compiler_smt_source(source, context=context_label)
    wrapped = _wrap_solidity_snippet(source)
    with tempfile.TemporaryDirectory() as tmpdir:
        sol_path = Path(tmpdir) / "PropertyCheck.sol"
        sol_path.write_text(wrapped, encoding="utf-8")
        cmd = validate_solc_command(
            [
                str(solc_bin),
                "--model-checker-engine",
                engine,
                "--model-checker-solvers",
                "z3",
                "--model-checker-targets",
                "assert",
                "--model-checker-timeout",
                str(timeout_ms),
                "--model-checker-show-proved-safe",
                "--model-checker-show-unproved",
                str(sol_path),
            ]
        )
        try:
            proc = subprocess.run(
                cmd,
                shell=False,
                check=False,
                capture_output=True,
                text=True,
                timeout=max(5.0, (timeout_ms / 1000.0) + 10.0),
            )
        except subprocess.TimeoutExpired:
            return "UNKNOWN", {}, f"solc SMTChecker timed out after {timeout_ms}ms"
        except OSError as exc:
            return "UNKNOWN", {}, f"Failed executing solc SMTChecker: {exc}"

    combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    if proc.returncode != 0 or "\nError:" in ("\n" + combined):
        first_err = next((ln for ln in combined.splitlines() if "Error:" in ln), combined[:200])
        return "UNKNOWN", {}, f"solc compilation/SMT error: {first_err}"

    if "Assertion violation happens here" in combined:
        witness = _parse_solc_counterexample(combined)
        return "SAT", witness, "Assertion violation counterexample found"
    if "might happen here" in combined or "could not be proved" in combined or "solver timed out" in combined.lower():
        return "UNKNOWN", {}, "solc SMTChecker assertion unproved/timeout"
    if "proved safe" in combined or "Assertion violation check is safe" in combined:
        if engine == "bmc" and _has_solidity_loop(source):
            return (
                "UNKNOWN",
                {},
                "BMC bounded 1-iteration loop cannot prove unbounded safety; use CHC",
            )
        return "UNSAT", {}, "All assertions proved safe"
    return "UNKNOWN", {}, "solc SMTChecker emitted no decisive verification condition"


def _select_solc_engine(requested: str, source: str) -> tuple[str, bool]:
    """Select solc SMTChecker engine; escalate loop-bearing BMC/auto snippets to CHC."""
    has_loop = _has_solidity_loop(source)
    if requested == "auto":
        return ("chc" if has_loop else "bmc"), has_loop
    if requested == "bmc" and has_loop:
        return "chc", True
    return requested, False


def verify_compiler_smt(compiler_spec: CompilerSmtSpec | None) -> SmtResult:
    """Run optional `solc-0.8.30` Z3 BMC/CHC SMTChecker over isolated defensive Solidity snippets."""
    if compiler_spec is None:
        return SmtResult(
            available=False,
            target_sat="SKIPPED",
            control_sat="SKIPPED",
            details="No compiler_smt supplied",
            backend="solc_smtchecker",
        )

    validate_compiler_smt_source(compiler_spec.target_source, context="compiler_smt.target_source")
    if compiler_spec.control_source:
        validate_compiler_smt_source(compiler_spec.control_source, context="compiler_smt.control_source")

    target_engine, target_escalated = _select_solc_engine(
        compiler_spec.engine, compiler_spec.target_source
    )
    if compiler_spec.control_source:
        control_engine, control_escalated = _select_solc_engine(
            compiler_spec.engine, compiler_spec.control_source
        )
    else:
        control_engine, control_escalated = target_engine, False

    if "chc" in {target_engine, control_engine}:
        backend_name = "solc_smtchecker_chc"
    else:
        backend_name = f"solc_smtchecker_{target_engine}"

    solc_path = Path(compiler_spec.solc_bin).expanduser()
    if not solc_path.exists():
        return SmtResult(
            available=False,
            target_sat="SKIPPED",
            control_sat="SKIPPED",
            details=f"solc binary unavailable at {solc_path}; compiler SMT check skipped",
            backend=backend_name,
        )

    effective_timeout_ms = compiler_spec.timeout_ms
    if (
        not compiler_spec.timeout_explicit
        and "chc" in {target_engine, control_engine}
        and compiler_spec.timeout_ms == DEFAULT_BMC_TIMEOUT_MS
    ):
        effective_timeout_ms = DEFAULT_CHC_TIMEOUT_MS

    target_sat, witness, target_msg = _run_solc_snippet(
        compiler_spec.target_source,
        engine=target_engine,
        timeout_ms=effective_timeout_ms,
        solc_bin=solc_path,
        context_label="compiler_smt.target_source",
    )

    if compiler_spec.control_source:
        control_sat, _, control_msg = _run_solc_snippet(
            compiler_spec.control_source,
            engine=control_engine,
            timeout_ms=effective_timeout_ms,
            solc_bin=solc_path,
            context_label="compiler_smt.control_source",
        )
    else:
        control_sat, control_msg = "SKIPPED", "no control_source"

    escalation_note = ""
    if (target_escalated or control_escalated) and compiler_spec.engine == "bmc":
        escalation_note = " [loop construct escalated bmc->chc]"

    effective_label = "CHC" if "chc" in {target_engine, control_engine} else target_engine.upper()
    return SmtResult(
        available=True,
        target_sat=target_sat,
        control_sat=control_sat,
        abstract_witness=witness,
        details=(
            f"solc-0.8.30 {effective_label}/Z3 check{escalation_note} "
            f"(timeout={effective_timeout_ms}ms): "
            f"target={target_sat} ({target_msg}), control={control_sat} ({control_msg})"
        ),
        backend=backend_name,
    )


def verify_abstract_model(
    model_spec: AbstractModelSpec | None,
    compiler_spec: CompilerSmtSpec | None = None,
) -> SmtResult:
    """Run bounded SMT check on target_transition vs control_transition against invariant,
    and/or optional solc-0.8.30 Z3 BMC/CHC SMTChecker."""
    effective_compiler = compiler_spec or (model_spec.compiler_smt if model_spec is not None else None)
    if model_spec is None or (not model_spec.invariant and effective_compiler is not None):
        if effective_compiler is not None:
            return verify_compiler_smt(effective_compiler)
        return SmtResult(
            available=Z3_AVAILABLE,
            target_sat="SKIPPED",
            control_sat="SKIPPED",
            details="No abstract_model supplied in ClaimSpec",
            backend="z3_ast",
        )

    if not Z3_AVAILABLE:
        if effective_compiler is not None:
            return verify_compiler_smt(effective_compiler)
        return SmtResult(
            available=False,
            target_sat="SKIPPED",
            control_sat="SKIPPED",
            details="z3-solver unavailable; bounded SMT check skipped",
            backend="z3_ast",
        )

    try:
        env: dict[str, Any] = {}
        for var_name, sort_str in model_spec.variables.items():
            env[var_name] = _declare_var(var_name, sort_str)
            next_name = f"{var_name}_next"
            if next_name not in model_spec.variables:
                env[next_name] = _declare_var(next_name, sort_str)

        target_sat, witness = _check_transition(
            env=env,
            preconditions=model_spec.preconditions,
            transitions=model_spec.target_transition,
            invariant=model_spec.invariant,
            timeout_ms=model_spec.timeout_ms,
        )

        if model_spec.control_transition:
            control_sat, _ = _check_transition(
                env=env,
                preconditions=model_spec.preconditions,
                transitions=model_spec.control_transition,
                invariant=model_spec.invariant,
                timeout_ms=model_spec.timeout_ms,
            )
        else:
            control_sat = "SKIPPED"

        z3_res = SmtResult(
            available=True,
            target_sat=target_sat,
            control_sat=control_sat,
            abstract_witness=witness,
            details=(
                f"Z3 bounded check (timeout={model_spec.timeout_ms}ms): "
                f"target_violation={target_sat}, control_violation={control_sat}"
            ),
            backend="z3_ast",
        )
    except FormulaParseError as exc:
        return SmtResult(
            available=True,
            target_sat="UNKNOWN",
            control_sat="UNKNOWN",
            details=f"Abstract model parse error: {exc}",
            backend="z3_ast",
        )

    if effective_compiler is not None:
        comp_res = verify_compiler_smt(effective_compiler)
        if comp_res.available:
            if (
                comp_res.target_sat in {"SAT", "UNSAT"}
                and z3_res.target_sat in {"SAT", "UNSAT"}
                and comp_res.target_sat != z3_res.target_sat
            ):
                return SmtResult(
                    available=True,
                    target_sat="UNKNOWN",
                    control_sat="UNKNOWN",
                    details=(
                        f"Cross-backend SMT disagreement: z3_ast={z3_res.target_sat}, "
                        f"{comp_res.backend}={comp_res.target_sat}"
                    ),
                    backend=f"z3_ast+{comp_res.backend}",
                )
            if (
                comp_res.control_sat in {"SAT", "UNSAT"}
                and z3_res.control_sat in {"SAT", "UNSAT"}
                and comp_res.control_sat != z3_res.control_sat
            ):
                orig_control = z3_res.control_sat
                z3_res.control_sat = "UNKNOWN"
                z3_res.backend = f"z3_ast+{comp_res.backend}"
                z3_res.details = (
                    f"{z3_res.details}; {comp_res.details}; "
                    f"Cross-backend SMT control disagreement: z3_ast={orig_control}, "
                    f"{comp_res.backend}={comp_res.control_sat}"
                )
                return z3_res
            if comp_res.target_sat in {"SAT", "UNSAT"}:
                z3_res.details = f"{z3_res.details}; {comp_res.details}"
                z3_res.backend = f"z3_ast+{comp_res.backend}"
                if not z3_res.abstract_witness and comp_res.abstract_witness:
                    z3_res.abstract_witness = comp_res.abstract_witness
            elif comp_res.details:
                z3_res.details = f"{z3_res.details}; {comp_res.details}"
        elif comp_res.details:
            z3_res.details = f"{z3_res.details}; {comp_res.details}"
    return z3_res
