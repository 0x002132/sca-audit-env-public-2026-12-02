#!/usr/bin/env python3
"""
report_generator.py — Generate expert audit report in Immunefi format.
Creates folder structure: findings/<name>/report.md + poc + output.txt
Enforces PoC code rules: single //, no internal tags, clean code.
"""
import re as _re
import os, re, json, csv, hashlib, argparse
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")

# Internal tags that MUST NOT appear in PoC code or filenames
# Fixed: catch 1-2 digits, handle underscore-prefixed patterns
FORBIDDEN_TAGS_CODE = re.compile(r'\b(?:R\d{1,2}\b|C\d{1,2}\b|NAVI-[RC]\d{1,2}\b)', re.I)
FORBIDDEN_TAGS_FILENAME = re.compile(r'(?:^|[_\-])(?:r\d{1,2}|c\d{1,2}|navi[-_][rc]\d{1,2})(?:[_\-.]|$)', re.I)

# Vulnerability categories (Immunefi-style, human-readable)
VULN_CATEGORIES = {}
for _line in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "hackenproof-categories.txt"), encoding="utf-8"):
    _line = _line.strip()
    if _line:
        VULN_CATEGORIES[_line] = True

# Category grouping for UI (matches Immunefi's "Choose the category")
CATEGORY_GROUPS = {
    "Blockchain": [
        "DoS with (Unexpected) revert",
        "Transaction-Ordering Dependence (TOD) / Front Running",
        "Timestamp Dependence",
        "Integer Underflow",
        "Forcibly Sending Ether to a Contract",
        "DoS with Block Gas Limit",
        "Race Conditions",
        "Reentrancy",
        "Integer Overflow",
        "Unchecked Call Return Value",
        "Delegatecall to Untrusted Callee",
        "Authorization through tx.origin",
        "Weak Sources of Randomness",
        "Missing Protection against Signature Replay Attacks",
        "Write to Arbitrary Storage Location",
        "Unexpected Ether balance",
        "ERC20 approve front-running",
        "Weak randomness via block.timestamp",
    ],
    "Access Control": [
        "Unprotected Ether Withdrawal",
        "Unprotected SELFDESTRUCT Invocation",
        "Access Control / Privilege Escalation",
        "Centralization Risk",
    ],
    "Logic": [
        "Oracle Manipulation / Price Manipulation",
        "Flash Loan Attack",
        "Lending / Liquidation Logic",
        "Precision Loss / Rounding",
        "Weird ERC20 / Token Semantics",
        "Accounting / Balance Tracking",
        "Front Running / MEV",
    ],
    "Denial of Service": [
        "DoS with (Unexpected) revert",
        "DoS with Block Gas Limit",
    ],
    "Proxy / Upgrade": [
        "Proxy / Upgrade Vulnerability",
        "Storage Collision / Layout",
        "Initialization / Uninitialized",
    ],
    "Cross-Chain": [
        "Cross-Chain / Bridge Vulnerability",
    ],
    "Governance": [
        "Governance Attack",
    ],
    "Signature": [
        "Signature Verification / Replay",
    ],
    "Arithmetic": [
        "Integer Overflow",
        "Integer Underflow",
        "Arithmetic Error",
        "Precision Loss / Rounding",
    ],
    "External Call": [
        "External Call Handling",
        "State Ordering / CEI Violation",
    ],
}

# ---------------------------------------------------------------------------
# Claim discipline (code-enforced at generation time).
# Every rule below is a hard error unless it is marked WARNING. The lint is
# pure: it reads the report dict and returns (errors, warnings). Rules mirror
# AGENTS.md "Claim Discipline" and "Validity Gates (pre-file)".
# ---------------------------------------------------------------------------
TITLE_MAX = 128

# Prose fields a reviewer reads as claims. Code fences and inline code spans
# are stripped first, so a quoted `exploit()` identifier is not prose.
PROSE_FIELDS = (
    "title", "summary", "root_cause", "vulnerability_details", "impact_details",
    "mitigation", "claim_boundary", "loss_paragraph", "severity_justification",
)
IMPACT_FIELDS = ("summary", "impact_details", "impacts")

ACTOR_FRAMING = re.compile(r"\b(?:attackers?|exploit(?:s|ed|er|ers|ing)?|adversar(?:y|ies|ial)|victims?)\b", re.IGNORECASE)

