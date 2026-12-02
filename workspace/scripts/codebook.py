#!/usr/bin/env python3
"""codebook — turn code into a labelled book a model can consult instead of recalling.

The failure this replaces: asked "what does this function do, and what can go wrong here",
an agent answers from memory ("maybe it is a vault share conversion") because no artifact
holds the answer. A call graph answers direction; a codebook answers PURPOSE and WEAKNESS.

Two artifacts, one index:

  BOOK.md     the human/online book: every language, every file, every definition with its
              signature, doc, calls, and the label(s) attached to it
  index.json  the same facts as data, plus by_name and label tables, for tools
  LABELS.tsv  definition -> label(s), each label a curated row from config/codebook-labels.tsv
  GAPS.tsv    definitions no label matched, and files no parser claimed (the honest gaps)

A label is not a guess: it is a regex row with an id, an area (vault, staking, dex, lending,
oracle, bridge, governance, access-control, accounting, token, upgrade, math), the purpose
it implies, the invariants that must hold, and the mechanism ids (config/defi-mechanisms.tsv)
whose known failure modes apply. So "this is a share-price conversion" arrives together with
"check M09 rounding direction and M02 single-transaction balance".

commands:
  build    --root DIR --out DIR [--title T] [--max-bytes N] [--exclude GLOB ...]
  classify --out DIR [--labels config/codebook-labels.tsv]
  find     --out DIR --query TEXT [--language L] [--kind K] [--label ID] [--limit N] [--json]
  explain  --out DIR --symbol NAME [--file PATH] [--json]
  stats    --out DIR [--json]
  areas    --out DIR [--target NAME]   per-target, per-area coverage matrix
  ingest   --out DIR --url URL [--label ID] [--slug NAME]

exit 0 answered | 2 refused (bad/missing index, ambiguous or unknown symbol) | 3 bad input
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

INDEX_ONLY_LABELS = {"K01", "K02", "K03"}
SCHEMA = "codebook/1"
MAX_DOC = 600
MAX_SIG = 300
SKIP_DIRS = {
    ".git", "node_modules", "dist", "out", "cache", ".next", "coverage", "artifacts",
    "typechain-types", "target", "build", ".pnpm-store", ".tmp", "venv", ".venv",
    "__pycache__", ".mypy_cache", ".pytest_cache", ".turbo", "vendor/lib", "lib/openzeppelin",
}
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".zip", ".gz", ".tgz", ".so", ".o",
              ".woff", ".woff2", ".ttf", ".mp4", ".mp3", ".ico", ".wasm", ".pyc"}

LANG_BY_EXT = {
    ".sol": "solidity", ".vy": "vyper", ".move": "move", ".rs": "rust", ".cairo": "cairo",
    ".sway": "sway", ".fc": "func", ".tact": "tact", ".go": "go", ".ts": "typescript",
    ".tsx": "typescript", ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".py": "python", ".sh": "bash", ".bash": "bash", ".daml": "daml", ".clar": "clarity",
    ".circom": "circom", ".yul": "yul", ".huff": "huff", ".zok": "zokrates",
}

CALL_STOP = {
    "if", "for", "while", "switch", "catch", "return", "function", "fn", "func", "def", "fun",
    "require", "assert", "revert", "emit", "new", "delete", "typeof", "sizeof", "await", "async",
    "match", "loop", "else", "do", "try", "throw", "super", "self", "Self", "this", "console",
    "print", "println", "printf", "log", "panic", "unwrap", "expect", "some", "none", "ok", "err",
}

# per language: (family, [(kind, regex)], container kinds, comment prefixes)
SPEC = {
    "solidity": ("brace", [
        ("contract", r"^\s*(?:abstract\s+)?(contract|interface|library)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*function\s+([A-Za-z_]\w*)\s*\("),
        ("constructor", r"^\s*(constructor)\s*\("),
        ("receive", r"^\s*(receive)\s*\("),
        ("fallback", r"^\s*(fallback)\s*\("),
        ("modifier", r"^\s*modifier\s+([A-Za-z_]\w*)"),
        ("event", r"^\s*event\s+([A-Za-z_]\w*)"),
        ("error", r"^\s*error\s+([A-Za-z_]\w*)"),
        ("struct", r"^\s*struct\s+([A-Za-z_]\w*)"),
        ("enum", r"^\s*enum\s+([A-Za-z_]\w*)"),
        ("state", r"^\s*(?:mapping\s*\([^)]*\)|[A-Za-z_][\w\[\]\.]*)\s+(?:public|private|internal|constant|immutable|override|\s)*\s*([A-Za-z_]\w*)\s*[;=]"),
    ], {"contract"}, ("//", "/*", "*")),
    "vyper": ("indent", [
        ("function", r"^\s*def\s+([A-Za-z_]\w*)\s*\("),
        ("struct", r"^\s*struct\s+([A-Za-z_]\w*)\s*:"),
        ("event", r"^\s*event\s+([A-Za-z_]\w*)\s*:"),
        ("interface", r"^\s*interface\s+([A-Za-z_]\w*)\s*:"),
    ], {"interface"}, ("#",)),
    "rust": ("brace", [
        ("function", r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:const\s+)?(?:async\s+)?(?:unsafe\s+)?(?:extern\s+\"[^\"]*\"\s+)?fn\s+([A-Za-z_]\w*)"),
        ("struct", r"^\s*(?:pub(?:\([^)]*\))?\s+)?(struct|enum|union)\s+([A-Za-z_]\w*)"),
        ("trait", r"^\s*(?:pub(?:\([^)]*\))?\s+)?(trait|type|mod)\s+([A-Za-z_]\w*)"),
        ("impl", r"^\s*(?:unsafe\s+)?impl(?:<[^>]*>)?\s+(?:([A-Za-z_][\w:<>]*)\s+for\s+)?([A-Za-z_]\w*)"),
        ("macro", r"^\s*macro_rules!\s+([A-Za-z_]\w*)"),
    ], {"struct", "trait", "impl"}, ("//", "///", "//!", "/*", "*")),
    "move": ("brace", [
        ("function", r"^\s*(?:public\s*(?:\([^)]*\))?\s*)?(?:entry\s+)?(?:native\s+)?fun\s+([A-Za-z_]\w*)"),
        ("struct", r"^\s*(?:public\s+)?(struct|module|enum)\s+([A-Za-z_]\w*)"),
        ("const", r"^\s*const\s+([A-Z_][A-Z0-9_]*)"),
        ("use", r"^\s*use\s+([\w:]+)"),
    ], {"struct", "module"}, ("//", "/*", "*")),
    "cairo": ("brace", [
        ("function", r"^\s*(?:pub\s+)?(?:async\s+)?(?:extern\s+)?fn\s+([A-Za-z_]\w*)"),
        ("struct", r"^\s*(?:pub\s+)?(struct|enum|trait|impl|mod|type)\s+([A-Za-z_]\w*)"),
    ], {"struct", "trait", "impl"}, ("//",)),
    "sway": ("brace", [
        ("function", r"^\s*(?:pub\s+)?fn\s+([A-Za-z_]\w*)"),
        ("abi", r"^\s*(?:pub\s+)?(abi|struct|enum|impl|contract|library|trait|type)\s+([A-Za-z_]\w*)"),
    ], {"abi", "struct", "impl", "contract", "library"}, ("//", "/*", "*")),
    "func": ("brace", [
        ("function", r"^\s*(?:forall\s+[^)]*=>\s*)?\(\s*\)\s*([A-Za-z_]\w*)\s*\("),
        ("function", r"^\s*(?:forall\s+[^)]*=>\s*)?(?:int|cell|slice|builder|tuple|dict|\(\))\s+([A-Za-z_]\w*)\s*\("),
        ("function", r"^\s*(?:global\s+)?fun\s+([A-Za-z_]\w*)"),
    ], set(), ("//", ";;", "/*", "*")),
    "tact": ("brace", [
        ("function", r"^\s*(?:get\s+|inline\s+|extends\s+)*fun\s+([A-Za-z_]\w*)"),
        ("contract", r"^\s*(contract|message|struct|trait|interface)\s+([A-Za-z_]\w*)"),
        ("receiver", r"^\s*(receive|bounced|external)\s*\("),
        ("init", r"^\s*init\s*\("),
    ], {"contract", "struct", "trait", "interface"}, ("//", "/*", "*")),
    "go": ("brace", [
        ("function", r"^\s*func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*\("),
        ("type", r"^\s*type\s+([A-Za-z_]\w*)\s+(struct|interface|func|map|\[)"),
        ("var", r"^\s*(?:var|const)\s+([A-Za-z_]\w*)"),
    ], {"type"}, ("//", "/*", "*")),
    "typescript": ("brace", [
        ("function", r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$]\w*)"),
        ("function", r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$]\w*)\s*=\s*(?:async\s*)?(?:\(|function)"),
        ("class", r"^\s*(?:export\s+)?(?:abstract\s+)?(class|interface|type|enum)\s+([A-Za-z_$]\w*)"),
        ("method", r"^\s{1,8}(?:public\s+|private\s+|protected\s+|static\s+|async\s+|readonly\s+)*([A-Za-z_$]\w*)\s*\("),
        ("tool", r"^\s*name:\s*[\"']([A-Za-z_$][\w$]*)[\"']"),
    ], {"class"}, ("//", "/*", "*")),
    "python": ("indent", [
        ("function", r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\("),
        ("class", r"^\s*class\s+([A-Za-z_]\w*)"),
        ("const", r"^([A-Z_][A-Z0-9_]{2,})\s*="),
    ], {"class"}, ("#",)),
    "bash": ("indent", [
        ("function", r"^\s*(?:function\s+)?([A-Za-z_][\w-]*)\s*\(\)\s*\{"),
        ("function", r"^\s*function\s+([A-Za-z_][\w-]*)"),
    ], set(), ("#",)),
    "daml": ("indent", [
        ("template", r"^\s*(template|choice|interface)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*([a-zA-Z_]\w*)\s*:"),
    ], {"template"}, ("--",)),
    "clarity": ("brace", [
        ("function", r"^\s*\((define-public|define-private|define-read-only|define-map|define-data-var)\s+\(?([A-Za-z_][\w-]*)"),
    ], {"define-map"}, (";;",)),
    "circom": ("brace", [
        ("function", r"^\s*(template|component main)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*function\s+([A-Za-z_]\w*)\s*\("),
    ], {"template"}, ("//",)),
    "yul": ("brace", [
        ("function", r"^\s*function\s+([A-Za-z_]\w*)\s*\("),
        ("object", r"^\s*(object|code|data)\s+\"?([A-Za-z_]\w*)\"?\s*\{"),
    ], {"object"}, ("//",)),
    "huff": ("brace", [
        ("macro", r"^\s*#define\s+(macro|function)\s+([A-Za-z_]\w*)"),
    ], set(), ("//",)),
    "zokrates": ("brace", [
        ("function", r"^\s*(?:def|def\s+main)\s*\(?\s*([A-Za-z_]\w*)?\s*\("),
        ("struct", r"^\s*(struct)\s+([A-Za-z_]\w*)"),
    ], {"struct"}, ("//",)),
}
SPEC["javascript"] = SPEC["typescript"]


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ref(code: int, message: str) -> "None":
    print(message)
    raise SystemExit(code)


def strip_comment(line: str, prefixes) -> str:
    s = line.strip()
    for p in prefixes:
        if s.startswith(p):
            s = s[len(p):].strip()
            break
    s = re.sub(r"^(?:/\*\*?|\*/|\*)\s*", "", s).strip()
    return s


def read_text(path: Path, max_bytes: int) -> str | None:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if len(raw) > max_bytes:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return raw.decode("latin-1")
        except UnicodeDecodeError:
            return None


def walk(root: Path, excludes: list[str], max_bytes: int):
    files, skipped = [], []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".git"))
        for name in sorted(filenames):
            p = Path(dirpath) / name
            rel = str(p.relative_to(root))
            if any(re.search(e, rel) for e in excludes):
                continue
            ext = p.suffix.lower()
            if ext in BINARY_EXT:
                skipped.append({"path": rel, "reason": "binary"})
                continue
            lang = LANG_BY_EXT.get(ext)
            if lang is None:
                continue
            body = read_text(p, max_bytes)
            if body is None:
                skipped.append({"path": rel, "reason": f"unreadable or > {max_bytes} bytes"})
                continue
            files.append((rel, lang, body))
    return files, skipped


def split_args(signature: str) -> list[str]:
    """Extract the parameter list text of a signature, balanced on parentheses."""
    start = signature.find("(")
    if start < 0:
        return []
    depth, out = 0, []
    for i, ch in enumerate(signature[start:], start):
        if ch == "(":
            depth += 1
            if depth == 1:
                continue
        elif ch == ")":
            depth -= 1
            if depth == 0:
                out.append(signature[start + 1:i])
                break
        elif depth >= 1:
            continue
    text = out[0] if out else ""
    parts, depth, buf = [], 0, ""
    for ch in text:
        if ch in "([{<":
            depth += 1
        elif ch in ")]}>":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(buf.strip())
            buf = ""
        else:
            buf += ch
    if buf.strip():
        parts.append(buf.strip())
    return [p for p in parts if p]


def brace_end(lines: list[str], start: int) -> int:
    """Index of the line where the brace opened at/after `start` closes (0-based inclusive)."""
    depth, opened = 0, False
    for i in range(start, min(len(lines), start + 4000)):
        line = re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', "", lines[i])
        line = re.sub(r"//.*$", "", line)
        for ch in line:
            if ch == "{":
                depth += 1
                opened = True
            elif ch == "}":
                depth -= 1
                if opened and depth <= 0:
                    return i
        if not opened and ";" in line and i > start:
            return i
        if i == start and not opened and ";" in line:
            return i
    return min(len(lines) - 1, start + 200)


def indent_end(lines: list[str], start: int) -> int:
    base = len(lines[start]) - len(lines[start].lstrip())
    for i in range(start + 1, len(lines)):
        line = lines[i]
        if not line.strip():
            continue
        cur = len(line) - len(line.lstrip())
        if cur <= base and not line.strip().startswith(("#", "@", ")", "]")):
            return i - 1
    return len(lines) - 1


def doc_above(lines: list[str], start: int, prefixes) -> str:
    buf = []
    i = start - 1
    while i >= 0 and len(buf) < 8:
        raw = lines[i]
        if not raw.strip():
            if buf:
                break
            i -= 1
            continue
        if any(raw.strip().startswith(p) for p in prefixes):
            piece = strip_comment(raw, prefixes).strip().lstrip("*").strip()
            # A block comment's own delimiters (`/*`, `*/`, a lone `*`) are not documentation; a
            # build of the probe tree printed `doc: /` for a function under a block comment.
            if piece.strip("/-*") == "":
                i -= 1
                continue
            buf.append(piece)
            i -= 1
            continue
        break
    text = " ".join(x for x in reversed(buf) if x).strip()
    return text[:MAX_DOC]


def mask_code(body: str, lang: str) -> str:
    """Blank string, template and comment bodies while preserving offsets and newlines.

    A declaration inside a comment or a string literal is text, not code: measured 2026-11-25, a
    block comment carrying `function ghost2(uint256 q) external { total = q; }` raised this book's
    definition count by one, and a `bytes32` hash literal overwrote a definition's doc. Only
    non-newline characters are replaced, so `line` and `end_line` stay honest.
    """
    spec = SPEC.get(lang)
    prefixes = tuple(spec[3]) if spec else ("//",)
    braces = "//" in prefixes
    out = list(body)
    i, n = 0, len(body)
    block, quote = None, None
    while i < n:
        ch = body[i]
        if block:
            if body.startswith(block, i):
                for k in range(i, min(n, i + len(block))):
                    if out[k] not in "\r\n":
                        out[k] = " "
                i += len(block)
                block = None
                continue
            if ch not in "\r\n":
                out[i] = " "
            i += 1
            continue
        if quote:
            if ch == "\\":
                if out[i] not in "\r\n":
                    out[i] = " "
                if i + 1 < n and out[i + 1] not in "\r\n":
                    out[i + 1] = " "
                i += 2
                continue
            if ch == quote:
                out[i] = " "
                quote = None
                i += 1
                continue
            if ch not in "\r\n":
                out[i] = " "
            i += 1
            continue
        if braces and body.startswith("/*", i):
            block = "*/"
            i += 2
            continue
        if any(body.startswith(p, i) for p in prefixes):
            j = body.find("\n", i)
            j = n if j == -1 else j
            for k in range(i, j):
                if out[k] not in "\r\n":
                    out[k] = " "
            i = j
            continue
        if ch in "\"'`":
            quote = ch
            i += 1
            continue
        i += 1
    return "".join(out)


def parse_file(rel: str, lang: str, body: str) -> tuple[list[dict], int]:
    spec = SPEC.get(lang)
    if not spec:
        return [], 0
    family, patterns, containers, prefixes = spec
    lines = body.splitlines()
    code_lines = mask_code(body, lang).splitlines()
    defs: list[dict] = []
    seen: set[tuple[int, str]] = set()
    for idx, raw in enumerate(lines):
        code = code_lines[idx] if idx < len(code_lines) else raw
        for kind, rx in patterns:
            m = re.search(rx, code)
            if not m:
                continue
            groups = [g for g in m.groups() if g]
            if kind in ("contract", "struct", "trait", "impl", "class", "type", "abi", "template",
                        "object", "macro", "function", "state", "use", "var", "init", "receiver",
                        "error", "event", "enum", "const", "modifier", "constructor", "receive",
                        "fallback", "interface"):
                name = groups[-1] if groups else kind
            else:
                name = groups[-1] if groups else kind
            if not re.match(r"^[A-Za-z_$][\w$:-]*$", name or ""):
                name = groups[-1] if groups and re.match(r"^[A-Za-z_$][\w$:-]*$", groups[-1]) else ""
            if not name:
                continue
            key = (idx, name)
            if key in seen:
                continue
            seen.add(key)
            # signature: the matched line plus continuation while parens are unbalanced
            sig = raw.strip()
            k = idx
            while sig.count("(") > sig.count(")") and k + 1 < len(lines) and k - idx < 4:
                k += 1
                sig += " " + lines[k].strip()
            sig = re.sub(r"\s+", " ", sig)[:MAX_SIG]
            end = brace_end(lines, idx) if family == "brace" else indent_end(lines, idx)
            body_text = "\n".join(code_lines[idx + 1:end + 1]) if end > idx else ""
            calls = []
            for cm in re.finditer(r"\b([A-Za-z_$][\w$]*)\s*\(", body_text):
                cn = cm.group(1)
                if cn in CALL_STOP or cn == name or cn in calls:
                    continue
                calls.append(cn)
                if len(calls) >= 40:
                    break
            doc = doc_above(lines, idx, prefixes)
            if not doc and lang == "python":
                for probe in lines[idx + 1: min(end + 1, idx + 6)]:
                    m2 = re.match(r'\s*[rRbBuU]?["\']{3}(.+?)["\']{3}', probe.strip())
                    if m2:
                        doc = m2.group(1).strip()[:MAX_DOC]
                        break
            visibility = "public"
            low = sig.lower()
            if re.search(r"\b(private|internal)\b", low) or re.search(r"^\s*def\s+_", raw):
                visibility = "private"
            elif re.search(r"\bexternal\b", low):
                # A Solidity `external` function is callable only through a transaction, which is a
                # different reachability question from `public`: collapsing both lost it here.
                visibility = "external"
            elif re.search(r"\b(public|pub|entry|export)\b", low):
                visibility = "public"
            defs.append({
                "id": f"{rel}:{idx + 1}:{name}",
                "name": name,
                "kind": kind,
                "language": lang,
                "file": rel,
                "line": idx + 1,
                "end_line": end + 1,
                "signature": sig,
                "doc": doc,
                "calls": calls,
                "visibility": visibility,
                "container": next((d["name"] for d in reversed(defs) if d["kind"] in containers), None),
                "args": split_args(sig)[:12],
            })
            break
    return defs, len(lines)


def load_labels(path: Path) -> list[dict]:
    """Load one catalogue, or several separated by commas. Two files keep the workspace's own
    code (config/codebook-labels-harness.tsv) from labelling a target's typescript."""
    paths = [Path(x.strip()) for x in str(path).split(",") if x.strip()]
    files = [p for p in paths if p.is_file()]
    if not files:
        return []
    rows, header = [], None
    merged = "\n".join(p.read_text(encoding="utf-8") for p in files)
    for line in merged.split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split("\t")
        if header is None:
            header = [p.strip() for p in parts]
            continue
        row = dict(zip(header, [p.strip() for p in parts] + [""] * (len(header) - len(parts))))
        row["_rx"] = re.compile(row.get("match", ""), re.I)
        rows.append(row)
    return rows


