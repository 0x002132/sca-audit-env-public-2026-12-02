"""Data models and schema validation for PoC-free defensive verification."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

VALID_CLAIM_TYPES = frozenset(
    {
        "missing_guard",
        "coupled_writer_skew",
        "permanent_freeze",
        "storage_collision",
        "cross_vm_mismatch",
        "invariant_violation",
    }
)

VALID_VERDICTS = frozenset({"PASS", "FALSIFIED", "INCONCLUSIVE"})
VALID_PILLAR_STATUSES = frozenset({"PASS", "FALSIFIED", "INCONCLUSIVE", "NOT_APPLICABLE"})
VALID_SEVERITIES = frozenset({"CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"})
VALID_SWEEP_CHECKS = (
    "coupled-writers",
    "sibling-parity",
    "recovery-independence",
    "storage-collision",
    "cross-vm-seams",
)


class SchemaValidationError(ValueError):
    """Raised when a declarative ClaimSpec or input payload fails validation."""


def _as_str_list(value: Any, field_name: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise SchemaValidationError(f"{field_name} must be a list of strings")
    return list(value)


def _as_str(value: Any, field_name: str, default: str = "") -> str:
    if value is None:
        return default
    if not isinstance(value, str):
        raise SchemaValidationError(f"{field_name} must be a string")
    return value


def _as_bool(value: Any, field_name: str, default: bool = False) -> bool:
    if value is None:
        return default
    if not isinstance(value, bool):
        raise SchemaValidationError(f"{field_name} must be a boolean")
    return value


@dataclass
class TargetSpec:
    symbol: str
    contract: str = ""
    file_hint: str = ""
    state_vars: list[str] = field(default_factory=list)
    repo: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TargetSpec:
        if not isinstance(data, dict):
            raise SchemaValidationError("target must be an object")
        symbol = _as_str(data.get("symbol"), "target.symbol").strip()
        if not symbol:
            raise SchemaValidationError("target.symbol is required and non-empty")
        return cls(
            symbol=symbol,
            contract=_as_str(data.get("contract"), "target.contract"),
            file_hint=_as_str(data.get("file_hint"), "target.file_hint"),
            state_vars=_as_str_list(data.get("state_vars"), "target.state_vars"),
            repo=_as_str(data.get("repo"), "target.repo"),
        )


@dataclass
class ControlSpec:
    sibling_symbol: str = ""
    expected_guards: list[str] = field(default_factory=list)
    rationale: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> ControlSpec:
        if data is None:
            return cls()
        if not isinstance(data, dict):
            raise SchemaValidationError("control must be an object")
        return cls(
            sibling_symbol=_as_str(data.get("sibling_symbol"), "control.sibling_symbol"),
            expected_guards=_as_str_list(data.get("expected_guards"), "control.expected_guards"),
            rationale=_as_str(data.get("rationale"), "control.rationale"),
        )


@dataclass
class ParticipantsSpec:
    attacker_nature: str = "any-user"
    victim_nature: str = "protocol-user"
    trust_role: str = "none"

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> ParticipantsSpec:
        if data is None:
            return cls()
        if not isinstance(data, dict):
            raise SchemaValidationError("participants must be an object")
        return cls(
            attacker_nature=_as_str(
                data.get("attacker_nature"), "participants.attacker_nature", "any-user"
            ),
            victim_nature=_as_str(
                data.get("victim_nature"), "participants.victim_nature", "protocol-user"
            ),
            trust_role=_as_str(data.get("trust_role"), "participants.trust_role", "none"),
        )


@dataclass
class LinksSpec:
    upstream_guard_preserved: bool = True
    downstream_consumers: list[str] = field(default_factory=list)
    victim_ne_mover: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> LinksSpec:
        if data is None:
            return cls()
        if not isinstance(data, dict):
            raise SchemaValidationError("links must be an object")
        return cls(
            upstream_guard_preserved=_as_bool(
                data.get("upstream_guard_preserved"), "links.upstream_guard_preserved", True
            ),
            downstream_consumers=_as_str_list(
                data.get("downstream_consumers"), "links.downstream_consumers"
            ),
            victim_ne_mover=_as_bool(data.get("victim_ne_mover"), "links.victim_ne_mover", True),
        )


@dataclass
class RecoveryClaimSpec:
    claims_permanent_freeze: bool = False
    corrupted_state_vars: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> RecoveryClaimSpec:
        if data is None:
            return cls()
        if not isinstance(data, dict):
            raise SchemaValidationError("recovery_claim must be an object")
        return cls(
            claims_permanent_freeze=_as_bool(
                data.get("claims_permanent_freeze"),
                "recovery_claim.claims_permanent_freeze",
                False,
            ),
            corrupted_state_vars=_as_str_list(
                data.get("corrupted_state_vars"), "recovery_claim.corrupted_state_vars"
            ),
        )


VALID_SMT_ENGINES = frozenset({"bmc", "chc", "auto"})
DEFAULT_SOLC_BIN = "/root/.svm/0.8.30/solc-0.8.30"
DEFAULT_BMC_TIMEOUT_MS = 2000
DEFAULT_CHC_TIMEOUT_MS = 25000


@dataclass
class CompilerSmtSpec:
    engine: str = "bmc"
    timeout_ms: int = DEFAULT_BMC_TIMEOUT_MS
    target_source: str = ""
    control_source: str = ""
    solc_bin: str = DEFAULT_SOLC_BIN
    timeout_explicit: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> CompilerSmtSpec | None:
        if data is None:
            return None
        if not isinstance(data, dict):
            raise SchemaValidationError("compiler_smt must be an object")
        engine = _as_str(data.get("engine"), "compiler_smt.engine", "bmc").strip().lower()
        if engine not in VALID_SMT_ENGINES:
            raise SchemaValidationError(
                f"compiler_smt.engine '{engine}' invalid; expected one of {sorted(VALID_SMT_ENGINES)}"
            )
        timeout_explicit = "timeout_ms" in data
        default_timeout = (
            DEFAULT_CHC_TIMEOUT_MS if engine in {"chc", "auto"} else DEFAULT_BMC_TIMEOUT_MS
        )
        timeout_ms = data["timeout_ms"] if timeout_explicit else default_timeout
        if (
            isinstance(timeout_ms, bool)
            or not isinstance(timeout_ms, int)
            or timeout_ms <= 0
            or timeout_ms > 30000
        ):
            raise SchemaValidationError("compiler_smt.timeout_ms must be int in 1..30000")
        target_source = _as_str(data.get("target_source"), "compiler_smt.target_source").strip()
        if not target_source:
            raise SchemaValidationError("compiler_smt.target_source is required when compiler_smt is set")
        control_source = _as_str(data.get("control_source"), "compiler_smt.control_source").strip()
        solc_bin = _as_str(data.get("solc_bin"), "compiler_smt.solc_bin", DEFAULT_SOLC_BIN).strip()
        return cls(
            engine=engine,
            timeout_ms=timeout_ms,
            target_source=target_source,
            control_source=control_source,
            solc_bin=solc_bin or DEFAULT_SOLC_BIN,
            timeout_explicit=timeout_explicit,
        )


@dataclass
class AbstractModelSpec:
    timeout_ms: int = 2000
    variables: dict[str, str] = field(default_factory=dict)
    preconditions: list[str] = field(default_factory=list)
    target_transition: list[str] = field(default_factory=list)
    control_transition: list[str] = field(default_factory=list)
    invariant: str = ""
    compiler_smt: CompilerSmtSpec | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> AbstractModelSpec | None:
        if data is None:
            return None
        if not isinstance(data, dict):
            raise SchemaValidationError("abstract_model must be an object")
        timeout_ms = data.get("timeout_ms", 2000)
        if (
            isinstance(timeout_ms, bool)
            or not isinstance(timeout_ms, int)
            or timeout_ms <= 0
            or timeout_ms > 30000
        ):
            raise SchemaValidationError("abstract_model.timeout_ms must be int in 1..30000")
        variables = data.get("variables", {})
        if not isinstance(variables, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in variables.items()
        ):
            raise SchemaValidationError("abstract_model.variables must map str -> str")
        compiler_smt = CompilerSmtSpec.from_dict(data.get("compiler_smt"))
        invariant = _as_str(data.get("invariant"), "abstract_model.invariant").strip()
        if not invariant and compiler_smt is None:
            raise SchemaValidationError("abstract_model.invariant is required when abstract_model is set")
        return cls(
            timeout_ms=timeout_ms,
            variables=dict(variables),
            preconditions=_as_str_list(data.get("preconditions"), "abstract_model.preconditions"),
            target_transition=_as_str_list(
                data.get("target_transition"), "abstract_model.target_transition"
            ),
            control_transition=_as_str_list(
                data.get("control_transition"), "abstract_model.control_transition"
            ),
            invariant=invariant,
            compiler_smt=compiler_smt,
        )


@dataclass
class ClaimSpec:
    claim_id: str
    title: str
    target_repo: str
    language: str
    claim_type: str
    target: TargetSpec
    schema_version: str = "1.0"
    severity_hint: str = "MEDIUM"
    expected_verdict: str | None = None
    control: ControlSpec = field(default_factory=ControlSpec)
    participants: ParticipantsSpec = field(default_factory=ParticipantsSpec)
    links: LinksSpec = field(default_factory=LinksSpec)
    recovery_claim: RecoveryClaimSpec = field(default_factory=RecoveryClaimSpec)
    abstract_model: AbstractModelSpec | None = None
    compiler_smt: CompilerSmtSpec | None = None
    notes: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ClaimSpec:
        if not isinstance(data, dict):
            raise SchemaValidationError("ClaimSpec root must be a JSON object")
        claim_id = _as_str(data.get("claim_id"), "claim_id").strip()
        title = _as_str(data.get("title"), "title").strip()
        target_repo = _as_str(data.get("target_repo"), "target_repo").strip()
        language = _as_str(data.get("language"), "language").strip().lower()
        claim_type = _as_str(data.get("claim_type"), "claim_type").strip()

        if not claim_id:
            raise SchemaValidationError("claim_id is required")
        if not title:
            raise SchemaValidationError("title is required")
        if not target_repo:
            raise SchemaValidationError("target_repo is required")
        if not language:
            raise SchemaValidationError("language is required")
        if claim_type not in VALID_CLAIM_TYPES:
            raise SchemaValidationError(
                f"claim_type '{claim_type}' invalid; expected one of {sorted(VALID_CLAIM_TYPES)}"
            )

        severity_hint = _as_str(data.get("severity_hint"), "severity_hint", "MEDIUM").upper()
        if severity_hint not in VALID_SEVERITIES:
            raise SchemaValidationError(
                f"severity_hint '{severity_hint}' invalid; expected one of {sorted(VALID_SEVERITIES)}"
            )

        expected_raw = data.get("expected_verdict")
        expected_verdict = None
        if expected_raw is not None:
            expected_verdict = _as_str(expected_raw, "expected_verdict").upper()
            if expected_verdict not in VALID_VERDICTS:
                raise SchemaValidationError(
                    f"expected_verdict '{expected_verdict}' invalid; expected one of {sorted(VALID_VERDICTS)}"
                )

        return cls(
            schema_version=_as_str(data.get("schema_version"), "schema_version", "1.0"),
            claim_id=claim_id,
            title=title,
            target_repo=target_repo,
            language=language,
            claim_type=claim_type,
            severity_hint=severity_hint,
            expected_verdict=expected_verdict,
            target=TargetSpec.from_dict(data.get("target", {})),
            control=ControlSpec.from_dict(data.get("control")),
            participants=ParticipantsSpec.from_dict(data.get("participants")),
            links=LinksSpec.from_dict(data.get("links")),
            recovery_claim=RecoveryClaimSpec.from_dict(data.get("recovery_claim")),
            abstract_model=AbstractModelSpec.from_dict(data.get("abstract_model")),
            compiler_smt=CompilerSmtSpec.from_dict(data.get("compiler_smt")),
            notes=_as_str(data.get("notes"), "notes"),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PillarResult:
    status: str
    summary: str
    evidence_refs: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SmtResult:
    available: bool
    target_sat: str = "SKIPPED"
    control_sat: str = "SKIPPED"
    abstract_witness: dict[str, Any] = field(default_factory=dict)
    details: str = ""
    backend: str = "z3_ast"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FourLinkSummary:
    link1_upstream_entry: bool
    link2_unprivileged: bool
    link3_consumer: bool
    link4_delta_vs_control: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class VerificationReport:
    claim_id: str
    title: str
    claim_type: str
    mode: str
    verdict: str
    confidence: str
    pillars: dict[str, PillarResult]
    smt_result: SmtResult
    four_link_summary: FourLinkSummary
    falsification_reasons: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    schema_version: str = "1.0"
    tool: str = "defensive/verify_claim.py"
    safety_attestation: dict[str, bool] = field(
        default_factory=lambda: {"weaponized_payloads": False, "target_edits": False}
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "tool": self.tool,
            "claim_id": self.claim_id,
            "title": self.title,
            "claim_type": self.claim_type,
            "mode": self.mode,
            "verdict": self.verdict,
            "confidence": self.confidence,
            "pillars": {k: v.to_dict() for k, v in self.pillars.items()},
            "smt_result": self.smt_result.to_dict(),
            "four_link_summary": self.four_link_summary.to_dict(),
            "falsification_reasons": list(self.falsification_reasons),
            "limitations": list(self.limitations),
            "safety_attestation": dict(self.safety_attestation),
        }


@dataclass
class InvariantFinding:
    check: str
    severity: str
    status: str
    symbol: str
    file: str
    line: int
    message: str
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class InvariantReport:
    mode: str
    corpus_stats: dict[str, Any]
    checks_run: list[str]
    summary: dict[str, int]
    findings: list[InvariantFinding] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    schema_version: str = "1.0"
    tool: str = "defensive/check_invariants.py"
    safety_attestation: dict[str, bool] = field(
        default_factory=lambda: {"weaponized_payloads": False, "target_edits": False}
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "tool": self.tool,
            "mode": self.mode,
            "corpus_stats": dict(self.corpus_stats),
            "checks_run": list(self.checks_run),
            "summary": dict(self.summary),
            "findings": [f.to_dict() for f in self.findings],
            "limitations": list(self.limitations),
            "safety_attestation": dict(self.safety_attestation),
        }