SLOP_PATTERNS = (
    (re.compile(r"severity inputs", re.IGNORECASE), "'Severity inputs' is scoring slop; state the impact and reachable sequence instead"),
    (re.compile(r"\bgive\s+S\s*=", re.IGNORECASE), "'give S =' is a formula recital; the formula belongs in the score fields, not prose"),
    (re.compile(r"HIGH-adjacent", re.IGNORECASE), "'HIGH-adjacent' is band-shopping language; argue the measured impact"),
    (re.compile(r"chase\s+a\s+band", re.IGNORECASE), "'chase a band' is band-shopping language; remove it"),
    (re.compile(r"not\s+inflated", re.IGNORECASE), "'not inflated' is an unfounded self-assessment; show the measured number instead"),
    (re.compile(r"plafon", re.IGNORECASE), "'plafon' (ceiling) is scoring slop; state the measured ceiling with its unit"),
    (re.compile(r"\(\s*0?\.5\s*[·*]"), "formula recital '(0.5·' in prose; keep formulas out of prose"),
    (re.compile(r"competition\s+framing", re.IGNORECASE), "'competition framing' is internal process language; state scope and differentiation directly"),
    (re.compile(r"hacken\s+formula", re.IGNORECASE), "'Hacken formula' is internal scoring vocabulary; keep it out of the report"),
    (re.compile(r"band\s+rests\s+on", re.IGNORECASE), "'band rests on' is internal adjudication language; state the impact and its evidence"),
    (re.compile(r"judge\s+rubric", re.IGNORECASE), "'judge rubric' is internal process language; remove it"),
    (re.compile(r"\bas\s+dissent\b|review\s+record", re.IGNORECASE), "review-process language ('dissent', 'review record') does not belong in a submitted report"),
    (re.compile(r"not\s+a\s+MEDIUM\s+finding|Secondary,\s*LOW", re.IGNORECASE), "internal band commentary; one report states one issue"),
    (re.compile(r"corpus\s+lineage|claims\s+posture", re.IGNORECASE), "internal analysis vocabulary; use plain report language"),
    (re.compile(r"\bin-scope\b|\bout[- ]of[- ]scope\b|\baudited source\b", re.IGNORECASE),
     "audit-process vocabulary (in-scope/out-of-scope/audited source) does not belong in a submitted report; cite the code path instead"),
    (re.compile(r"upgrade\s+path", re.IGNORECASE), "'upgrade path' is internal triage language; state the measured fact instead"),
    (re.compile(r"round6/|submission-9|red-v4-|blue-refutation|red-hook-|red-shared-"), "workspace-internal path; cite target files or this report's own output.txt instead"),
    (re.compile(r"scope\s+of\s+this\s+proof", re.IGNORECASE), "'Scope of this proof' is a labelled meta-block; state the limit inside the impact sentence"),
    (re.compile(r"\bCARD-\d|\bST-\d|\bD\d\d?\b(?=\s*(measurement|lane))"), "internal card ids do not belong in a submitted report"),
    (re.compile(r"corpus\s+\d+|family\s+anchor|band\s+anchor"), "corpus ids and anchor labels are internal analysis vocabulary; cite code and tests only"),
    (re.compile(r"outputs/[\w.-]+\.(txt|log|jsonl)"), "lane artifact path; use 'this report\'s output.txt' instead"),
    (re.compile(r"\(\s*\d+(?:\.\d+)?\s*\+\s*\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?\s*\)\s*\^"),
     "formula recital; the scoring arithmetic never appears in the report body"),
    (re.compile(r"impact\s*=\s*1\s+override|severity\s+score", re.IGNORECASE),
     "scoring metadata; state the impact and the measured number instead"),
    (re.compile(r"severity_guard|venue_gate|lead\s+ruling|CLAIM\s+CANDIDATE|poc_review", re.IGNORECASE),
     "internal gate vocabulary; the report carries the verdict as a measured fact, never the gate that judged it"),
    (re.compile(r"TRIGGER\s+CLASSIFICATION|authority-granted|incident's own fix", re.IGNORECASE),
     "internal adjudication language; state the trigger chain in plain sentences"),
    (re.compile(r"capture lines? \d+|\(lines \d{2,4}-\d{2,4}\)|trace-u\d|unit-U\d", re.IGNORECASE),
     "internal trace coordinates; cite 'this report's output.txt' instead of raw-log line numbers"),
    (re.compile(r"HTLC security model|resolver-role|actor census", re.IGNORECASE),
     "internal analysis vocabulary; state the code fact instead"),
)

# Unbounded absolutes. Each needs a measured or demonstrated claim check that
# names the same word (see _claim_check_backs). Negated sentences are exempt.
ABSOLUTE_CLAIMS = (
    (re.compile(r"\bpermanent(?:ly)?\s+(?:loss|lost|locked|frozen)\b", re.IGNORECASE), "permanent loss"),
    (re.compile(r"\bpermanently\s+(?:lost|locked|frozen)\b", re.IGNORECASE), "permanently lost"),
    (re.compile(r"\ball\s+(?:the\s+|of\s+the\s+)?funds?\b", re.IGNORECASE), "all funds"),
    (re.compile(r"\bdrain(?:s|ed|ing)?\b", re.IGNORECASE), "drain"),
    (re.compile(r"\bsteal(?:s|ing|t)?\b|\bstolen\b", re.IGNORECASE), "steal"),
    (re.compile(r"\bunlimited\b", re.IGNORECASE), "unlimited"),
    (re.compile(r"\binsolven(?:t|cy)\b", re.IGNORECASE), "insolvent"),
    (re.compile(r"\bguarantee[ds]?\b", re.IGNORECASE), "guaranteed"),
)
NEGATION_WORDS = re.compile(
    r"\b(?:not|no|never|cannot|can't|does not|doesn't|without|tidak|bukan|belum)\b", re.IGNORECASE
)
NEGATIVE_BOUNDARY = re.compile(
    r"\b(?:not|no|never|cannot|does not|doesn't|without|nothing)\b|\bnot\s+establish", re.IGNORECASE
)