def classify(defs: list[dict], labels: list[dict], include_doc: bool = False) -> tuple[list[dict], list[dict]]:
    """Attach labels. A doc string is EXCLUDED by default: an interface doc that says
    "MUST NOT reflect slippage" made a share conversion carry the slippage label, and a
    book that labels by negation is worse than no book. Name/signature/path only, and the
    basis is recorded so a reader can see where the label came from."""
    labelled, gaps = [], []
    for d in defs:
        # Paths are NOT matched: a `^relay` pattern hit every file under relay-depository/ and
        # put the bridge-send label on 112368 definitions. A label must fire on the code, not on
        # a directory name, so the fields are the name and the signature; doc only on request.
        fields = [("name", d["name"]), ("signature", d["signature"])]
        if include_doc:
            fields.append(("doc", d["doc"]))
        hits = []
        for row in labels:
            langs = (row.get("languages") or "any").replace(" ", "")
            if langs not in ("any", "", "*"):
                if d["language"] not in [x.lower() for x in langs.split(",")]:
                    continue
            for where, value in fields:
                if not value:
                    continue
                try:
                    if row["_rx"].search(value):
                        hits.append((row, where))
                        break
                except re.error:
                    continue
        if hits:
            d["labels"] = [{"id": r["id"], "area": r.get("area", ""), "purpose": r.get("purpose", ""),
                            "invariants": r.get("invariants", ""), "weaknesses": r.get("weaknesses", ""),
                            "source": r.get("source", ""), "basis": where} for r, where in hits]
            labelled.append(d)
        else:
            d["labels"] = []
            gaps.append(d)
    return labelled, gaps