# Token amounts need a raw or decimal marker nearby (WARNING).
TOKEN_AMOUNT = re.compile(
    r"(?<![\w.,$])(\d{5,}|\d{1,3}(?:,\d{3})+)\s*(USDC|USDT|DAI|WETH|ETH|WBTC|wstETH|tokens?)\b",
    re.IGNORECASE,
)
UNIT_MARKER = re.compile(r"\braw\b|\bdecimals?\b|\bwei\b", re.IGNORECASE)

# Universal quantifiers in impact prose need a measurement reference (WARNING).
UNIVERSAL_WORDS = re.compile(r"\b(?:every|never|always)\b", re.IGNORECASE)
MEASUREMENT_REF = re.compile(r"\d|\bmeasured\b|output\.txt|\bPoC\b|poc\.sol|\.sol:\d+|\btest\b", re.IGNORECASE)


def _strip_code(text: str) -> str:
    """Remove fenced blocks and inline code spans; they are quotations, not prose."""
    text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
    return re.sub(r"`[^`\n]*`", " ", text)


def _prose_of(value) -> str:
    if isinstance(value, list):
        return "\n".join(str(v) for v in value if isinstance(v, (str, int, float)))
    if isinstance(value, str):
        return value
    return ""


def _sentences(text: str):
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def _claim_check_backs(report: dict, token: str) -> bool:
    """A measured or demonstrated claim check that names this absolute word."""
    checks = list(report.get("claim_checks") or [])
    review = report.get("poc_review")
    if isinstance(review, dict):
        checks += list(review.get("claim_checks") or [])
    for item in checks:
        if not isinstance(item, dict):
            continue
        if item.get("measurement") not in ("measured", "demonstrated"):
            continue
        if token.lower() in str(item.get("claim", "")).lower():
            return True
    return False


def taxonomy_issues() -> list:
    """Category-group entries that are not valid categories (the shipped 'Denial of Service' bug)."""
    issues = []
    for group, cats in CATEGORY_GROUPS.items():
        for cat in cats:
            if cat not in VULN_CATEGORIES:
                issues.append(f"group {group!r} lists {cat!r}, which is not a valid category")
    return issues


def lint_report(data: dict):
    """Return (errors, warnings) for a report.json payload. Pure, no I/O."""
    errors, warnings = [], []
    if not isinstance(data, dict):
        return ["report JSON must be an object"], []

    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("title is required")
    elif len(title) > TITLE_MAX:
        errors.append(f"title is {len(title)} chars; the maximum is {TITLE_MAX}")

    cat = data.get("category")
    if not cat:
        errors.append("category is required; pick one from --list-categories")
    elif cat not in VULN_CATEGORIES:
        errors.append(f"category {cat!r} is not a valid category; run --list-categories")

    mech = str(data.get("mechanism") or "").strip()
    if not mech:
        errors.append(
            "mechanism is required: name the mechanism from config/defi-mechanisms.tsv "
            "(M<n>) that this boundary belongs to"
        )
    elif not re.fullmatch(r"M\d{2,3}", mech):
        errors.append(f"mechanism {mech!r} is not of the form M<n>")
    else:
        mech_tsv = os.path.join(PROJECT, "config", "defi-mechanisms.tsv")
        known = set()
        if os.path.exists(mech_tsv):
            with open(mech_tsv) as fh:
                for row in csv.DictReader(fh, delimiter="\t"):
                    known.add(row["id"])
        if mech not in known:
            errors.append(f"mechanism {mech} is not in config/defi-mechanisms.tsv")

    PRE_FREEZE = re.compile(
        r"\b(unreachable|frozen|freezing|permanent(?:ly)? lock(?:ed)?|no (?:public )?path|forever locked)\b",
        re.I,
    )
    REVERT_ONLY = re.compile(r"\b(revert|reverts|abort|aborts|panics|fails|frozen)\b", re.I)
    # every text-bearing field, not just four: freeze language hides in impact_details/impacts/
    # loss_paragraph and the check was vacuous for those payload shapes (critic 2026-11-18)
    IMPACT = " ".join(str(v) for k, v in data.items()
                      if isinstance(v, (str, int, float)) and k not in ("mechanism", "cwe", "cvss", "cve"))
    if PRE_FREEZE.search(IMPACT):
        if not str(data.get("removers") or "").strip():
            errors.append(
                "freeze/lock claim needs removers=: every function that can empty the state, "
                "with any generic type argument instantiated at the claim's type"
            )
        if not str(data.get("recovery") or "").strip():
            errors.append(
                "freeze/lock claim needs recovery=: the documented next step run once, with its exit; "
                "if it succeeds the harm is a precondition, not a finding"
            )
    if REVERT_ONLY.search(IMPACT) and not re.search(r"\d", IMPACT):
        errors.append(
            "impact is a revert/abort with no value delta: a revert is a precondition; "
            "state the asset that moves, from whom, and by how much"
        )

    boundary = data.get("claim_boundary")
    if not isinstance(boundary, str) or not boundary.strip():
        errors.append("claim_boundary is required: state what the proof does NOT establish")
    elif len(boundary.strip()) < 40 or not NEGATIVE_BOUNDARY.search(boundary):
        errors.append("claim_boundary must be >= 40 chars and state a negative boundary (does not / cannot / not establish)")

    for field in PROSE_FIELDS:
        prose = _strip_code(_prose_of(data.get(field)))
        if not prose.strip():
            continue
        for m in ACTOR_FRAMING.finditer(prose):
            errors.append(
                f"{field} uses actor framing {m.group(0)!r}; use trigger/path/role (AGENTS.md Actor Framing)"
            )
        for pattern, message in SLOP_PATTERNS:
            if pattern.search(prose):
                errors.append(f"{field}: {message}")
        for sentence in _sentences(prose):
            if NEGATION_WORDS.search(sentence):
                continue
            for pattern, token in ABSOLUTE_CLAIMS:
                if pattern.search(sentence) and not _claim_check_backs(data, token):
                    errors.append(
                        f"{field} claims {token!r} without a measured or demonstrated claim_checks entry; measure it or narrow the claim"
                    )

    # WARNING: unit lint on token amounts and universal quantifiers.
    for field in ("summary", "impact_details", "impacts", "loss_paragraph", "vulnerability_details"):
        prose = _strip_code(_prose_of(data.get(field)))
        for m in TOKEN_AMOUNT.finditer(prose):
            window = prose[max(0, m.start() - 40): m.end() + 40]
            if not UNIT_MARKER.search(window):
                warnings.append(f"{field}: amount {m.group(0)!r} has no raw/decimal marker nearby")
        if field in IMPACT_FIELDS:
            for sentence in _sentences(prose):
                if UNIVERSAL_WORDS.search(sentence) and not MEASUREMENT_REF.search(sentence):
                    warnings.append(
                        f"{field}: universal quantifier in {sentence.strip()[:70]!r} has no measurement reference"
                    )

    # PoC execution gate: a Foundry run defaults to -vvvv and its captured
    # output must carry an execution trace. A passing test with no trace is not
    # evidence (AGENTS.md "PoC Execution and Output (STRICT)").
    forge_commands = []
    for command in data.get("poc_commands") or []:
        if isinstance(command, str):
            text = command
        elif isinstance(command, (list, tuple)):
            text = " ".join(str(part) for part in command)
        else:
            continue
        if re.search(r"\bforge\b", text) and re.search(r"\btest\b", text):
            forge_commands.append(text)
    poc_output = data.get("poc_output")
    # Submission-format rules (operator, 2026-11-17, from the canonical HackenProof report):
    # no internal markers, no workspace paths, and Output must exist whenever a PoC does.
    internal_markers = re.compile(
        r"M\d{2}|T-\d{2}|H-0\d|E-0\d|SB-[A-Z]|audits/|test/solo-|targets/|trace-lane|FOUNDRY_TEST=|lane-(ember|nado|sol)"
        r"|severity_guard|venue_gate|TRIGGER\s+CLASSIFICATION|authority-granted|capture lines? \d+|trace-u\d|unit-U\d")
    _rc = str(data.get("root_cause") or "")
    if _rc and "```" not in _rc and not str(data.get("root_cause_source") or "").strip():
        errors.append("root_cause must embed the vulnerable source verbatim (a code fence) or "
                      "carry root_cause_source - a paraphrase with file:line only is not a root cause")
    for field in ("summary", "root_cause", "vulnerability_details", "impact_details",
                  "validation_steps", "mitigation", "poc_output",
                  "severity_justification", "reproduction_steps"):
        value = data.get(field)
        texts = value if isinstance(value, list) else [value]
        for text in texts:
            if isinstance(text, str):
                hit = internal_markers.search(text)
                if hit:
                    errors.append(f"{field}: internal marker or workspace path {hit.group(0)!r} — the report carries only the target's own repo paths and plain sentences")
    if forge_commands and not (isinstance(poc_output, str) and poc_output.strip()):
        errors.append("poc_output is required when a PoC is presented — the Output section must carry the -vv capture and the output.txt pointer")
    if forge_commands and isinstance(poc_output, str) and poc_output.strip():
        # operator rule 2026-11-17: the report shows -vv or -vvv; the -vvvv trace lives in output.txt
        for cmd in forge_commands:
            if "-vvvv" in cmd:
                errors.append("poc_commands: operator rule 2026-11-17 — the report shows -vv or -vvv; the -vvvv trace lives in output.txt")
            if not any(v in cmd for v in ("-vv", "-vvv")):
                errors.append("poc_commands: Foundry run must show a verbosity flag (-vv or -vvv)")
        if "output.txt" not in poc_output:
            errors.append("poc_output must point at output.txt, which keeps the -vvvv trace verbatim")
        trace_markers = ("Traces:", "├─", "└─", "┌─")
        if not any(marker in poc_output for marker in trace_markers):
            errors.append("poc_output has no execution trace excerpt (Traces: block)")

    # Submission-target rule (operator, 2026-11-17): the venue's target selector takes
    # exactly ONE option — "Select vulnerability target that best represents where the bug
    # was found". A Target line naming two trees or carrying a free-text suffix is not
    # submittable. When the target's repository appears in a config/venue-targets-*.txt
    # list, the whole Target must equal one listed option verbatim.
    target_value = (data.get("target") or "").strip()
    if target_value:
        urls = re.findall(r"https?://[^\s)]+", target_value)
        if len(urls) > 1:
            errors.append(
                f"target: names {len(urls)} URLs — the venue's target selector takes exactly one option; pick the target that best represents where the bug was found")
        else:
            root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            allowed = []
            cfg = os.path.join(root, "config")
            for name in sorted(os.listdir(cfg)):
                if name.startswith("venue-targets-") and name.endswith(".txt"):
                    with open(os.path.join(cfg, name)) as handle:
                        allowed += [line.strip() for line in handle if line.strip()]
            if allowed and urls:
                base = "/".join(urls[0].split("/")[:5])
                same_repo = [a for a in allowed if "/".join(a.split("/")[:5]) == base]
                if same_repo and target_value not in allowed:
                    errors.append(
                        f"target: {target_value!r} is not one of this repository's selectable venue options (config/venue-targets-*.txt); the selector takes exactly one listed option, verbatim")
    return errors, warnings