def build(args) -> int:
    root = Path(args.root).resolve()
    if not root.is_dir():
        ref(3, f"REFUSED: root {root} is not a directory")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    excludes = list(args.exclude or [])
    if args.only:
        # A book over a data warehouse root must not walk the data: --only names the code dirs.
        only = [x.strip().strip("/") for x in args.only.split(",") if x.strip()]
        files, skipped = [], []
        for sub in only:
            base = root / sub
            if not base.is_dir():
                skipped.append({"path": sub, "reason": "named by --only but not a directory"})
                continue
            sub_files, sub_skipped = walk(base, excludes, args.max_bytes)
            for rel, lang, body in sub_files:
                files.append((f"{sub}/{rel}", lang, body))
            for row in sub_skipped:
                skipped.append({"path": f"{sub}/{row['path']}", "reason": row["reason"]})
    else:
        files, skipped = walk(root, excludes, args.max_bytes)
    all_defs, file_rows, per_lang = [], [], {}
    for rel, lang, body in files:
        defs, nlines = parse_file(rel, lang, body)
        all_defs.extend(defs)
        file_rows.append({"path": rel, "language": lang, "lines": nlines,
                          "definitions": len(defs), "bytes": len(body.encode("utf-8")),
                          # sha of the exact body the parser read: find/explain refuse a book whose
                          # file changed after the build, because its coordinates are the old tree's
                          "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()})
        per_lang[lang] = per_lang.get(lang, 0) + 1
    defs_by_lang, files_by_lang = {}, {}
    for d in all_defs:
        defs_by_lang[d["language"]] = defs_by_lang.get(d["language"], 0) + 1
    for f in file_rows:
        files_by_lang[f["language"]] = files_by_lang.get(f["language"], 0) + 1
    labels = load_labels(Path(args.labels))
    labelled, gaps = classify(all_defs, labels, include_doc=bool(getattr(args, "include_doc", False)))
    by_name: dict[str, list[str]] = {}
    for d in all_defs:
        by_name.setdefault(d["name"], []).append(d["id"])
    # A build stamp taken from the newest source mtime makes two builds of one tree byte-identical,
    # so a hash can answer "is this book current?"; wall-clock time cannot.
    stamps = []
    for rel, _lang, _body in files:
        try:
            stamps.append((root / rel).stat().st_mtime)
        except OSError:
            continue
    generated = (datetime.fromtimestamp(max(stamps), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                 if stamps else now())
    index = {
        "schema": SCHEMA,
        "generated_at": generated,
        "max_bytes": args.max_bytes,
        "title": args.title or f"codebook: {root.name}",
        "root": str(root),
        "totals": {"files": len(file_rows), "definitions": len(all_defs),
                   "files_by_language": files_by_lang, "definitions_by_language": defs_by_lang,
                   "labelled": len(labelled), "unlabelled": len(gaps),
                   "unsupported_files": len(skipped)},
        "files": file_rows,
        "definitions": all_defs,
        "labels": [{k: v for k, v in r.items() if not k.startswith("_")} for r in labels],
        "unsupported": skipped,
    }
    (out / "index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    write_labels_tsv(out, labelled, gaps)
    (out / "BOOK.md").write_text(render_book(index, labelled, gaps), encoding="utf-8")
    (out / "index.html").write_text(render_html(index), encoding="utf-8")
    print(f"book: {out}")
    print(f"  files {len(file_rows)} | definitions {len(all_defs)} | labelled {len(labelled)} "
          f"({pct(len(labelled), len(all_defs))}) | unlabelled {len(gaps)} | unsupported {len(skipped)}")
    print(f"  languages: " + ", ".join(f"{k}={v}" for k, v in sorted(defs_by_lang.items())))
    print(f"  open: {out / 'index.html'}  (python3 -m http.server 8099 -d {out})")
    return 0


def pct(a: int, b: int) -> str:
    return f"{(100.0 * a / b):.1f}%" if b else "0.0%"


def write_labels_tsv(out: Path, labelled: list[dict], gaps: list[dict]) -> None:
    rows = ["file\tline\tlanguage\tkind\tname\tlabel_id\tarea\tbasis\tpurpose\tinvariants\tweaknesses"]
    for d in labelled:
        for lb in d["labels"]:
            rows.append("\t".join([d["file"], str(d["line"]), d["language"], d["kind"], d["name"],
                                   lb["id"], lb["area"], lb.get("basis", ""), lb["purpose"],
                                   lb["invariants"], lb["weaknesses"]]))
    (out / "LABELS.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    grows = ["file\tline\tlanguage\tkind\tname\tsignature"]
    for d in gaps:
        grows.append("\t".join([d["file"], str(d["line"]), d["language"], d["kind"], d["name"], d["signature"]]))
    (out / "GAPS.tsv").write_text("\n".join(grows) + "\n", encoding="utf-8")


def render_book(index: dict, labelled: list[dict], gaps: list[dict], book_max: int = 8000) -> str:
    t = index["totals"]
    lines = [f"# {index['title']}", "",
             f"Generated {index['generated_at']} from `{index['root']}`.", "",
             f"- files: **{t['files']}** | definitions: **{t['definitions']}**",
             f"- labelled: **{t['labelled']}** ({pct(t['labelled'], t['definitions'])}) | "
             f"unlabelled: **{t['unlabelled']}** | unsupported files: **{t['unsupported_files']}**",
             "", "## Languages", "", "| language | files | definitions |", "|---|---|---|"]
    for lang in sorted(t["definitions_by_language"], key=lambda k: -t["definitions_by_language"][k]):
        lines.append(f"| {lang} | {t['files_by_language'].get(lang, 0)} | {t['definitions_by_language'][lang]} |")
    if index["labels"]:
        lines += ["", "## Labels in force", "",
                  "| id | area | languages | purpose | weaknesses | source |", "|---|---|---|---|---|---|"]
        for r in index["labels"]:
            lines.append(f"| {r.get('id','')} | {r.get('area','')} | {r.get('languages','')} | "
                         f"{r.get('purpose','')} | {r.get('weaknesses','')} | {r.get('source','')} |")
    by_lang_file: dict[str, dict[str, list[dict]]] = {}
    for d in index["definitions"]:
        by_lang_file.setdefault(d["language"], {}).setdefault(d["file"], []).append(d)
    shown = 0
    for lang in sorted(by_lang_file, key=lambda k: -sum(len(v) for v in by_lang_file[k].values())):
        total = sum(len(v) for v in by_lang_file[lang].values())
        lines += ["", f"## {lang} ({total} definitions in {len(by_lang_file[lang])} files)", ""]
        for rel in sorted(by_lang_file[lang]):
            defs = sorted(by_lang_file[lang][rel], key=lambda d: d["line"])
            lines += [f"### `{rel}`", ""]
            for d in defs:
                if shown >= book_max:
                    continue
                shown += 1
                label = (", ".join(lb["id"] for lb in d["labels"])) or "—"
                extra = []
                if d["doc"]:
                    extra.append(d["doc"][:200])
                if d["calls"]:
                    extra.append("calls: " + ", ".join(d["calls"][:6]))
                tail = (" — " + " · ".join(extra)) if extra else ""
                lines.append(f"- **{d['kind']} {d['name']}** `:{d['line']}` [{label}]"
                             f"{' `private`' if d['visibility'] == 'private' else ''}{tail}")
            lines.append("")
    if shown >= book_max:
        lines += ["", f"> Detail list cut at {book_max} definitions. The full set is in `index.json`; "
                      f"search it in `index.html` or with `codebook find`.", ""]
    if gaps:
        lines += ["", "## Unlabelled (the gap list)", "",
                  f"{len(gaps)} definitions matched no label. A gap is a hole in the catalogue, not a pass.", ""]
        for d in gaps[:400]:
            lines.append(f"- `{d['file']}:{d['line']}` {d['kind']} **{d['name']}**")
        if len(gaps) > 400:
            lines.append(f"- ... and {len(gaps) - 400} more in GAPS.tsv")
    if index["unsupported"]:
        lines += ["", "## Files no parser claimed", ""]
        for s in index["unsupported"][:200]:
            lines.append(f"- `{s['path']}` — {s['reason']}")
    return "\n".join(lines) + "\n"


def render_html(index: dict, html_max: int = 25000) -> str:
    data = {k: index[k] for k in ("title", "generated_at", "root", "totals", "labels", "unsupported")}
    defs = index["definitions"]
    if len(defs) > html_max:
        ranked = sorted(defs, key=lambda d: (0 if d["labels"] else 1, d["file"], d["line"]))[:html_max]
        data["embedded"] = len(ranked)
        data["truncated"] = len(defs) - len(ranked)
        defs = ranked
    else:
        data["embedded"] = len(defs)
        data["truncated"] = 0
    data["definitions"] = defs
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    title = html.escape(index["title"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
:root{{color-scheme:light dark}}
body{{font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace;margin:0;padding:16px;background:#0b0d10;color:#e6e6e6}}
h1{{font-size:18px;margin:0 0 8px}} .meta{{color:#8b959e;margin-bottom:12px}}
.controls{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}}
input,select{{background:#14181d;color:#e6e6e6;border:1px solid #2a3038;border-radius:6px;padding:6px 8px;font:inherit}}
input{{min-width:320px}}
table{{border-collapse:collapse;width:100%}} th,td{{text-align:left;padding:4px 8px;border-bottom:1px solid #1c2127;vertical-align:top}}
th{{position:sticky;top:0;background:#0b0d10;z-index:1}}
.k{{color:#7fd1ff}} .l{{color:#ffd479}} .w{{color:#ff8f8f}} .d{{color:#8b959e}} .f{{color:#9be29b}}
#count{{color:#8b959e;margin:8px 0}}
</style></head><body>
<h1>{title}</h1>
<div class="meta">generated <span id="gen"></span> · <span id="tot"></span></div>
<div class="controls">
<input id="q" placeholder="search name, signature, doc, file..." autofocus>
<select id="lang"><option value="">all languages</option></select>
<select id="area"><option value="">all areas</option></select>
<select id="kind"><option value="">all kinds</option></select>
</div>
<div id="count"></div>
<table><thead><tr><th>where</th><th>kind</th><th>name / signature</th><th>labels</th><th>purpose · weaknesses</th></tr></thead>
<tbody id="rows"></tbody></table>
<script id="data" type="application/json">{blob}</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const LAB = Object.fromEntries(D.labels.map(r => [r.id, r]));
document.getElementById('gen').textContent = D.generated_at;
document.getElementById('tot').textContent =
  D.totals.files + ' files · ' + D.totals.definitions + ' definitions · ' +
  D.totals.labelled + ' labelled · ' + D.totals.unlabelled + ' unlabelled' +
  (D.truncated ? ' · showing ' + D.embedded + ' embedded rows (search index.json for the rest)' : '');
const langs = [...new Set(D.definitions.map(d => d.language))].sort();
const kinds = [...new Set(D.definitions.map(d => d.kind))].sort();
const areas = [...new Set(D.labels.map(r => r.area))].sort();
for (const v of langs) document.getElementById('lang').add(new Option(v, v));
for (const v of kinds) document.getElementById('kind').add(new Option(v, v));
for (const v of areas) document.getElementById('area').add(new Option(v, v));
const rows = document.getElementById('rows'), q = document.getElementById('q');
function esc(s) {{ return String(s ?? '').replace(/[&<>]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;'}})[c]); }}
function render() {{
  const needle = q.value.trim().toLowerCase();
  const lang = document.getElementById('lang').value;
  const kind = document.getElementById('kind').value;
  const area = document.getElementById('area').value;
  let shown = 0; const out = [];
  for (const d of D.definitions) {{
    if (lang && d.language !== lang) continue;
    if (kind && d.kind !== kind) continue;
    if (area && !(d.labels || []).some(l => l.area === area)) continue;
    if (needle) {{
      const hay = (d.name + ' ' + d.signature + ' ' + (d.doc || '') + ' ' + d.file + ' ' +
        (d.labels || []).map(l => l.id + ' ' + l.area + ' ' + l.purpose).join(' ')).toLowerCase();
      if (!hay.includes(needle)) continue;
    }}
    if (shown >= 600) break;
    shown++;
    const labels = (d.labels || []).map(l =>
      '<span class="l">' + esc(l.id) + '</span> <span class="d">' + esc(l.area) + '</span>').join('<br>');
    const purpose = (d.labels || []).map(l =>
      esc(l.purpose) + (l.weaknesses ? ' <span class="w">' + esc(l.weaknesses) + '</span>' : '')).join('<br>');
    out.push('<tr><td class="f">' + esc(d.file) + ':' + d.line + '</td><td>' + esc(d.kind) +
      '</td><td><span class="k">' + esc(d.name) + '</span><br><span class="d">' + esc(d.signature) + '</span>' +
      (d.doc ? '<br><span class="d">' + esc(d.doc.slice(0, 220)) + '</span>' : '') +
      '</td><td>' + labels + '</td><td>' + purpose + '</td></tr>');
  }}
  rows.innerHTML = out.join('');
  document.getElementById('count').textContent = shown + ' shown of ' + D.definitions.length +
    (shown >= 600 ? ' (narrow the search)' : '');
}}
q.addEventListener('input', render);
for (const id of ['lang','area','kind']) document.getElementById(id).addEventListener('change', render);
render();
</script></body></html>
"""


def load_index(out: str, code: int = 2) -> dict:
    p = Path(out) / "index.json"
    if not p.is_file():
        ref(code, f"REFUSED: {p} is missing. Build it: python3 scripts/codebook.py build --root <dir> --out {out}")
    try:
        index = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        ref(code, f"REFUSED: {p} is unreadable: {error}")
    if index.get("schema") != SCHEMA:
        ref(code, f"REFUSED: {p} declares schema {index.get('schema')!r}, expected {SCHEMA!r}")
    return index


def stale_book(index: dict, out: str, allow: bool, code: int = 2) -> None:
    """Refuse a book whose source files changed after the build.

    Measured 2026-11-25: a rename plus a two-line shift still served `function alpha @ src/A.sol:4-7`
    with no signal, so a row would cite a coordinate that no longer holds. `--allow-stale` reads the
    old tree deliberately.
    """
    if allow:
        return
    root = Path(index.get("root") or ".")
    limit = int(index.get("max_bytes") or 1_000_000)
    changed = []
    for row in index.get("files", []):
        want = row.get("sha256")
        if not want:
            continue
        body = read_text(root / row["path"], limit)
        if body is None or hashlib.sha256(body.encode("utf-8")).hexdigest() != want:
            changed.append(row["path"])
    if changed:
        more = " …" if len(changed) > 4 else ""
        ref(code, f"REFUSED: {out} is stale — {len(changed)} source file(s) changed since the build "
                  f"({', '.join(changed[:4])}{more}). Rebuild: python3 scripts/codebook.py build "
                  f"--root {root} --out {out}; or pass --allow-stale to read the old coordinates.")


def cmd_find(args) -> int:
    index = load_index(args.out)
    stale_book(index, args.out, getattr(args, "allow_stale", False))
    needle = args.query.lower()
    rows = []
    for d in index["definitions"]:
        if args.language and d["language"] != args.language:
            continue
        if args.kind and d["kind"] != args.kind:
            continue
        if args.label and not any(l["id"] == args.label for l in d["labels"]):
            continue
        hay = f"{d['name']} {d['signature']} {d['doc']} {d['file']}".lower()
        if needle not in hay:
            continue
        rows.append(d)
    if args.json:
        print(json.dumps(rows[: args.limit], indent=1, ensure_ascii=False))
        return 0
    if not rows:
        print(f"NO MATCH for {args.query!r} in {args.out} ({index['totals']['definitions']} definitions). "
              f"Narrow with --language/--kind/--label; absence is scoped to this book.")
        return 0
    for d in rows[: args.limit]:
        labels = ",".join(l["id"] for l in d["labels"]) or "-"
        print(f"{d['file']}:{d['line']}\t{d['language']}\t{d['kind']}\t{d['name']}\t[{labels}]\t{d['signature'][:140]}")
    print(f"shown {min(len(rows), args.limit)} of {len(rows)}")
    return 0


def cmd_explain(args) -> int:
    index = load_index(args.out)
    stale_book(index, args.out, getattr(args, "allow_stale", False))
    # A disambiguator is a path fragment, but the ambiguity message tells the caller to pass a
    # file:line, and that form matched nothing (measured on the ember book 2026-11-23: --file
    # contracts/libraries/AtomicLiquidityLib.sol:713 was refused for a symbol defined exactly there).
    # Strip a line suffix, and when the fragment matches no definition, name the files that do.
    def norm(f: str) -> str:
        return re.sub(r":\d+(-\d+)?$", "", f.strip())

    given = norm(args.file) if args.file else ""
    allhits = [d for d in index["definitions"] if d["name"] == args.symbol]
    hits = [d for d in allhits if given in d["file"]] if given else allhits
    if not hits:
        ci = [d for d in index["definitions"] if d["name"].lower() == args.symbol.lower()
              and (not given or given in d["file"])]
        hits = ci
    if not hits:
        where = sorted({d["file"] for d in allhits})[:10]
        hint = ("; ".join(f"{f}" for f in where)) if where else "nothing in this book defines it"
        ref(2, f"REFUSED: no definition named {args.symbol!r}"
               + (f" in files matching {given!r}" if given else "")
               + f" in {args.out}. Defined at: {hint}. "
                 f"Find one first: codebook find --query {args.symbol}")
    if len(hits) > 1 and not given:
        listing = "; ".join(f"{d['file']}:{d['line']}" for d in hits[:10])
        ref(2, f"REFUSED: {args.symbol!r} is defined {len(hits)} times — pass --file with one of these paths "
               f"(a path fragment; a :line suffix is ignored): {listing}")
    d = hits[0]
    # A container's `calls` is its whole body, so counting any definition whose calls mentions the
    # name credited `src/A.sol:2 A` as a caller of a function it merely contains.
    kind_of_container = {"contract", "interface", "library", "struct", "trait", "impl", "class",
                         "object", "type", "enum", "abi", "template", "macro"}
    callers = [x for x in index["definitions"]
               if x.get("kind") not in kind_of_container and d["name"] in (x.get("calls") or [])]
    record = {
        "id": d["id"], "name": d["name"], "kind": d["kind"], "language": d["language"],
        "where": f"{d['file']}:{d['line']}-{d['end_line']}", "signature": d["signature"],
        "visibility": d["visibility"], "container": d["container"], "args": d["args"],
        "doc": d["doc"], "calls": d["calls"],
        "callers": [f"{c['file']}:{c['line']} {c['name']}" for c in callers[:20]],
        "labels": d["labels"],
        "checklist": [{"label": l["id"], "area": l["area"], "invariants": l["invariants"],
                       "weaknesses": l["weaknesses"]} for l in d["labels"]],
    }
    if args.json:
        print(json.dumps(record, indent=1, ensure_ascii=False))
        return 0
    print(f"{record['kind']} {record['name']}  [{record['visibility']}]  {record['where']}")
    print(f"  {record['signature']}")
    if record["container"]:
        print(f"  container: {record['container']}")
    if record["doc"]:
        print(f"  doc: {record['doc']}")
    if record["args"]:
        print(f"  args: {', '.join(record['args'])}")
    print(f"  calls ({len(record['calls'])}): {', '.join(record['calls'][:15]) or '-'}")
    print(f"  called by ({len(callers)}): " + ("; ".join(record["callers"][:8]) or "-"))
    if not record["labels"]:
        print("  label: NONE — this definition matched no catalogue row; it is a GAP, not a pass")
        return 0
    for l in record["labels"]:
        print(f"  label {l['id']} area={l['area']} basis={l.get('basis','?')}")
        print(f"    purpose: {l['purpose']}")
        print(f"    invariants: {l['invariants']}")
        print(f"    weaknesses: {l['weaknesses']}")
        print(f"    source: {l['source']}")
    return 0


def cmd_stats(args) -> int:
    index = load_index(args.out)
    t = index["totals"]
    out = {
        "book": args.out, "title": index["title"], "root": index["root"],
        "generated_at": index["generated_at"], "files": t["files"], "definitions": t["definitions"],
        "labelled": t["labelled"], "unlabelled": t["unlabelled"],
        "label_coverage": pct(t["labelled"], t["definitions"]),
        "files_by_language": t["files_by_language"],
        "definitions_by_language": t["definitions_by_language"],
        "unsupported": len(index["unsupported"]),
        "labels_in_catalogue": len(index["labels"]),
        "languages_with_zero_labels": sorted({
            d["language"] for d in index["definitions"] if not d["labels"]}),
        "checkable_definitions": sum(
            1 for d in index["definitions"]
            if any(lb["id"] not in INDEX_ONLY_LABELS for lb in (d.get("labels") or []))),
        "index_only_hits": sum(
            1 for d in index["definitions"] for lb in (d.get("labels") or [])
            if lb["id"] in INDEX_ONLY_LABELS),
    }
    out["checkable_coverage"] = pct(out["checkable_definitions"], t["definitions"])
    if args.json:
        print(json.dumps(out, indent=1))
        return 0
    print(f"{out['title']}  ({out['generated_at']})")
    print(f"  root {out['root']}")
    print(f"  files {out['files']} | definitions {out['definitions']} | label coverage {out['label_coverage']}")
    for lang in sorted(out["definitions_by_language"], key=lambda k: -out["definitions_by_language"][k]):
        print(f"    {lang:12s} files {out['files_by_language'].get(lang,0):5d}  defs {out['definitions_by_language'][lang]:6d}")
    print(f"  checkable coverage {out['checkable_definitions']} of {out['definitions']} definitions "
          f"({out['checkable_coverage']}) carry an area label with invariants")
    print(f"  index-only labels {out['index_only_hits']} (K01/K02/K03 name the construct, they describe no check)")
    print(f"  catalogue rows {out['labels_in_catalogue']} | unsupported files {out['unsupported']}")
    print(f"  languages with unlabelled definitions: {', '.join(out['languages_with_zero_labels']) or '-'}")
    return 0


def cmd_classify(args) -> int:
    index = load_index(args.out, code=2)
    labels = load_labels(Path(args.labels))
    if not labels:
        ref(3, f"REFUSED: no label catalogue at {args.labels}")
    labelled, gaps = classify(index["definitions"], labels, include_doc=bool(getattr(args, "include_doc", False)))
    write_labels_tsv(Path(args.out), labelled, gaps)
    index["totals"]["labelled"] = len(labelled)
    index["totals"]["unlabelled"] = len(gaps)
    index["labels"] = [{k: v for k, v in r.items() if not k.startswith("_")} for r in labels]
    (Path(args.out) / "index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    (Path(args.out) / "BOOK.md").write_text(render_book(index, labelled, gaps), encoding="utf-8")
    (Path(args.out) / "index.html").write_text(render_html(index), encoding="utf-8")
    print(f"classify: {len(labels)} catalogue rows -> labelled {len(labelled)} "
          f"({pct(len(labelled), len(index['definitions']))}), gaps {len(gaps)}")
    per_area: dict[str, int] = {}
    for d in labelled:
        for lb in d["labels"]:
            per_area[lb["area"]] = per_area.get(lb["area"], 0) + 1
    print("  by area: " + ", ".join(f"{k}={v}" for k, v in sorted(per_area.items(), key=lambda x: -x[1])[:12]))
    return 0



def cmd_areas(args) -> int:
    """Per-target, per-area coverage: which areas a book actually covers for each repo."""
    index = load_index(args.out)
    defs = index["definitions"]
    per: dict[str, dict[str, int]] = {}
    totals: dict[str, int] = {}
    for d in defs:
        top = d["file"].split("/")[0]
        totals[top] = totals.get(top, 0) + 1
        for lb in d.get("labels") or []:
            if lb["id"] in INDEX_ONLY_LABELS:
                continue
            per.setdefault(top, {})
            per[top][lb["area"]] = per[top].get(lb["area"], 0) + 1
    wanted = args.target
    rows = sorted(totals.items(), key=lambda kv: -kv[1])
    if wanted:
        rows = [r for r in rows if r[0] == wanted]
    print(f"area coverage per target ({args.out})")
    print(f"  {'target':28s} {'defs':>7s} {'checkable':>9s}  areas")
    for top, total in rows:
        areas = per.get(top, {})
        checkable = sum(areas.values())
        top_areas = ", ".join(f"{k}={v}" for k, v in sorted(areas.items(), key=lambda kv: -kv[1])[:8])
        print(f"  {top[:28]:28s} {total:7d} {checkable:9d}  {top_areas or 'GAP: no area label in this target'}")
    return 0

def cmd_ingest(args) -> int:
    """Fetch one reference page into the book with provenance. Bounded, never a crawl."""
    import urllib.request

    out = Path(args.out)
    ref_dir = out / "reference"
    ref_dir.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(args.url, headers={"User-Agent": "codebook/1 (+local audit workspace)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read(2_000_000)
    except Exception as error:  # noqa: BLE001 - reported, not swallowed
        ref(2, f"REFUSED: fetch failed for {args.url}: {error}")
    text = raw.decode("utf-8", errors="replace")
    stripped = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", text)
    stripped = re.sub(r"(?s)<[^>]+>", " ", stripped)
    stripped = html.unescape(re.sub(r"[ \t]+", " ", stripped))
    stripped = re.sub(r"\n{3,}", "\n\n", stripped).strip()
    slug = args.slug or re.sub(r"[^a-z0-9]+", "-", args.url.lower()).strip("-")[:60]
    digest = hashlib.sha256(raw).hexdigest()
    path = ref_dir / f"{slug}.md"
    header = (f"<!-- codebook reference: {args.url}\n     fetched {now()} | bytes {len(raw)} | sha256 {digest}\n"
              f"     label {args.label or '-'} -->\n\n")
    path.write_text(header + stripped[:400_000] + "\n", encoding="utf-8")
    print(f"ingested {args.url}")
    print(f"  -> {path} ({len(raw)} bytes, sha256 {digest[:16]}...)")
    print("  NOTE: a reference page is context, not evidence; label rows cite it, findings do not.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="codebook: labelled code book")
    sub = parser.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build")
    b.add_argument("--root", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--title")
    b.add_argument("--max-bytes", type=int, default=1_000_000)
    b.add_argument("--exclude", action="append", default=[])
    b.add_argument("--only", help="comma-separated subdirectories of --root to walk (code only)")
    b.add_argument("--include-doc", action="store_true", help="also match labels against docstrings (off by default: negation in prose mislabels)")
    b.add_argument("--labels", default="config/codebook-labels.tsv")
    b.set_defaults(func=build)

    c = sub.add_parser("classify")
    c.add_argument("--out", required=True)
    c.add_argument("--labels", default="config/codebook-labels.tsv")
    c.add_argument("--include-doc", action="store_true")
    c.set_defaults(func=cmd_classify)

    f = sub.add_parser("find")
    f.add_argument("--out", required=True)
    f.add_argument("--query", default="", help="substring over name/signature/doc/file; may be empty when a filter is given")
    f.add_argument("--language")
    f.add_argument("--kind")
    f.add_argument("--label")
    f.add_argument("--limit", type=int, default=40)
    f.add_argument("--json", action="store_true")
    f.add_argument("--allow-stale", action="store_true",
                   help="read a book whose source files changed after the build (coordinates are the old tree's)")
    f.set_defaults(func=cmd_find)

    e = sub.add_parser("explain")
    e.add_argument("--out", required=True)
    e.add_argument("--symbol", required=True)
    e.add_argument("--file")
    e.add_argument("--json", action="store_true")
    e.add_argument("--allow-stale", action="store_true",
                   help="read a book whose source files changed after the build (coordinates are the old tree's)")
    e.set_defaults(func=cmd_explain)

    s = sub.add_parser("stats")
    s.add_argument("--out", required=True)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_stats)

    a = sub.add_parser("areas")
    a.add_argument("--out", required=True)
    a.add_argument("--target")
    a.set_defaults(func=cmd_areas)

    i = sub.add_parser("ingest")
    i.add_argument("--out", required=True)
    i.add_argument("--url", required=True)
    i.add_argument("--label")
    i.add_argument("--slug")
    i.set_defaults(func=cmd_ingest)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