def slugify(title):
    """Convert finding title to folder-safe slug."""
    s = title.lower()
    s = re.sub(r'[^a-z0-9]+', '-', s)
    s = s.strip('-')[:80]
    return s

def validate_poc_code(code, filename=""):
    """Enforce PoC code rules. Returns list of violations."""
    violations = []

    # BUG FIX: validate FILENAME too (not just code content)
    if filename:
        fn_lower = filename.lower()
        fn_tags = FORBIDDEN_TAGS_FILENAME.findall(filename)
        if fn_tags:
            violations.append(f"internal tags in FILENAME '{filename}': {fn_tags} — rename without R01/C02/etc")
        fn_prefix = re.findall(r'(?:^|[_\-])(?:r|c|navi)[\-_]?\d{1,2}', fn_lower)
        if fn_prefix:
            violations.append(f"internal prefix in FILENAME '{filename}': {fn_prefix} — rename to clean slug")

    # Check forbidden internal tags in code (fixed regex)
    tags = FORBIDDEN_TAGS_CODE.findall(code)
    if tags:
        violations.append(f"internal tags in code: {tags} — remove R01/C02/etc")

    # REJECT /** */ block comments (JSDoc-style)
    block_comments = re.findall(r'/\*\*.*?\*/', code, re.DOTALL)
    if block_comments:
        violations.append(f"JSDoc block comments found ({len(block_comments)}): use single // only, no /** */")

    # REJECT @title, @notice, @param, @return annotations
    jsdoc_annotations = re.findall(r'@(?:title|notice|param|return|dev|example|see|deprecated)\b', code)
    if jsdoc_annotations:
        violations.append(f"JSDoc annotations found: {jsdoc_annotations[:3]} — remove @title/@notice/@param etc")

    # Check for /// documentation comments (Move style) — REJECTED
    if '///' in code:
        violations.append("documentation comments '///' found — use single // only")
    # Check double comments
    if '//' in code:
        double = re.findall(r'//.*//', code)
        if double:
            violations.append(f"double comment '//...//' found: {double[:2]} — use single // only")
    # Check comment count (should be minimal)
    comment_lines = [l for l in code.split('\n') if '//' in l and not l.strip().startswith('// SPDX')]
    if len(comment_lines) > 5:
        violations.append(f"too many comment lines ({len(comment_lines)}) — minimize comments, focus on core")
    return violations

def clean_output(raw_output):
    """Remove compiler warnings and ANSI codes from test output."""
    lines = raw_output.split('\n')
    clean = []
    skip_block = False
    for line in lines:
        # Strip ANSI codes first
        clean_line = re.sub(r'\x1b\[[0-9;]*m', '', line)
        clean_line = re.sub(r'\[\d+m', '', clean_line)
        clean_line = re.sub(r'\[\d+;\d+m', '', clean_line)
        clean_line = re.sub(r'\[\d+;\d+;\d+m', '', clean_line)

        # Skip warning blocks (header + context lines with │ ┌ ╭ ╰)
        if 'warning[' in clean_line or 'warning:' in clean_line:
            skip_block = True
            continue
        if skip_block:
            stripped = clean_line.strip()
            if (stripped.startswith('│') or stripped.startswith('┌') or
                stripped.startswith('╭') or stripped.startswith('╰') or
                stripped.startswith('4 ') or stripped.startswith('5 ') or
                stripped.startswith('6 ') or stripped.startswith('7 ') or
                stripped.startswith('8 ') or stripped == ''):
                continue
            skip_block = False

        # Remove any remaining /// documentation comments from compiler context
        if '///' in clean_line and ('price with' in clean_line or 'confidence' in clean_line or 'fixed-point' in clean_line or 'expo' in clean_line):
            continue

        clean.append(clean_line)
    return '\n'.join(clean)

def generate_report_md(report_data):
    """Generate report.md in expert Immunefi format."""
    t = report_data
    lines = []

    # Title
    # Compute severity from Hacken formula if inputs provided
    sev = t.get('severity', '').upper()
    if 'likelihood' in t and 'impact_score' in t:
        # Hacken formula inputs
        L = t['likelihood']       # 1-5
        I = t['impact_score']     # 1-5
        E = t.get('exploitability', 0)  # 0=Independent, 1=Semi, 2=Dependent
        C = t.get('complexity', 0)      # 0=Simple, 1=Medium, 2=Complex
        
        # Impact=1 override
        if I == 1:
            sev_calc = "INFORMATIONAL"
            score = 0.0
            formula = ""
        else:
            coeff = 1 + 0.25 * E
            num = 0.5 * L + 0.5 * I - 0.2 * C
            score = num ** (1 / coeff) if num > 0 else 0
            formula = f"({0.5*L}+{0.5*I}-{0.2*C})^(1/{coeff})"
            if score > 4.5: sev_calc = "CRITICAL"
            elif score > 3.5: sev_calc = "HIGH"
            elif score > 2.5: sev_calc = "MEDIUM"
            elif score > 1.7: sev_calc = "LOW"
            else: sev_calc = "INFORMATIONAL"

        # The declared band and the scoring inputs must agree. A report whose
        # inputs compute MEDIUM may not be filed as LOW and vice versa: the
        # inputs are the machine-readable statement of the impact argument.
        if sev and sev != sev_calc:
            print(f"SEVERITY INPUT CONTRADICTION: declared {sev}, inputs (L={L} I={I} E={E} C={C}) compute {sev_calc} = {round(score,3)}")
            print("Align the likelihood/impact_score/exploitability/complexity inputs with the band the evidence supports.")
            import sys
            sys.exit(1)
        sev = sev_calc
        
        t['_severity_score'] = round(score, 3)
        t['_severity_formula'] = formula
    
    # Title: generated as the first line, canonical style (operator 2026-11-17):
    # a plain mechanism sentence, no severity prefix, no internal markers.
    _title = str(t.get('title', 'Untitled Finding'))
    _title_hits = re.search(r"\[\w+\]|M\d{2}|T-\d{2}|H-0\d|E-0\d|SB-[A-Z]", _title)
    if _title_hits:
        raise SystemExit(f"INVALID TITLE: contains marker { _title_hits.group(0)!r} — a title is a plain sentence")
    lines.append(f"# {_title}")
    lines.append("")

    # Category
    cat = t.get('category', '')
    if cat and cat not in VULN_CATEGORIES:
        print(f"INVALID CATEGORY: '{cat}'")
        print(f"Valid categories: {', '.join(sorted(VULN_CATEGORIES.keys()))}")
        import sys
        sys.exit(1)

    # Standard identifiers: CWE and CVSS required, CVE optional.
    _cwe = t.get('cwe')
    _cwe_list = _cwe if isinstance(_cwe, list) else ([_cwe] if _cwe else [])
    for _c in _cwe_list:
        if not _re.fullmatch(r'CWE-\d+', str(_c)):
            raise SystemExit(f"INVALID CWE: '{_c}' (expected CWE-<number>)")
    _cvss = t.get('cvss')
    if _cvss and not _re.match(r'^(CVSS:3\.[01]/|\d+(\.\d+)?$)', str(_cvss)):
        raise SystemExit(f"INVALID CVSS: '{_cvss}' (expected a CVSS vector or a numeric score)")

    # Metadata — canonical submission header: Vulnerability category, Target, Smart Contract
    lines.append("Vulnerability category")
    lines.append(cat or "Business Logic Errors")
    lines.append("")
    lines.append("Target")
    lines.append(t.get('target', 'N/A'))
    lines.append("Smart Contract")
    if t.get('target_path'):
        lines.append(t['target_path'])
    lines.append("")
    if _cwe_list:
        lines.append(f"CWE: {', '.join(str(x) for x in _cwe_list)}")
    if _cvss:
        lines.append(f"CVSS: {_cvss}")
    if t.get('cve'):
        lines.append(f"CVE: {t['cve']}")
    if t.get('receipt_hash'):
        lines.append(f"Receipt: `{t['receipt_hash']}`")
    # Summary
    lines.append("## Summary")
    lines.append("")
    lines.append(t.get('summary', ''))
    lines.append("")

    # Root Cause - the vulnerable source verbatim is REQUIRED (operator 2026-11-18): a root
    # cause that quotes file:line but no code is a paraphrase, not a root cause.
    if t.get('root_cause'):
        lines.append("## Root Cause")
        lines.append("")
        lines.append(t['root_cause'])
        if t.get('root_cause_source'):
            lines.append("")
            lines.append("The entry, verbatim at the audited source:")
            lines.append("")
            _lang = str(t.get('source_language') or 'solidity').lower()
            if _lang not in ('solidity', 'func', 'tact', 'move', 'rust', 'go', 'typescript', 'vyper', 'cairo', 'sway'):
                _lang = 'solidity'
            lines.append("```" + _lang)
            lines.append(t['root_cause_source'])
            lines.append("```")
        lines.append("")

    # Vulnerability Details
    if t.get('vulnerability_details'):
        lines.append("## Vulnerability Details")
        lines.append("")
        lines.append(t['vulnerability_details'])
        lines.append("")

    # Impact
    if t.get('impact_details'):
        lines.append("## Impact")
        lines.append("")
        lines.append(t['impact_details'])
        lines.append("")

    # Severity justification — severity and likelihood with the conditions that
    # enable the sequence, the measured impact and the reproduction steps.
    if t.get('severity_justification'):
        lines.append("## Severity Justification")
        lines.append("")
        lines.append(t['severity_justification'])
        lines.append("")

    # Quantification and proof scope are folded into the Impact section (standard report shape):
    # no extra headings, no internal rubric vocabulary.
    # loss_paragraph is merged into impact_details before rendering (see scripts/merge_loss.py);
    # rendering it here would print the impact twice.
    # claim_boundary stays a machine-read field (discipline engine + assessments) and is not
    # rendered as a labelled meta-block in the report body.

    # Proof of Concept
    if t.get('poc_commands'):
        lines.append("## Proof of Concept")
        lines.append("")
        for cmd in t['poc_commands']:
            lines.append(f"```bash")
            lines.append(cmd)
            lines.append("```")
            lines.append("")

    # Output
    if t.get('poc_output'):
        lines.append("## Output")
        lines.append("")
        lines.append("```text")
        lines.append(t['poc_output'])
        lines.append("```")
        lines.append("")

    # Reproduction steps — numbered, starting from a clean checkout.
    _repro = t.get('reproduction_steps')
    if _repro:
        lines.append("## Reproduction Steps")
        lines.append("")
        if isinstance(_repro, (list, tuple)):
            for _i, _step in enumerate(_repro, 1):
                lines.append(f"{_i}. {_step}")
        else:
            lines.append(str(_repro))
        lines.append("")

    # Recommended Mitigation
    if t.get('mitigation'):
        lines.append("## Recommended Mitigation")
        lines.append("")
        lines.append(t['mitigation'])
        lines.append("")

    # References
    if t.get('references'):
        lines.append("## References")
        lines.append("")
        for ref in t['references']:
            lines.append(f"- {ref}")
        lines.append("")

    # No grounding footer in the rendered report: corpus ids, check ids and generator
    # timestamps are provenance metadata that live in report.json (and the receipt),
    # not in a submitted finding. Target references are already the References section.

    return '\n'.join(lines)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', help='Path to report.json')
    parser.add_argument('--poc', help='Path to PoC code file')
    parser.add_argument('--poc-output', help='Path to PoC output text file')
    parser.add_argument('--out-dir', default=None, help='Output directory (default: findings/)')
    parser.add_argument('--force', action='store_true', help='Replace an existing finding directory')
    parser.add_argument('--list-categories', action='store_true', help='List all vulnerability categories')
    parser.add_argument('--lint-only', action='store_true', help='Run the claim-discipline lint and exit; writes nothing')
    parser.add_argument('--skip-lint', action='store_true',
                        help='DIAGNOSTIC ONLY: render without the claim-discipline gate (never use to file a finding)')
    args = parser.parse_args()

    if args.list_categories:
        issues = taxonomy_issues()
        for issue in issues:
            print(f"TAXONOMY ERROR: {issue}")
        print(f"=== VULNERABILITY CATEGORIES ({len(VULN_CATEGORIES)}) ===\n")
        for group, cats in CATEGORY_GROUPS.items():
            print(f"  [{group}]")
            for c in cats:
                print(f"    {c}: {VULN_CATEGORIES.get(c, '?')}")
            print()
        print("  [ALL]")
        for code, name in sorted(VULN_CATEGORIES.items()):
            if not any(code in g for g in CATEGORY_GROUPS.values()):
                print(f"    {code}: {name}")
        return

    if not args.report:
        parser.print_help()
        return

    if not os.path.isfile(args.report):
        parser.error(f"report file does not exist: {args.report}")
    for option, value in (("--poc", args.poc), ("--poc-output", args.poc_output)):
        if value and not os.path.isfile(value):
            parser.error(f"{option} file does not exist: {value}")

    report_data = json.load(open(args.report))
    if not isinstance(report_data, dict):
        parser.error("report JSON must be an object")

    lint_errors, lint_warnings = lint_report(report_data)
    for w in lint_warnings:
        print(f"  ! WARNING {w}")
    if args.skip_lint:
        print("LINT SKIPPED (--skip-lint): diagnostic render, not a fileable report")
    elif lint_errors:
        print("CLAIM-DISCIPLINE ERRORS (build failed):")
        for e in lint_errors:
            print(f"  ✗ {e}")
        raise SystemExit(1)
    if args.lint_only:
        print(f"LINT OK: 0 errors, {len(lint_warnings)} warnings")
        return
    title = report_data.get('title', 'untitled')
    if not isinstance(title, str):
        parser.error("report title must be a string")
    slug = slugify(title)
    if not slug:
        parser.error("report title must produce a non-empty output slug")

    # Program level + location lock (operator 2026-11-18): findings live at
    # .dsh/findings/<program>/<finding>/{report.md,poc.*,output.txt} and NOWHERE else.
    # The program folder is derived from the report's Target; --out-dir cannot escape findings/.
    _t = str(report_data.get("target") or "").lower()
    # The program folder is the venue slug, found from the recorded terms files rather than
    # from a hardcoded list: a target with no entry here would land in "other" and a later
    # ledger check would not find it under its own program.
    program = None
    if "1inch" in _t:
        program = "1inch-smartcontract"
    else:
        _terms = os.path.join(PROJECT, "config", "program-terms")
        _slugs = (
            sorted((f[:-5] for f in os.listdir(_terms) if f.endswith(".json")), key=len, reverse=True)
            if os.path.isdir(_terms)
            else []
        )
        _tn = re.sub(r'[^a-z0-9]', '', _t)
        for _slug in _slugs:
            if re.sub(r'[^a-z0-9]', '', _slug) in _tn:
                program = _slug
                break
    program = program or "other"
    findings_root = os.path.join(DSH_ROOT, 'findings')
    out_dir = os.path.join(findings_root, program)
    if args.out_dir:
        resolved = os.path.abspath(args.out_dir)
        if os.path.commonpath([resolved, os.path.abspath(findings_root)]) != os.path.abspath(findings_root):
            parser.error("output location is locked to .dsh/findings/<program>/ - "
                         "--out-dir cannot point outside it")
    finding_dir = os.path.join(out_dir, slug)

    # Validate PoC code if provided (validate BOTH code content AND filename)
    poc_violations = []
    if args.poc and os.path.exists(args.poc):
        poc_code = open(args.poc).read()
        poc_filename = os.path.basename(args.poc)
        poc_violations = validate_poc_code(poc_code, filename=poc_filename)
        if poc_violations:
            print("PoC CODE VIOLATIONS:")
            for v in poc_violations:
                print(f"  ✗ {v}")
            print("\nFIX THE POC BEFORE GENERATING REPORT")
            import sys
            sys.exit(1)

    if os.path.exists(finding_dir):
        if not os.path.isdir(finding_dir):
            parser.error(f"finding output path is not a directory: {finding_dir}")
        if not args.force:
            parser.error(f"finding directory already exists: {finding_dir}; pass --force to replace it")
        for filename in os.listdir(finding_dir):
            if filename in ("report.md", "output.txt") or filename.startswith("poc."):
                artifact = os.path.join(finding_dir, filename)
                if os.path.isfile(artifact) or os.path.islink(artifact):
                    os.unlink(artifact)
    os.makedirs(finding_dir, exist_ok=args.force)

    # Copy PoC file
    if args.poc and os.path.exists(args.poc):
        poc_ext = os.path.splitext(args.poc)[1] or '.sol'
        poc_dest = os.path.join(finding_dir, f"poc{poc_ext}")
        import shutil
        shutil.copy2(args.poc, poc_dest)

    # Copy output (cleaned)
    if args.poc_output and os.path.exists(args.poc_output):
        raw = open(args.poc_output).read()
        cleaned = clean_output(raw)
        with open(os.path.join(finding_dir, 'output.txt'), 'w') as f:
            f.write(cleaned)

    # Generate report.md
    report_md = generate_report_md(report_data)
    report_path = os.path.join(finding_dir, 'report.md')
    with open(report_path, 'w') as f:
        f.write(report_md)

    print(f"=== FINDING FOLDER CREATED ===")
    print(f"  {finding_dir}/")
    print(f"    report.md  ({len(report_md)} bytes)")
    if args.poc and os.path.exists(args.poc):
        print(f"    poc{poc_ext}")
    if args.poc_output and os.path.exists(args.poc_output):
        print(f"    output.txt")

if __name__ == '__main__':
    main()
