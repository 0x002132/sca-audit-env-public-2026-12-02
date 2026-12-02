#!/usr/bin/env python3
"""
audit_brain.py — retrieval + grounding for the defensive audit brain.
Read-only against solodit.db + checklist/ + knowledge/. Wired via ./ relative
paths from project .dsh/. No plugin, no daemon.

Subcommands:
  route   --signals "..." [--runtime evm] [--evidence "file:line"]  -> vulnerability terms + testing methods
  lookup  --term "Oracle Manipulation" [--runtime evm] [--signals "..."] [--limit 5]
          -> evidence bundle (checklist + knowledge refs + top-N findings)
  prior-art --query "..." [--runtime evm] [--limit 50] -> untagged-inclusive full-FTS prior-art search
  finding --id <id> [--max-chars 20000] -> bounded full-text report for mechanism comparison
  corpus-batch --after-id <id> --max-id <id> --out <path> -> complete, paginated unfiltered report-body export
  gaps    [--out path] -> measured tag-coverage gaps from read-only corpus stats
  validate --report report.json --evidence evidence.json   -> grounding gate (fail-closed)
  render   (disabled; generate reports only with report_generator.py)

Doctrine: retrieval != learning; a citation is not proof of a bug; UNRESOLVED
never auto-promotes. Grounding = references exist + were retrieved + hash matches.
"""
import sqlite3, json, os, sys, re, hashlib, argparse, gzip
from collections import Counter
from datetime import datetime
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)          # /root/SMART_CONTRACT_AUDIT/
# DSH_DSH_ROOT_HOME lets a second runtime (a DSH profile, a sandbox) read its OWN copy of
# the corpus instead of the live one. Unset means the workspace .dsh/, exactly as before.
DSH_ROOT = os.environ.get("DSH_DSH_ROOT_HOME") or os.path.join(PROJECT, ".dsh")  # .dsh/
INDEX_PATH = os.path.join(DSH_ROOT, "audit", "index.json")
if HERE not in sys.path:
    sys.path.insert(0, HERE)

def load_index():
    with open(INDEX_PATH) as f:
        return json.load(f)

def db_path(idx):
    return os.path.join(DSH_ROOT, idx["paths"]["db"])

def connect_readonly(path):
    uri = f"file:{quote(os.path.abspath(path), safe='/')}?mode=ro"
    return sqlite3.connect(uri, uri=True)

def norm(s): return re.sub(r'[^a-z0-9]+',' ',(s or '').lower()).strip()

def sha256_file(p):
    h = hashlib.sha256()
    with open(p,'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()

# ───────────────────────── ROUTE ─────────────────────────
# Synonym map: code identifiers and business-surface signals -> canonical security terms.
SYNONYM_MAP = {
    'oracle manipulation': ['slot0', 'getprice', 'latestRoundData', 'pricefeed', 'sqrtPriceX96', 'twap', 'aggregator', 'getreserves', 'oracle', 'price'],
    'reentrancy': ['call{value', 'delegatecall', 'callback', 'onERC721Received', 'onERC1155Received', 'hook', 'transferFrom', 'safeTransfer', 'reenter', 'recursive'],
    'denial of service': ['loop', 'unbounded', 'for(', 'while(', 'push', 'iterate', 'gaslimit', 'blockgaslimit', 'revert', 'griefing'],
    'liquidation': ['liquidate', 'closefactor', 'healthfactor', 'collateral', 'borrow', 'repay', 'undercollateralized', 'baddebt', 'seize'],
    'flash loan': ['flashloan', 'flashloan', 'flash', 'borrow', 'atomic', 'callback', 'executeOperation', 'onFlashLoan'],
    'front-running': ['mempool', 'sandwich', 'frontrun', 'commit', 'reveal', 'sequencer', 'mev', 'backrun', 'priorityfee'],
    'access control': ['onlyowner', 'onlyadmin', 'onlyrole', 'require(msg.sender', 'tx.origin', 'modifier', 'auth', 'privileged', 'admin', 'owner', 'governance'],
    'weird erc20': ['transferfrom', 'approve', 'allowance', 'balanceof', 'fee', 'rebasing', 'blacklist', 'hook', 'erc777', 'return'],
    'integer overflow': ['unchecked', 'safeerc20', 'safemath', 'overflow', 'underflow', 'wrap', 'cast', 'uint', 'int'],
    'precision loss': ['rounding', 'precision', 'decimal', 'division', 'denominator', 'multiply', 'diviseprior', 'truncation', 'shares', 'converttoassets', 'converttoshares', 'totalassets'],
    'first depositor': ['first depositor', 'inflation attack', 'donation attack', 'virtual offset', 'share inflation', 'empty vault'],
    'wrong math': ['solvency', 'insolvency', 'accounting', 'liabilities', 'total liabilities', 'asset backing', 'balance sheet'],
    'race condition': ['race condition', 'state race', 'approval race', 'cross transaction ordering'],
    'slippage': ['slippage', 'amountoutmin', 'minamountout', 'minimum output', 'deadline'],
    'signature verification': ['ecrecover', 'signature', 'nonce', 'deadline', 'domainseparator', 'eip712', 'permit', 'signedmessage', 'malleab'],
    'cross chain': ['bridge', 'bridged', 'crosschain', 'sourcechain', 'destinationchain', 'message relay', 'relay message', 'chainid', 'replay', 'wormhole', 'layerzero', 'ccip'],
    'proxy / upgrade': ['delegatecall', 'proxy', 'implementation', 'initialize', 'upgradeTo', 'storage', 'slot', 'uups', 'transparent', 'beacon'],
}

TESTING_METHODS = {
    "property_based_fuzz": ["fuzz", "fuzzing", "fuzzer", "property based testing"],
    "stateful_invariant": ["invariant", "handler based", "call sequence", "transaction sequence"],
    "stateless_fuzz": ["stateless fuzz", "parameter fuzz", "testfuzz", "fuzz input"],
    "panic_and_boundary": ["panic", "panic code", "underflow", "overflow", "division by zero", "boundary testing", "edge case"],
    "multi_actor_sequence": ["actor simulation", "multi user", "multi-user", "multiple actors", "vm prank", "user sequence"],
    "differential_fuzz": ["differential fuzz", "reference model", "differential testing"],
    "symbolic_execution": ["symbolic execution", "concolic testing", "halmos", "mythril"],
    "mutation_testing": ["mutation testing", "mutant testing", "mutational testing"],
    "fork_and_environment": ["fork testing", "mainnet fork", "vm warp", "vm roll", "environment fuzz"],
}

ROUTE_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "check", "contract", "for",
    "from", "in", "is", "it", "of", "on", "or", "smart", "the", "to", "with",
}

DOC_STOP_WORDS = ROUTE_STOP_WORDS | {
    "amount", "audit", "before", "call", "code", "contract", "evm", "external", "foundry",
    "function", "input", "path", "security", "solidity", "state", "target", "test", "testing",
    "token", "update", "user",
}
LOCAL_DOC_GENERIC_TERMS = {"math", "wrong"}
LOCAL_DOC_STOP_WORDS = DOC_STOP_WORDS | LOCAL_DOC_GENERIC_TERMS
NON_EVM_PATH_MARKERS = {
    "algorand", "aptos", "anchor", "cairo", "clarity", "cosmos", "cosmwasm", "ink",
    "near", "solana", "starknet", "substrate", "sui", "tezos", "ton",
}


def local_document_matches_runtime(path, runtime):
    if (runtime or "any").lower() not in {"evm", "ethereum", "solidity"}:
        return True
    segments = [norm(segment) for segment in path.replace("\\", "/").split("/")]
    for segment in segments:
        tokens = set(segment.split())
        if tokens & NON_EVM_PATH_MARKERS:
            return False
        if segment == "move" or any(
            phrase in segment for phrase in ("move auditor", "move language", "move security", "move smart contract")
        ):
            return False
    return True


def synonym_matches(signals, synonym):
    normalized_signals = norm(signals)
    normalized_synonym = norm(synonym)
    if not normalized_synonym:
        return False
    if " " in normalized_synonym:
        return f" {normalized_synonym} " in f" {normalized_signals} "
    return normalized_synonym in set(normalized_signals.split())


def classify_testing_methods(signals):
    return [
        method for method, phrases in TESTING_METHODS.items()
        if any(synonym_matches(signals, phrase) for phrase in phrases)
    ]


def fts_query_for(term, signals):
    tokens = re.findall(r"[a-z0-9]+", norm(f"{term} {signals}"))
    selected = []
    for token in tokens:
        if len(token) < 3 or token in DOC_STOP_WORDS or token in selected:
            continue
        selected.append(token)
        if len(selected) == 16:
            break
    return " OR ".join(f'"{token}"' for token in selected), selected


# The corpus language each audited runtime draws its precedent from. The
# corpus names are the ones in the languages table; the runtimes are the ones
# the audit uses.
LANGUAGE_BY_RUNTIME = {
    "evm": "solidity",
    "ethereum": "solidity",
    "solidity": "solidity",
    "move": "move",
    "sui": "move",
    "rust": "rust",
    "solana": "rust",
    "anchor": "rust",
    "go": "go",
    "cairo": "cairo",
    "starknet": "cairo",
    "vyper": "vyper",
    "typescript": "typescript",
    "ts": "typescript",
    "javascript": "javascript",
    "js": "javascript",
    "python": "python",
}

# How much a precedent of the audited runtime outranks one of another language.
# It has to dominate the impact score, because the impact score is what orders
# a cross language pool of forty thousand Solidity findings.
LANGUAGE_MATCH_BOOST = 40

# How deep the search looks for the precedent of the runtime, so a Move audit
# still finds its Move findings when they sit deep in the FTS order.
LANGUAGE_POOL = 200


def language_first(rows, target_language, limit, severity_first=False):
    """The rows of the target language first, inside the order they came in.

    A hard language filter would drop the seven thousand findings the corpus
    does not label and would leave a Move audit with the seventy four Move
    findings it holds, so the language ranks instead of filters, and the mix
    of what came back is recorded next to it.

    The C/H list keeps the severity order, because a Critical body of another
    language still outranks a High body of the audited one. The language only
    decides inside a severity, so a Move audit reads the Move body first
    among the bodies of the same severity.
    """
    if not target_language:
        return rows[:limit]
    needle = "," + target_language + ","

    def key(item):
        langs = "," + str(item[5] or "").lower() + ","
        language_rank = 0 if needle in langs else 1
        if severity_first:
            return (item[8], language_rank, item[7])
        return (language_rank, item[7])

    return sorted(rows, key=key)[:limit]


def prior_art_search(cur, query, limit=50, runtime="any", match_mode="all"):
    """Search all finding rows, including records without vulnerability tags.

    The search is not filtered by language. The language of the audited runtime
    ranks its own precedent first, and the language mix of the bodies that came
    back is recorded, so a cross language precedent is read as one.
    """
    _, tokens = fts_query_for(query, "")
    if match_mode not in {"all", "any"}:
        raise ValueError("match_mode must be 'all' or 'any'")
    fts_query = (" AND " if match_mode == "all" else " OR ").join(f'"{token}"' for token in tokens)
    limit = max(1, min(int(limit), 50))
    if not fts_query:
        return {
            "query": query,
            "runtime": runtime,
            "status": "NO_SEARCH_TERMS",
            "search_scope": "all findings_fts rows; no vulnerability-tag join",
            "query_tokens": [],
            "mode": match_mode,
            "match_mode": match_mode,
            "match_count": 0,
            "impact_counts": {},
            "untagged_impact_counts": {},
            "untagged_match_count": 0,
            "untagged_priority_match_count": 0,
            "top_findings": [],
            "top_chm_findings": [],
            "returned_finding_ids": [],
            "novelty_status": "UNRESOLVED",
            "corpus_observation": "unknown",
            "interpretation": "No lexical search was run; novelty remains unresolved.",
        }

    impact_rows = cur.execute("""
        SELECT COALESCE(NULLIF(UPPER(TRIM(f.impact)), ''), 'UNSPECIFIED') AS impact,
               COUNT(*) AS matched,
               SUM(CASE WHEN NOT EXISTS (
                   SELECT 1 FROM finding_vuln_tags fvt WHERE fvt.finding_id = f.id
               ) THEN 1 ELSE 0 END) AS untagged
        FROM findings_fts
        JOIN findings f ON f.id = findings_fts.rowid
        WHERE findings_fts MATCH ?
        GROUP BY COALESCE(NULLIF(UPPER(TRIM(f.impact)), ''), 'UNSPECIFIED')
    """, (fts_query,)).fetchall()
    impact_counts = {str(row[0]): int(row[1]) for row in impact_rows}
    untagged_impact_counts = {str(row[0]): int(row[2] or 0) for row in impact_rows}
    match_count = sum(impact_counts.values())
    untagged_match_count = sum(int(row[2] or 0) for row in impact_rows)
    priority_impacts = {"CRITICAL", "HIGH", "MEDIUM"}
    untagged_priority_match_count = sum(
        int(row[2] or 0) for row in impact_rows if str(row[0]).upper() in priority_impacts
    )

    select_fields = """
        SELECT f.id, f.title, f.impact, f.protocol_name, f.finders,
               COALESCE(f.languages, '') AS languages,
               snippet(findings_fts, 1, '[', ']', ' … ', 24) AS content_excerpt,
               bm25(findings_fts) AS fts_rank,
               CASE UPPER(TRIM(COALESCE(f.impact, ''))) WHEN 'CRITICAL' THEN 0
                    WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END AS impact_rank
        FROM findings_fts
        JOIN findings f ON f.id = findings_fts.rowid
        WHERE findings_fts MATCH ?
    """
    target_language = LANGUAGE_BY_RUNTIME.get((runtime or "any").lower())
    pool = max(limit, LANGUAGE_POOL)
    common_pool = cur.execute(
        select_fields + " ORDER BY fts_rank, f.id LIMIT ?", (fts_query, pool)
    ).fetchall()
    chm_pool = cur.execute(
        select_fields + " AND UPPER(TRIM(COALESCE(f.impact, ''))) IN ('CRITICAL', 'HIGH', 'MEDIUM')"
        " ORDER BY CASE UPPER(TRIM(f.impact)) WHEN 'CRITICAL' THEN 0"
        " WHEN 'HIGH' THEN 1 ELSE 2 END, fts_rank, f.id LIMIT ?",
        (fts_query, pool),
    ).fetchall()
    common_rows = language_first(common_pool, target_language, limit)
    chm_rows = language_first(chm_pool, target_language, limit, severity_first=True)

    def serialize(row):
        return {
            "finding_id": row[0],
            "title": row[1],
            "impact": row[2],
            "protocol": row[3],
            "finders": row[4],
            "languages": row[5],
            "excerpt": row[6],
        }

    top_findings = [serialize(row) for row in common_rows]
    top_chm_findings = [serialize(row) for row in chm_rows]
    language_mix = {}
    for item in top_findings + top_chm_findings:
        for name in str(item.get("languages") or "").split(","):
            name = name.strip().lower()
            if name:
                language_mix[name] = language_mix.get(name, 0) + 1
    language_total = sum(language_mix.values())
    target_language_share = (
        round(100.0 * language_mix.get(target_language, 0) / language_total, 1)
        if language_total and target_language
        else None
    )
    returned_ids = list(dict.fromkeys(
        item["finding_id"] for item in top_findings + top_chm_findings
    ))
    return {
        "query": query,
        "runtime": runtime,
        "target_language": target_language,
        "language_mix": language_mix,
        "target_language_share": target_language_share,
        "status": "MATCHES_FOUND" if match_count else "NO_LEXICAL_MATCH",
        "search_scope": "all findings_fts rows; no vulnerability-tag join",
        "match_mode": "AND across normalized query tokens" if match_mode == "all" else "OR across normalized query tokens",
        "mode": match_mode,
        "query_tokens": tokens,
        "match_count": match_count,
        "impact_counts": impact_counts,
        "untagged_impact_counts": untagged_impact_counts,
        "untagged_match_count": untagged_match_count,
        "untagged_priority_match_count": untagged_priority_match_count,
        "result_limit_per_list": limit,
        "top_findings": top_findings,
        "top_chm_findings": top_chm_findings,
        "returned_finding_ids": returned_ids,
        "novelty_status": "UNRESOLVED",
        "corpus_observation": "observed_in_scope" if match_count else "not_observed_in_scope",
        "interpretation": (
            "A lexical match is prior-art material to compare by mechanism, trigger, preconditions, "
            "path, and impact; it is not proof of validity or duplication."
            if match_count else
            "No lexical match was observed in this query and corpus scope; this does not establish novelty."
        ),
    }


def validate_prior_art_searches(cur, searches):
    """Re-run claimed corpus searches so evidence cannot invent IDs or counts."""
    errors = []
    observed_ids = set()
    if not isinstance(searches, list) or not searches:
        return ["evidence manifest has no prior_art_searches"], observed_ids
    for index, search in enumerate(searches):
        if not isinstance(search, dict):
            errors.append(f"prior_art_searches[{index}] must be a JSON object")
            continue
        query = search.get("query")
        if not isinstance(query, str) or not query.strip():
            errors.append(f"prior_art_searches[{index}] has no non-empty query")
            continue
        try:
            limit = int(search.get("result_limit_per_list", 50))
            actual = prior_art_search(
                cur, query, limit, search.get("runtime", "any"), search.get("mode", "all")
            )
        except (TypeError, ValueError, sqlite3.Error) as exc:
            errors.append(f"prior_art_searches[{index}] could not be reproduced: {exc}")
            continue
        if actual["status"] == "NO_SEARCH_TERMS":
            errors.append(f"prior_art_searches[{index}] query has no searchable terms")
        if search.get("match_count") != actual["match_count"]:
            errors.append(f"prior_art_searches[{index}] match_count does not match the current corpus")
        if search.get("mode", "all") != actual["mode"]:
            errors.append(f"prior_art_searches[{index}] mode does not match the reproducible search")
        claimed_ids = search.get("returned_finding_ids")
        if not isinstance(claimed_ids, list) or list(map(str, claimed_ids)) != list(map(str, actual["returned_finding_ids"])):
            errors.append(f"prior_art_searches[{index}] returned_finding_ids do not match the reproducible search")
        if search.get("impact_counts") != actual["impact_counts"]:
            errors.append(f"prior_art_searches[{index}] impact_counts do not match the current corpus")
        if search.get("untagged_impact_counts") != actual["untagged_impact_counts"]:
            errors.append(f"prior_art_searches[{index}] untagged_impact_counts do not match the current corpus")
        if search.get("untagged_match_count") != actual["untagged_match_count"]:
            errors.append(f"prior_art_searches[{index}] untagged_match_count does not match the current corpus")
        if search.get("untagged_priority_match_count") != actual["untagged_priority_match_count"]:
            errors.append(f"prior_art_searches[{index}] untagged_priority_match_count does not match the current corpus")
        observed_ids.update(map(str, actual["returned_finding_ids"]))
    return errors, observed_ids


def finding_detail(cur, finding_id, max_chars=20000):
    max_chars = max(1000, min(int(max_chars), 50000))
    row = cur.execute("""
        SELECT id, title, impact, protocol_name, finders, COALESCE(languages, ''),
               COALESCE(content, '')
        FROM findings WHERE id = ?
    """, (finding_id,)).fetchone()
    if not row:
        return None
    content = row[6]
    return {
        "finding_id": row[0],
        "title": row[1],
        "impact": row[2],
        "protocol": row[3],
        "finders": row[4],
        "languages": row[5],
        "content_chars": len(content),
        "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "truncated": len(content) > max_chars,
        "content": content[:max_chars],
        "retrieval_note": "Prior-art context only; this report does not prove the target candidate's validity or novelty.",
    }


def corpus_batch(cur, after_id=0, limit=100, max_id=None):
    """Export one complete-body page from findings, without tag/runtime filters."""
    after_id = int(after_id)
    limit = int(limit)
    if after_id < 0:
        raise ValueError("after_id must be non-negative")
    if limit < 1 or limit > 100:
        raise ValueError("limit must be between 1 and 100")
    if after_id > 0 and max_id is None:
        raise ValueError("max_id is required when resuming after the first page")

    current_max_id = int(cur.execute("SELECT COALESCE(MAX(id), 0) FROM findings").fetchone()[0])
    scope_max_id = current_max_id if max_id is None else int(max_id)
    if scope_max_id < 0 or scope_max_id != current_max_id:
        raise ValueError("max_id must match the current corpus maximum; restart paging if the corpus changed")
    if after_id > scope_max_id:
        raise ValueError("after_id cannot exceed max_id")

    total_rows = int(cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0])
    rows = cur.execute("""
        SELECT id, title, impact, protocol_name, finders,
               COALESCE(languages, ''), COALESCE(content, '')
        FROM findings
        WHERE id > ? AND id <= ?
        ORDER BY id
        LIMIT ?
    """, (after_id, scope_max_id, limit + 1)).fetchall()
    has_more = len(rows) > limit
    selected = rows[:limit]
    records = []
    for row in selected:
        content = row[6]
        records.append({
            "finding_id": int(row[0]),
            "title": row[1] or "",
            "impact": row[2],
            "protocol": row[3],
            "finders": row[4],
            "languages": row[5],
            "content_chars": len(content),
            "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
            "content_truncated": False,
            "content": content,
        })
    canonical_records = json.dumps(records, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    last_id = records[-1]["finding_id"] if records else after_id
    return {
        "status": "PAGE_EXPORTED",
        "scope": "all findings rows ordered by id; no vulnerability-tag or runtime filter",
        "database_read_only": True,
        "total_rows_at_or_below_max_id": total_rows,
        "max_id": scope_max_id,
        "after_id": after_id,
        "last_id": last_id,
        "next_after_id": last_id if has_more else None,
        "has_more": has_more,
        "is_final_page": not has_more,
        "returned_rows": len(records),
        "empty_content_rows": sum(not item["content"] for item in records),
        "truncated_rows": 0,
        "batch_sha256": hashlib.sha256(canonical_records.encode("utf-8")).hexdigest(),
        "records": records,
        "interpretation": "This exports evidence for batch review; export completion is not semantic review, validity, or novelty certification.",
    }


def cmd_corpus_batch(args):
    idx = load_index()
    db = connect_readonly(db_path(idx))
    try:
        result = corpus_batch(db.cursor(), args.after_id, args.limit, args.max_id)
    finally:
        db.close()

    output_path = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fd = None
    try:
        fd = os.open(output_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            fd = None
            json.dump(result, output, ensure_ascii=False, indent=2)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
    except FileExistsError:
        print(json.dumps({"status": "OUTPUT_EXISTS", "path": output_path}), file=sys.stderr)
        sys.exit(1)
    except Exception:
        if fd is not None:
            os.close(fd)
        try:
            os.unlink(output_path)
        except FileNotFoundError:
            pass
        raise
    print(json.dumps({
        "status": result["status"],
        "path": output_path,
        "returned_rows": result["returned_rows"],
        "total_rows_at_or_below_max_id": result["total_rows_at_or_below_max_id"],
        "max_id": result["max_id"],
        "last_id": result["last_id"],
        "next_after_id": result["next_after_id"],
        "has_more": result["has_more"],
        "is_final_page": result["is_final_page"],
        "batch_sha256": result["batch_sha256"],
        "database_read_only": True,
    }, indent=2))


def _search_local_documents_uncached(directory, term, signals, limit, runtime):
    if not os.path.isdir(directory):
        return {"status": "unavailable", "scanned_files": 0, "matched_files": 0, "results": []}

    term_tokens = list(dict.fromkeys(
        token for token in re.findall(r"[a-z0-9]+", norm(term))
        if len(token) >= 3 and token not in LOCAL_DOC_STOP_WORDS
    ))
    query_tokens = []
    for token in re.findall(r"[a-z0-9]+", norm(f"{term} {signals}")):
        if len(token) < 3 or token in LOCAL_DOC_STOP_WORDS or token in query_tokens:
            continue
        query_tokens.append(token)
        if len(query_tokens) == 20:
            break
    term_phrase = norm(term)
    if term_phrase and set(term_phrase.split()) <= LOCAL_DOC_GENERIC_TERMS:
        term_phrase = ""
    scanned = 0
    unreadable = []
    matches = []
    allowed_extensions = {".md", ".markdown", ".txt", ".csv", ".rst"}

    for current, _, filenames in os.walk(directory):
        for filename in filenames:
            if os.path.splitext(filename)[1].lower() not in allowed_extensions:
                continue
            path = os.path.join(current, filename)
            scanned += 1
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as source:
                    content = source.read()
            except OSError:
                unreadable.append(os.path.relpath(path, PROJECT))
                continue

            relative_path = os.path.relpath(path, PROJECT).replace(os.sep, "/")
            if not local_document_matches_runtime(relative_path, runtime):
                continue
            path_tokens = set(re.findall(r"[a-z0-9]+", norm(relative_path)))
            content_tokens = Counter(re.findall(r"[a-z0-9]+", norm(content)))
            heading = next((line.lstrip("# ").strip() for line in content.splitlines() if line.startswith("# ")), filename)
            heading_tokens = set(re.findall(r"[a-z0-9]+", norm(heading)))
            matched_terms = []
            score = 0
            for token in query_tokens:
                if token in path_tokens:
                    score += 28 if token in term_tokens else 5
                    matched_terms.append(token)
                count = content_tokens.get(token, 0)
                if count:
                    if token in term_tokens:
                        score += min(count, 4) * 3
                    else:
                        score += min(count, 2)
                    if token not in matched_terms:
                        matched_terms.append(token)
                if token in heading_tokens:
                    score += 18 if token in term_tokens else 4

            normalized_content = norm(content)
            if term_phrase and term_phrase in normalized_content:
                score += 20
            primary_match = any(token in path_tokens or token in heading_tokens or content_tokens.get(token, 0) for token in term_tokens)
            secondary_matches = sum(
                1 for token in query_tokens
                if token not in term_tokens and (token in path_tokens or token in heading_tokens or content_tokens.get(token, 0))
            )
            if not primary_match and secondary_matches < 2:
                continue

            check_match = re.search(r"(?im)^\s*[-*]?\s*\*\*Check ID:\*\*\s*(\d+)", content)
            check_id = check_match.group(1) if check_match else None
            category_match = re.search(r"(?im)^\s*[-*]?\s*\*\*Category:\*\*\s*(.+?)\s*$", content)

            search_positions = []
            raw_lower = content.lower()
            raw_phrase = term.lower()
            if raw_phrase:
                phrase_at = raw_lower.find(raw_phrase)
                if phrase_at >= 0:
                    search_positions.append(phrase_at)
            if not search_positions:
                for token in matched_terms:
                    token_match = re.search(rf"\b{re.escape(token)}\b", raw_lower)
                    if token_match:
                        search_positions.append(token_match.start())
                        break
            position = search_positions[0] if search_positions else 0
            start = max(0, position - 180)
            excerpt = " ".join(content[start:start + 900].split())
            matches.append({
                "path": relative_path,
                "title": heading,
                "score": score,
                "matched_terms": matched_terms[:12],
                "check_id": check_id,
                "category": category_match.group(1).strip() if category_match else None,
                "excerpt": excerpt,
            })

    matches.sort(key=lambda item: (-item["score"], item["path"]))
    return {
        "status": "partial" if unreadable else "complete",
        "scanned_files": scanned,
        "matched_files": len(matches),
        "unreadable_count": len(unreadable),
        "unreadable_paths": unreadable[:5],
        "runtime_filter": (runtime or "any").lower(),
        "results": matches[:max(1, limit)],
    }


def search_local_documents(directory, term, signals, limit, runtime="any"):
    if not os.path.isdir(directory):
        return {"status": "unavailable", "scanned_files": 0, "matched_files": 0, "results": []}

    root = os.path.realpath(directory)
    try:
        inside_project = os.path.commonpath((os.path.realpath(PROJECT), root)) == os.path.realpath(PROJECT)
    except ValueError:
        inside_project = False
    if not inside_project:
        result = _search_local_documents_uncached(directory, term, signals, limit, runtime)
        result["cache_status"] = "not_cached_outside_project"
        result["runtime_filter"] = (runtime or "any").lower()
        return result

    allowed_extensions = {".md", ".markdown", ".txt", ".csv", ".rst"}
    signature = []
    for current, _, filenames in os.walk(root):
        for filename in filenames:
            if os.path.splitext(filename)[1].lower() not in allowed_extensions:
                continue
            path = os.path.join(current, filename)
            try:
                stat = os.stat(path)
            except OSError:
                continue
            relative = os.path.relpath(path, root).replace(os.sep, "/")
            signature.append([relative, stat.st_size, stat.st_mtime_ns])
    signature.sort(key=lambda entry: entry[0])

    cache_key = hashlib.sha256(root.encode("utf-8")).hexdigest()[:20]
    cache_path = os.path.join(DSH_ROOT, "audit", f".local-doc-index-{cache_key}.json.gz")
    documents = None
    unreadable = []
    cache_status = "rebuilt"
    cache_warning = None
    try:
        with gzip.open(cache_path, "rt", encoding="utf-8") as cache_file:
            cached = json.load(cache_file)
        if cached.get("schema") == 1 and cached.get("signature") == signature:
            documents = cached.get("documents", [])
            unreadable = cached.get("unreadable", [])
            cache_status = "hit"
    except (OSError, EOFError, json.JSONDecodeError):
        documents = None

    if documents is None:
        documents = []
        for relative, _, _ in signature:
            path = os.path.join(root, *relative.split("/"))
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as source:
                    content = source.read()
            except OSError:
                unreadable.append(relative)
                continue
            heading = next((line.lstrip("# ").strip() for line in content.splitlines() if line.startswith("# ")), os.path.basename(path))
            check_match = re.search(r"(?im)^\s*[-*]?\s*\*\*Check ID:\*\*\s*(\d+)", content)
            category_match = re.search(r"(?im)^\s*[-*]?\s*\*\*Category:\*\*\s*(.+?)\s*$", content)
            documents.append({
                "path": relative,
                "title": heading,
                "tokens": dict(Counter(re.findall(r"[a-z0-9]+", norm(content)))),
                "check_id": check_match.group(1) if check_match else None,
                "category": category_match.group(1).strip() if category_match else None,
            })
        try:
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            temporary_path = f"{cache_path}.{os.getpid()}.tmp"
            with gzip.open(temporary_path, "wt", encoding="utf-8") as cache_file:
                json.dump({"schema": 1, "signature": signature, "documents": documents,
                           "unreadable": unreadable}, cache_file, separators=(",", ":"))
            os.replace(temporary_path, cache_path)
        except OSError as exc:
            cache_status = "rebuilt_uncached"
            cache_warning = str(exc)

    term_tokens = list(dict.fromkeys(
        token for token in re.findall(r"[a-z0-9]+", norm(term))
        if len(token) >= 3 and token not in LOCAL_DOC_STOP_WORDS
    ))
    query_tokens = []
    for token in re.findall(r"[a-z0-9]+", norm(f"{term} {signals}")):
        if len(token) < 3 or token in LOCAL_DOC_STOP_WORDS or token in query_tokens:
            continue
        query_tokens.append(token)
        if len(query_tokens) == 20:
            break

    ranked = []
    term_phrase = norm(term)
    if term_phrase and set(term_phrase.split()) <= LOCAL_DOC_GENERIC_TERMS:
        term_phrase = ""
    for document in documents:
        if not local_document_matches_runtime(document["path"], runtime):
            continue
        path_tokens = set(re.findall(r"[a-z0-9]+", norm(document["path"])))
        heading_tokens = set(re.findall(r"[a-z0-9]+", norm(document["title"])))
        token_counts = document["tokens"]
        matched_terms = []
        score = 0
        for token in query_tokens:
            if token in path_tokens:
                score += 28 if token in term_tokens else 5
                matched_terms.append(token)
            count = token_counts.get(token, 0)
            if count:
                score += min(count, 4) * (3 if token in term_tokens else 1)
                if token not in matched_terms:
                    matched_terms.append(token)
            if token in heading_tokens:
                score += 18 if token in term_tokens else 4
        normalized_title = norm(document["title"])
        if term_phrase and term_phrase in normalized_title:
            score += 24
        primary_match = any(
            token in path_tokens or token in heading_tokens or token_counts.get(token, 0)
            for token in term_tokens
        )
        secondary_matches = sum(
            1 for token in query_tokens
            if token not in term_tokens and
            (token in path_tokens or token in heading_tokens or token_counts.get(token, 0))
        )
        if not primary_match and secondary_matches < 2:
            continue
        ranked.append({"document": document, "score": score, "matched_terms": matched_terms[:12]})

    ranked.sort(key=lambda item: (-item["score"], item["document"]["path"]))
    results = []
    for item in ranked[:max(1, limit)]:
        document = item["document"]
        source_path = os.path.join(root, *document["path"].split("/"))
        excerpt = ""
        try:
            with open(source_path, "r", encoding="utf-8", errors="replace") as source:
                content = source.read()
            raw_lower = content.lower()
            position = raw_lower.find(term.lower()) if term else -1
            if position < 0:
                for token in item["matched_terms"]:
                    token_match = re.search(rf"\b{re.escape(token)}\b", raw_lower)
                    if token_match:
                        position = token_match.start()
                        break
            start = max(0, position - 180) if position >= 0 else 0
            excerpt = " ".join(content[start:start + 900].split())
        except OSError:
            unreadable.append(document["path"])
        project_path = os.path.realpath(source_path)
        try:
            displayed_path = os.path.relpath(project_path, PROJECT).replace(os.sep, "/")
        except ValueError:
            displayed_path = document["path"]
        results.append({
            "path": displayed_path,
            "title": document["title"],
            "score": item["score"],
            "matched_terms": item["matched_terms"],
            "check_id": document["check_id"],
            "category": document["category"],
            "excerpt": excerpt,
        })

    return {
        "status": "partial" if unreadable else "complete",
        "scanned_files": len(signature),
        "matched_files": len(ranked),
        "unreadable_count": len(unreadable),
        "unreadable_paths": unreadable[:5],
        "runtime_filter": (runtime or "any").lower(),
        "cache_status": cache_status,
        "cache_warning": cache_warning,
        "results": results,
    }

def fuzzy_route(args):
    """Route using normalized synonyms and indexed legacy rules."""
    idx = load_index()
    signals_norm = norm(args.signals)
    signal_tokens = set(signals_norm.split())
    runtime = (args.runtime or "any").lower()

    hits = []
    for term_name, synonyms in SYNONYM_MAP.items():
        # Check if any synonym appears in signals
        matched_syns = [s for s in synonyms if synonym_matches(args.signals, s)]
        # Also check token overlap with term name
        term_tokens = set(norm(term_name).split())
        token_overlap = len(signal_tokens & term_tokens)
        score = len(matched_syns) * 3 + token_overlap
        if score > 0:
            hits.append({"term": term_name.title(), "signal": f"synonyms: {', '.join(matched_syns[:5])}",
                         "overlap": score, "runtime": runtime})

    hits.sort(key=lambda x: -x["overlap"])
    return hits
def cmd_route(args):
    idx = load_index()
    runtime = (args.runtime or "any").lower()

    # Use fuzzy route (synonym map) + legacy token-overlap
    hits = fuzzy_route(args)

    # Also add legacy routing rules for coverage
    signals = norm(args.signals)
    for rule in idx["routing"]:
        rs = norm(rule["signal"])
        overlap = len(set(signals.split()) & set(rs.split()))
        rt_ok = rule["runtime"] in ("any", runtime) or runtime == "any"
        if overlap > 0 and rt_ok:
            # Avoid duplicates
            if not any(h["term"] == rule["term"] for h in hits):
                hits.append({"term": rule["term"], "signal": rule["signal"],
                             "overlap": overlap, "runtime": rule["runtime"]})

    hits.sort(key=lambda x: -x["overlap"])
    # if --evidence given, only keep terms we can point to (honest: no evidence -> flag)
    result = {"runtime": runtime, "signals": args.signals,
              "candidate_terms": hits,
              "testing_methods": classify_testing_methods(args.signals),
              "note": "route suggests terms by surface signal; semantic confirmation required before lookup"}
    if not hits:
        if result["testing_methods"]:
            result["status"] = "TESTING_METHOD_ONLY"
            result["note"] = "testing technique recognized; no vulnerability class inferred, inspect target signals before selecting lookup terms"
        else:
            result["status"] = "UNKNOWN_SURFACE"
            result["note"] = "no routing rule matched -> coverage gap, do NOT guess a term"
    print(json.dumps(result, indent=2))

# ───────────────────────── LOOKUP ─────────────────────────
def cmd_lookup(args):
    idx = load_index()
    db = connect_readonly(db_path(idx))
    db.row_factory = sqlite3.Row
    cur = db.cursor()
    term = args.term
    limit = args.limit or 5

    # resolve canonical term
    trow = cur.execute("SELECT id,name FROM vuln_tags WHERE name=?", (term,)).fetchone()
    if not trow:
        # try alias via tag_hint
        for t in idx["terms"]:
            if term in t.get("aliases", []) or norm(term)==norm(t["term"]):
                trow = cur.execute("SELECT id,name FROM vuln_tags WHERE name=?", (t["term"],)).fetchone()
                term = t["term"]
                break
    if not trow:
        print(json.dumps({"error":"term not found", "term": term})); return

    # ---- findings: search the complete FTS corpus, then rank within the selected tag ----
    runtime = (args.runtime or "any").lower()
    limit = max(1, min(int(limit), 50))
    fts_query, signal_terms = fts_query_for(term, args.signals or "")
    tag_candidate_count = cur.execute(
        "SELECT COUNT(*) FROM finding_vuln_tags WHERE vuln_tag_id=?", (trow["id"],)
    ).fetchone()[0]
    candidate_limit = max(100, min(limit * 30, 1000))
    retrieval_warnings = []
    retrieval_source = "findings_fts"
    rows = []

    if fts_query:
        try:
            rows = cur.execute("""
                SELECT f.id, f.title, f.impact, f.protocol_name, f.finders,
                       COALESCE(f.languages, '') AS languages,
                       snippet(findings_fts, 1, '[', ']', ' … ', 24) AS content_excerpt,
                       bm25(findings_fts) AS fts_rank
                FROM findings_fts
                JOIN findings f ON f.id = findings_fts.rowid
                JOIN finding_vuln_tags fvt ON fvt.finding_id = f.id
                WHERE findings_fts MATCH ? AND fvt.vuln_tag_id = ?
                ORDER BY fts_rank
                LIMIT ?""", (fts_query, trow["id"], candidate_limit)).fetchall()
        except sqlite3.OperationalError as exc:
            retrieval_warnings.append(f"FTS lookup failed; fallback used: {exc}")

    if not rows:
        retrieval_source = "tag-impact-fallback"
        if fts_query and not retrieval_warnings:
            retrieval_warnings.append("No matching FTS rows; returned a bounded high-impact sample for this tag.")
        rows = cur.execute("""
            SELECT f.id, f.title, f.impact, f.protocol_name, f.finders,
                   COALESCE(f.languages, '') AS languages,
                   substr(COALESCE(f.content, ''), 1, 1400) AS content_excerpt,
                   0.0 AS fts_rank
            FROM findings f
            JOIN finding_vuln_tags fvt ON fvt.finding_id = f.id
            WHERE fvt.vuln_tag_id = ?
            ORDER BY CASE f.impact WHEN 'CRITICAL' THEN 0 WHEN 'HIGH' THEN 1
                                   WHEN 'MEDIUM' THEN 2 ELSE 3 END,
                     f.id
            LIMIT ?""", (trow["id"], candidate_limit)).fetchall()

    target_language = LANGUAGE_BY_RUNTIME.get((runtime or "any").lower())
    ranked_findings = []
    for fts_position, row in enumerate(rows):
        title_terms = set(re.findall(r"[a-z0-9]+", norm(
            f"{row['title'] or ''} {row['protocol_name'] or ''} {row['finders'] or ''}")))
        excerpt_terms = set(re.findall(r"[a-z0-9]+", norm(row["content_excerpt"] or "")))
        matched_signals = [token for token in signal_terms if token in title_terms or token in excerpt_terms]
        score = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}.get((row["impact"] or "").upper(), 0)
        langs = (row["languages"] or "").lower()
        if target_language and target_language in langs:
            score += LANGUAGE_MATCH_BOOST
        elif runtime == "evm" and "solidity" in langs:
            score += LANGUAGE_MATCH_BOOST
        score += sum(7 if token in title_terms else 2 for token in matched_signals)
        score += max(0, 20 - fts_position // 10) if retrieval_source == "findings_fts" else 0
        ranked_findings.append((score, row, matched_signals))
    ranked_findings.sort(key=lambda item: (-item[0], item[1]["id"]))
    scored = ranked_findings[:limit]

    # ---- checklist: tag_hint -> this term ----
    checks = cur.execute("""
        SELECT id, category_code, question, remediation
        FROM checklist_items
        WHERE lower(replace(replace(tag_hint,' ',''),'_' ,'')) = ?
        LIMIT 8""", (norm(term).replace(' ',''),)).fetchall()
    if not checks:
        checks = cur.execute("""
            SELECT id, category_code, question, remediation
            FROM checklist_items WHERE tag_hint = ? LIMIT 8""", (term,)).fetchall()

    # ---- cards from cards.db (compact knowledge + checklist) ----
    runtime = (args.runtime or "any").lower()
    cards_db_path = os.path.join(DSH_ROOT, idx["paths"].get("cards_db", "audit-data/cards.db"))
    cards = []
    if os.path.exists(cards_db_path):
        cdb = connect_readonly(cards_db_path)
        cdb.row_factory = sqlite3.Row
        # FTS search by term + signals
        cards_fts_query, _ = fts_query_for(term, args.signals or "")
        try:
            runtime_filter = "AND (c.runtimes = ? OR c.runtimes = ?)" if runtime != "any" else ""
            card_params = [cards_fts_query]
            if runtime != "any":
                card_params.extend([runtime, "any"])
            card_params.append(limit * 2)
            crows = cdb.execute(f"""
                SELECT c.id, c.kind, c.title, c.runtimes, c.tags, c.check_id,
                       c.mechanism, c.mitigation, c.attack_sequence, c.source_path
                FROM cards_fts f JOIN cards c ON c.rowid = f.rowid
                WHERE cards_fts MATCH ? {runtime_filter}
                ORDER BY rank LIMIT ?""", tuple(card_params)).fetchall()
            if not crows:
                # fallback: LIKE search
                fallback_runtime_filter = "AND (runtimes = ? OR runtimes = ?)" if runtime != "any" else ""
                fallback_params = [f'%{term}%', f'%{term}%', f'%{term}%']
                if runtime != "any":
                    fallback_params.extend([runtime, "any"])
                fallback_params.append(limit * 2)
                crows = cdb.execute(f"""
                    SELECT id, kind, title, runtimes, tags, check_id,
                           mechanism, mitigation, attack_sequence, source_path
                    FROM cards
                    WHERE (mechanism LIKE ? OR title LIKE ? OR tags LIKE ?)
                    {fallback_runtime_filter}
                    LIMIT ?""", tuple(fallback_params)).fetchall()
            for r in crows:
                cards.append({
                    "card_id": r["id"], "kind": r["kind"], "title": r["title"],
                    "runtimes": r["runtimes"], "tags": r["tags"],
                    "check_id": r["check_id"],
                    "mechanism": (r["mechanism"] or "")[:300],
                    "mitigation": (r["mitigation"] or "")[:200],
                    "attack_sequence": (r["attack_sequence"] or "")[:200],
                    "source": r["source_path"],
                })
        finally:
            cdb.close()

    bundle = {
        "term": term,
        "runtime": runtime,
        "finding_count_for_term": tag_candidate_count,
        "retrieval_scope": {
            "source": retrieval_source,
            "tagged_findings_available": tag_candidate_count,
            "fts_candidates_considered": len(rows),
            "tag_filter_applied": True,
            "untagged_findings_included": False,
            "warnings": retrieval_warnings,
        },
        "checklist": [{"check_id": c["id"], "category": c["category_code"],
                       "question": c["question"], "remediation": c["remediation"]} for c in checks],
        "checklist_documents": search_local_documents(
            os.path.join(DSH_ROOT, idx["paths"].get("checklist_dir", "audit-data/checklist")),
            term, args.signals or "", min(8, max(3, limit)), runtime),
        "knowledge_documents": search_local_documents(
            os.path.join(DSH_ROOT, idx["paths"].get("knowledge_dir", "audit-data/knowledge")),
            term, args.signals or "", limit, runtime),
        "cards": cards[:limit * 2],
        "top_findings": [{"finding_id": r["id"], "title": r["title"],
                          "impact": r["impact"], "protocol": r["protocol_name"],
                          "finders": r["finders"], "matched_signals": matched,
                          "excerpt": r["content_excerpt"]} for _, r, matched in scored],
        "grounding_note": "every emitted finding must cite finding_id / check_id / card_id from THIS bundle",
    }
    db.close()
    print(json.dumps(bundle, indent=2, ensure_ascii=False))


def cmd_local_search(args):
    base = os.path.join(DSH_ROOT, "audit-data")
    result = {"query": args.query, "runtime": args.runtime or "any", "trees": {}}
    for tree in ("knowledge", "checklist"):
        result["trees"][tree] = search_local_documents(
            os.path.join(base, tree), args.query, args.query, args.limit, args.runtime or "any"
        )
    print(json.dumps(result, indent=2, ensure_ascii=False))


def cmd_prior_art(args):
    idx = load_index()
    db = connect_readonly(db_path(idx))
    failed = False
    try:
        result = prior_art_search(db.cursor(), args.query, args.limit, args.runtime or "any", args.mode)
    except sqlite3.Error as exc:
        failed = True
        result = {
            "query": args.query,
            "status": "SEARCH_ERROR",
            "error": str(exc),
            "novelty_status": "UNRESOLVED",
        }
    finally:
        db.close()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if failed:
        sys.exit(1)


def cmd_finding(args):
    idx = load_index()
    db = connect_readonly(db_path(idx))
    try:
        result = finding_detail(db.cursor(), args.id, args.max_chars)
    finally:
        db.close()
    if result is None:
        print(json.dumps({"error": "finding_id not found", "finding_id": args.id}))
        sys.exit(1)
    print(json.dumps(result, indent=2, ensure_ascii=False))

# ───────────────────────── VALIDATE (grounding gate) ─────────────────────────
def report_findings(report):
    if not isinstance(report, dict):
        return []
    findings = report.get("findings")
    if findings is None and report.get("title"):
        return [report]
    return findings if isinstance(findings, list) else []

def target_file_path(target_root, relative_path):
    if not isinstance(relative_path, str) or not relative_path or "\\" in relative_path:
        raise ValueError("target path must be a non-empty POSIX relative path")
    relative_path = relative_path.removeprefix("./")
    if os.path.isabs(relative_path) or any(part in ("", ".", "..") for part in relative_path.split("/")):
        raise ValueError("target path must not be absolute or contain dot segments")
    root = os.path.realpath(target_root)
    path = os.path.realpath(os.path.join(root, relative_path))
    try:
        contained = os.path.commonpath((root, path)) == root
    except ValueError:
        contained = False
    if not contained or not os.path.isfile(path):
        raise ValueError("target file is missing or escapes the target root")
    return path

def target_ref_evidence(reference, target_root):
    match = re.fullmatch(r"([^:\x00]+):([1-9][0-9]*)(?:-([1-9][0-9]*))?", str(reference))
    if not match:
        raise ValueError("target reference must use file:start[-end] form")
    relative_path = match.group(1)
    start = int(match.group(2))
    end = int(match.group(3) or start)
    if end < start:
        raise ValueError("target reference line range is reversed")
    path = target_file_path(target_root, relative_path)
    with open(path, "rb") as source:
        content = source.read()
    line_count = len(content.splitlines())
    if end > line_count:
        raise ValueError(f"target reference ends at line {end}, but file has {line_count} lines")
    return relative_path, hashlib.sha256(content).hexdigest()

def cmd_validate(args):
    idx = load_index()
    db = connect_readonly(db_path(idx)); cur = db.cursor()
    errors = []
    try:
        with open(args.report, encoding="utf-8") as report_file:
            report = json.load(report_file)
    except (OSError, json.JSONDecodeError) as exc:
        report = {}
        errors.append(f"report could not be read as JSON: {exc}")

    try:
        with open(args.evidence, encoding="utf-8") as evidence_file:
            evidence = json.load(evidence_file)
        if not isinstance(evidence, dict):
            raise ValueError("evidence manifest must be a JSON object")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        evidence = {}
        errors.append(f"evidence manifest could not be read: {exc}")

    retrieved_ids_raw = evidence.get("retrieved_finding_ids")
    retrieved_checks_raw = evidence.get("retrieved_check_ids")
    if not isinstance(retrieved_ids_raw, list):
        errors.append("evidence manifest has no retrieved_finding_ids array")
        retrieved_ids_raw = []
    if not isinstance(retrieved_checks_raw, list):
        errors.append("evidence manifest has no retrieved_check_ids array")
        retrieved_checks_raw = []
    retrieved_ids = set(map(str, retrieved_ids_raw))
    retrieved_checks = set(map(str, retrieved_checks_raw))
    prior_art_errors, prior_art_ids = validate_prior_art_searches(
        cur, evidence.get("prior_art_searches")
    )
    errors.extend(prior_art_errors)
    prior_art_search_count = len(evidence["prior_art_searches"]) if isinstance(evidence.get("prior_art_searches"), list) else 0
    findings = report_findings(report)
    # Operator decision 2026-11-17 (env/ENV-DIRECTION.md H10, second ruling with usage data):
    # the code-gated-run binding is retired. Measured history: every one of the runs this
    # machinery ever opened ended PARTIAL and zero receipts were ever issued. The receipt is
    # bound to the artifacts instead: report hash, receipt hash, evidence hash and every cited
    # target file hash, all re-verified by verify-receipt.
    audit_run_id = getattr(args, "audit_run", None) or evidence.get("audit_run_id")
    audit_run_hash = None
    audit_scope = None

    if not findings:
        errors.append("report has ZERO findings — empty report cannot PASS")

    target_root = args.target_root or evidence.get("target_root")
    if not target_root or not os.path.isdir(target_root):
        errors.append("a valid --target-root or evidence.target_root is required")
        target_root = None
    target_files = {}
    VALID_SEVERITIES = {"CRITICAL", "HIGH", "MEDIUM", "LOW", "INFORMATIONAL", "GAS", "INSIGHT"}
    for i, f in enumerate(findings):
        if not isinstance(f, dict):
            errors.append(f"finding[{i}] must be a JSON object")
            continue
        raw_severity = f.get("severity")
        sev = raw_severity.upper() if isinstance(raw_severity, str) else ""
        if sev not in VALID_SEVERITIES:
            errors.append(f"finding[{i}] invalid severity '{f.get('severity')}' — must be one of {sorted(VALID_SEVERITIES)}")
        for field in ("finding_ids", "check_ids", "target_refs", "prior_art_search_indices"):
            required_nonempty = field in {"target_refs", "prior_art_search_indices"}
            if not isinstance(f.get(field), list) or (required_nonempty and not f.get(field)):
                errors.append(f"finding[{i}] missing required grounding field '{field}'")
        for search_index in f.get("prior_art_search_indices", []) if isinstance(f.get("prior_art_search_indices"), list) else []:
            if not isinstance(search_index, int) or isinstance(search_index, bool):
                errors.append(f"finding[{i}] prior_art_search_indices must contain integer indices")
            elif search_index < 0 or search_index >= prior_art_search_count:
                errors.append(f"finding[{i}] prior-art search index {search_index} is out of range")
        for fid in f.get("finding_ids", []) if isinstance(f.get("finding_ids"), list) else []:
            if not isinstance(fid, (str, int)) or isinstance(fid, bool):
                errors.append(f"finding[{i}] finding_id must be a string or integer")
                continue
            exists = cur.execute("SELECT 1 FROM findings WHERE id=?", (fid,)).fetchone()
            if not exists:
                errors.append(f"finding[{i}] cites non-existent finding_id {fid}")
            elif str(fid) not in retrieved_ids and str(fid) not in prior_art_ids:
                errors.append(f"finding[{i}] finding_id {fid} not in retrieved or reproducible prior-art evidence")
        for cid in f.get("check_ids", []) if isinstance(f.get("check_ids"), list) else []:
            if not isinstance(cid, (str, int)) or isinstance(cid, bool):
                errors.append(f"finding[{i}] check_id must be a string or integer")
                continue
            exists = cur.execute("SELECT 1 FROM checklist_items WHERE id=?", (cid,)).fetchone()
            if not exists:
                errors.append(f"finding[{i}] cites non-existent check_id {cid}")
            elif str(cid) not in retrieved_checks:
                errors.append(f"finding[{i}] check_id {cid} not in retrieved evidence manifest")
        for tref in f.get("target_refs", []) if isinstance(f.get("target_refs"), list) else []:
            if not target_root:
                continue
            try:
                relative_path, digest = target_ref_evidence(tref, target_root)
                target_files[relative_path] = digest
            except (OSError, ValueError) as exc:
                errors.append(f"finding[{i}] target_ref '{tref}' failed source validation: {exc}")

    verdict = "PASS" if not errors else "FAIL"
    out = {"verdict": verdict, "n_findings": len(findings), "errors": errors,
           "note": "PASS verifies cited IDs, reproducible prior-art searches, and source locations only; it does not prove validity, novelty, severity, or safety"}
    if audit_run_id:
        out["audit_run_id"] = audit_run_id
        out["audit_scope"] = audit_scope
        out["audit_run_hash"] = audit_run_hash

    receipt_path = os.path.splitext(args.report)[0] + ".receipt.json"
    if not errors:
        report_hash = hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest()
        with open(args.evidence, "rb") as evidence_file:
            evidence_hash = hashlib.sha256(evidence_file.read()).hexdigest()
        receipt_core = {
            "version": "v3",
            "report_hash": report_hash,
            "report_path": args.report,
            "evidence_hash": evidence_hash,
            "evidence_path": os.path.realpath(args.evidence),
            "target_root": os.path.realpath(target_root),
            "target_files": dict(sorted(target_files.items())),
            "n_findings": len(findings),
            "finding_ids": sorted(set(fid for f in findings for fid in f.get("finding_ids", []))),
            "check_ids": sorted(set(cid for f in findings for cid in f.get("check_ids", []))),
            "target_refs": sorted(set(tr for f in findings for tr in f.get("target_refs", []))),
            "validated_at": datetime.utcnow().isoformat() + "Z",
            "verdict": "PASS",
        }
        if audit_run_id:
            receipt_core["audit_run_id"] = audit_run_id
            receipt_core["audit_run_hash"] = audit_run_hash
            receipt_core["audit_scope"] = audit_scope
        receipt_hash = hashlib.sha256(
            json.dumps(receipt_core, sort_keys=True).encode()
        ).hexdigest()
        receipt_full = {**receipt_core, "receipt_hash": receipt_hash}
        with open(receipt_path, "w", encoding="utf-8") as receipt_file:
            json.dump(receipt_full, receipt_file, indent=2)
        out["receipt_hash"] = receipt_hash
        out["receipt_path"] = receipt_path
    else:
        # On FAIL: delete any stale receipt (fail-closed)
        if os.path.exists(receipt_path):
            os.unlink(receipt_path)
        out["receipt_hash"] = None
        out["receipt_path"] = None

    print(json.dumps(out, indent=2))
    sys.exit(0 if not errors else 1)

# ───────────────────────── RENDER (requires valid receipt) ─────────────────────────
def cmd_render(args):
    print(json.dumps({
        "error": "report generation is disabled here; use scripts/report_generator.py",
        "report": args.report,
    }))
    sys.exit(2)

# ───────────────────────── VERIFY-RECEIPT (external submission gate) ─────────────────────────
def cmd_verify_receipt(args):
    """Verify a report's receipt before external submission (HackenProof, etc)."""
    receipt_path = os.path.splitext(args.report)[0] + ".receipt.json"
    if not os.path.exists(receipt_path):
        print(json.dumps({"valid": False, "reason": "no receipt found"}))
        sys.exit(1)

    receipt = json.load(open(receipt_path))
    report = json.load(open(args.report))

    # Verify report hash
    report_hash = hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest()
    if receipt.get("report_hash") != report_hash:
        print(json.dumps({"valid": False, "reason": "report_hash mismatch — report modified after validation"}))
        sys.exit(1)

    # Verify receipt hash
    receipt_core = {k: v for k, v in receipt.items() if k != "receipt_hash"}
    expected = hashlib.sha256(json.dumps(receipt_core, sort_keys=True).encode()).hexdigest()
    if receipt.get("receipt_hash") != expected:
        print(json.dumps({"valid": False, "reason": "receipt_hash invalid — receipt tampered"}))
        sys.exit(1)

    evidence_path = receipt.get("evidence_path")
    if not evidence_path or not os.path.isfile(evidence_path):
        print(json.dumps({"valid": False, "reason": "evidence manifest missing"}))
        sys.exit(1)
    with open(evidence_path, "rb") as evidence_file:
        evidence_hash = hashlib.sha256(evidence_file.read()).hexdigest()
    if evidence_hash != receipt.get("evidence_hash"):
        print(json.dumps({"valid": False, "reason": "evidence manifest changed after validation"}))
        sys.exit(1)

    target_root = receipt.get("target_root")
    for relative_path, expected_hash in receipt.get("target_files", {}).items():
        try:
            source_path = target_file_path(target_root, relative_path)
            with open(source_path, "rb") as source_file:
                source_hash = hashlib.sha256(source_file.read()).hexdigest()
        except (OSError, ValueError) as exc:
            print(json.dumps({"valid": False, "reason": f"target source unavailable: {exc}"}))
            sys.exit(1)
        if source_hash != expected_hash:
            print(json.dumps({"valid": False, "reason": f"target source changed after validation: {relative_path}"}))
            sys.exit(1)

    if receipt.get("verdict") != "PASS":
        print(json.dumps({"valid": False, "reason": f"verdict is {receipt.get('verdict')}"}))
        sys.exit(1)

    # Run-state binding retired with the gate machinery; artifact hashes above carry the proof.

    print(json.dumps({
        "valid": True,
        "receipt_hash": receipt["receipt_hash"],
        "validated_at": receipt.get("validated_at"),
        "n_findings": receipt.get("n_findings"),
        "finding_ids": receipt.get("finding_ids"),
        "check_ids": receipt.get("check_ids"),
    }, indent=2))

# ───────────────────────── ANALYZE (21 analyzers via bridge) ─────────────────────────
def cmd_analyze(args):
    """Run 21 vulnerability analyzers on source code via System A bridge."""
    bridge = os.path.join(HERE, "bridge_a.py")
    source = args.source
    # Read source file or directory
    if os.path.isdir(source):
        # Concat all .sol files
        parts = []
        for root, dirs, files in os.walk(source):
            for f in sorted(files):
                if f.endswith('.sol'):
                    parts.append(open(os.path.join(root, f)).read())
        source_text = '\n'.join(parts)
    else:
        source_text = open(source).read()

    import subprocess as sp
    result = sp.run(
        ['python3', bridge, '--tool', 'logic_analyze',
         '--input', json.dumps({'source': source_text, 'language': args.runtime or 'solidity'})],
        capture_output=True, text=True, timeout=60
    )
    try:
        out = json.loads(result.stdout)
        print(json.dumps(out, indent=2, ensure_ascii=False))
    except json.JSONDecodeError:
        print(json.dumps({"error": "bridge failed", "stderr": result.stderr[:500]}))

# ───────────────────────── SEVERITY (Hacken formula) ─────────────────────────
def hacken_severity(likelihood, impact, exploitability, complexity):
    """
    Hacken severity formula (v3.0, 16 Jun 2026):
    Exploitability_Coeff = 1 + 0.25 × Exploitability
    Severity = (0.5·Likelihood + 0.5·Impact − 0.2·Complexity) ^ (1 / Exploitability_Coeff)
    
    Exploitability: Independent=0, Semi-Dependent=1, Dependent=2
    Complexity: Simple=0, Medium=1, Complex=2
    Likelihood & Impact: 1-5
    
    Bands: Critical >4.5, High 3.5-4.5, Medium 2.5-3.5, Low 1.7-2.5, Info ≤1.7
    Special: Impact=1 → Informational (overrides formula)
    """
    # Impact=1 overrides formula
    if impact == 1:
        return "informational", 0.0
    
    coeff = 1 + 0.25 * exploitability
    num = 0.5 * likelihood + 0.5 * impact - 0.2 * complexity
    if num <= 0:
        return "informational", 0.0
    s = num ** (1 / coeff)
    
    if s > 4.5:
        return "critical", s
    elif s > 3.5:
        return "high", s
    elif s > 2.5:
        return "medium", s
    elif s > 1.7:
        return "low", s
    else:
        return "informational", s

def cmd_severity(args):
    """Classify severity using Hacken formula."""
    # Parse inputs
    if args.formula:
        # Full formula mode: --formula L,I,E,C
        parts = args.formula.split(',')
        if len(parts) == 4:
            try:
                likelihood, impact, exploitability, complexity = map(int, parts)
            except ValueError:
                print(json.dumps({"error": "formula values must be integers: L,I,E,C"}))
                sys.exit(1)
        else:
            print(json.dumps({"error": "formula needs 4 values: L,I,E,C"}))
            sys.exit(1)
    elif args.impact:
        # Legacy mode: map impact name to default values
        impact_map = {
            "critical": (5, 5, 0, 0),  # L=5, I=5, E=Independent, C=Simple
            "high": (4, 4, 0, 0),
            "medium": (3, 3, 0, 0),
            "low": (2, 3, 0, 0),
            "informational": (1, 1, 0, 0),
        }
        key = args.impact.lower()
        if key in impact_map:
            likelihood, impact, exploitability, complexity = impact_map[key]
        else:
            print(json.dumps({"error": f"unknown impact: {args.impact}"}))
            sys.exit(1)
    else:
        print(json.dumps({"error": "need --formula L,I,E,C or --impact <level>"}))
        sys.exit(1)

    if not (1 <= likelihood <= 5 and 1 <= impact <= 5 and
            exploitability in (0, 1, 2) and complexity in (0, 1, 2)):
        print(json.dumps({
            "error": "severity inputs out of range: L/I must be 1..5 and E/C must be 0..2"
        }))
        sys.exit(1)
    
    severity, score = hacken_severity(likelihood, impact, exploitability, complexity)
    
    result = {
        "severity": severity,
        "score": round(score, 3),
        "inputs": {
            "likelihood": likelihood,
            "impact": impact,
            "exploitability": ["independent", "semi-dependent", "dependent"][exploitability],
            "complexity": ["simple", "medium", "complex"][complexity],
        },
        "formula": f"({0.5*likelihood} + {0.5*impact} - {0.2*complexity}) ^ (1/{1+0.25*exploitability})",
        "bands": {"critical": ">4.5", "high": "3.5-4.5", "medium": "2.5-3.5", "low": "1.7-2.5", "informational": "≤1.7"},
        "note": "Hacken v3.0 formula. Impact=1 always → informational regardless of formula.",
        "triage_note": "Use impact and reachable-path screening to discover candidates before applying this formula; the score is not a search filter.",
    }
    print(json.dumps(result, indent=2))

# ───────────────────────── GRAPH (data-flow, value-flow, storage, call, cfg) ─────────────────────────
def cmd_graph(args):
    """Run graph analysis via graph_bridge.mjs. Saves results to analysis.db."""
    bridge = os.path.join(HERE, "graph_bridge.mjs")
    tool = args.tool
    source_dir = args.source
    run_id = hashlib.sha256(f"{tool}:{source_dir}".encode()).hexdigest()[:16]

    # Collect Solidity source
    if os.path.isdir(source_dir):
        parts = []
        for root, dirs, files in os.walk(source_dir):
            for f in sorted(files):
                if f.endswith('.sol'):
                    parts.append(open(os.path.join(root, f)).read())
        source_text = '\n'.join(parts)
    else:
        source_text = open(source_dir).read()

    import subprocess as sp
    # Write source to temp file (avoid argument list too long)
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.sol', delete=False, dir='/tmp') as tf:
        tf.write(source_text)
        tmp_path = tf.name
    try:
        result = sp.run(
            ['node', bridge, tool, json.dumps({'file': tmp_path})],
            capture_output=True, text=True, timeout=120
        )
    finally:
        os.unlink(tmp_path)
    try:
        out = json.loads(result.stdout)
        # SAVE to analysis.db
        sys.path.insert(0, HERE)
        from analysis_db import save_graph_result, save_graph_edges
        contracts_count = out.get('contracts', 0)
        save_graph_result(run_id, tool, source_dir, 'any', contracts_count, out.get('result', {}))

        # Extract edges from result for queryable storage
        edges = []
        result_data = out.get('result', [])
        if tool in ('storage_graph', 'storage_functions') and isinstance(result_data, list):
            for acc in result_data:
                if isinstance(acc, dict) and 'accesses' in acc:
                    # storage_graph format
                    for a in acc['accesses']:
                        edges.append({
                            'edge_type': 'storage_access',
                            'src_contract': a.get('contract'),
                            'variable': a.get('variable'),
                            'mode': a.get('mode'),
                            'line': a.get('line'),
                            'detail': (a.get('text') or '')[:200],
                        })
                elif isinstance(acc, dict) and 'mode' in acc:
                    # storage_functions format (flat)
                    edges.append({
                        'edge_type': 'storage_access',
                        'src_contract': acc.get('src_contract'),
                        'src_function': acc.get('src_function'),
                        'variable': acc.get('variable'),
                        'mode': acc.get('mode'),
                        'line': acc.get('line'),
                        'detail': (acc.get('detail') or '')[:200],
                    })
        elif tool == 'data_flow' and isinstance(result_data, list):
            for df in result_data:
                edges.append({
                    'edge_type': 'data_flow',
                    'variable': df.get('variable'),
                    'detail': (df.get('expression') or '')[:200],
                })
        elif tool == 'call_graph_extract' and isinstance(result_data, list):
            for cg in result_data:
                edges.append({
                    'edge_type': 'call',
                    'src_contract': cg.get('src_contract'),
                    'src_function': cg.get('src_function'),
                    'dst_contract': cg.get('dst_contract'),
                    'dst_function': cg.get('dst_function'),
                    'line': cg.get('line'),
                    'detail': (cg.get('detail') or '')[:200],
                })
        elif tool == 'full_graph' and isinstance(result_data, dict):
            # Handle full_graph: {storage: [...], calls: [...], paths: [...]}
            for acc in result_data.get('storage', []):
                edges.append({
                    'edge_type': 'storage_access',
                    'src_contract': acc.get('src_contract'),
                    'src_function': acc.get('src_function'),
                    'variable': acc.get('variable'),
                    'mode': acc.get('mode'),
                    'line': acc.get('line'),
                    'detail': (acc.get('detail') or '')[:200],
                })
            for cg in result_data.get('calls', []):
                edges.append({
                    'edge_type': 'call',
                    'src_contract': cg.get('src_contract'),
                    'src_function': cg.get('src_function'),
                    'dst_contract': cg.get('dst_contract'),
                    'dst_function': cg.get('dst_function'),
                    'line': cg.get('line'),
                    'detail': (cg.get('detail') or '')[:200],
                })
        if edges:
            save_graph_edges(run_id, edges)

        # Print summary + full result
        out['run_id'] = run_id
        out['saved_to'] = 'analysis.db'
        print(json.dumps(out, indent=2, ensure_ascii=False))
    except json.JSONDecodeError:
        print(json.dumps({"error": "graph_bridge failed", "stderr": result.stderr[:500]}))

def document_inventory(directory):
    extensions = {".md", ".markdown", ".txt", ".csv", ".rst"}
    count = 0
    total_bytes = 0
    for current, _, filenames in os.walk(directory):
        for filename in filenames:
            if os.path.splitext(filename)[1].lower() not in extensions:
                continue
            count += 1
            try:
                total_bytes += os.path.getsize(os.path.join(current, filename))
            except OSError:
                pass
    return {"files": count, "bytes": total_bytes}

def impact_coverage(cur):
    rows = cur.execute("""
        SELECT COALESCE(NULLIF(UPPER(TRIM(f.impact)), ''), 'UNSPECIFIED') AS impact,
               COUNT(*) AS findings,
               SUM(CASE WHEN EXISTS (
                   SELECT 1 FROM finding_vuln_tags fvt WHERE fvt.finding_id = f.id
               ) THEN 1 ELSE 0 END) AS tagged,
               SUM(CASE WHEN NOT EXISTS (
                   SELECT 1 FROM finding_vuln_tags fvt WHERE fvt.finding_id = f.id
               ) THEN 1 ELSE 0 END) AS untagged
        FROM findings f
        GROUP BY COALESCE(NULLIF(UPPER(TRIM(f.impact)), ''), 'UNSPECIFIED')
        ORDER BY findings DESC, impact
    """).fetchall()
    return [
        {
            "impact": str(row[0]),
            "findings": int(row[1]),
            "tagged": int(row[2] or 0),
            "untagged": int(row[3] or 0),
        }
        for row in rows
    ]

def cmd_stats(args):
    idx = load_index()
    solodit_path = db_path(idx)
    db = connect_readonly(solodit_path)
    cur = db.cursor()
    solodit = {
        "path": os.path.relpath(solodit_path, PROJECT),
        "size_bytes": os.path.getsize(solodit_path),
        "findings": cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0],
        "fts_rows": cur.execute("SELECT COUNT(*) FROM findings_fts").fetchone()[0],
        "vulnerability_terms": cur.execute("SELECT COUNT(*) FROM vuln_tags").fetchone()[0],
        "tag_links": cur.execute("SELECT COUNT(*) FROM finding_vuln_tags").fetchone()[0],
        "tagged_findings": cur.execute("SELECT COUNT(DISTINCT finding_id) FROM finding_vuln_tags").fetchone()[0],
        "embedded_checklist_items": cur.execute("SELECT COUNT(*) FROM checklist_items").fetchone()[0],
        "impact_coverage": impact_coverage(cur),
        "opened_read_only": True,
    }
    db.close()

    cards_path = os.path.join(DSH_ROOT, idx["paths"].get("cards_db", "audit-data/cards.db"))
    cards = {"path": os.path.relpath(cards_path, PROJECT), "opened_read_only": True}
    if os.path.exists(cards_path):
        cards_db = connect_readonly(cards_path)
        cards["size_bytes"] = os.path.getsize(cards_path)
        cards["cards"] = cards_db.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
        cards_db.close()
    else:
        cards["status"] = "missing"

    checklist_path = os.path.join(DSH_ROOT, idx["paths"].get("checklist_dir", "audit-data/checklist"))
    knowledge_path = os.path.join(DSH_ROOT, idx["paths"].get("knowledge_dir", "audit-data/knowledge"))
    print(json.dumps({
        "solodit": solodit,
        "cards": cards,
        "checklist_files": document_inventory(checklist_path),
        "knowledge_files": document_inventory(knowledge_path),
        "retrieval_note": "Counts are measured from the local files at command time; database files are opened read-only.",
    }, indent=2, ensure_ascii=False))


def render_corpus_gaps(findings, fts_rows, coverage):
    total_untagged = sum(row["untagged"] for row in coverage)
    total_chm = sum(row["findings"] for row in coverage if row["impact"] in {"CRITICAL", "HIGH", "MEDIUM"})
    total_untagged_chm = sum(row["untagged"] for row in coverage if row["impact"] in {"CRITICAL", "HIGH", "MEDIUM"})
    lines = [
        "# Corpus Retrieval Gaps",
        "",
        "_Generated from the read-only `audit_brain.py stats` inventory. This is metadata coverage, not a semantic review of report bodies._",
        "",
        f"- Findings: **{findings:,}**; FTS rows: **{fts_rows:,}**.",
        f"- Findings without vulnerability tags: **{total_untagged:,}** ({(100 * total_untagged / findings) if findings else 0:.1f}%).",
        f"- Critical/High/Medium findings: **{total_chm:,}**; untagged C/H/M: **{total_untagged_chm:,}** ({(100 * total_untagged_chm / total_chm) if total_chm else 0:.1f}%).",
        "",
        "| Impact | Findings | Untagged | Retrieval risk |",
        "|---|---:|---:|---|",
    ]
    priority_rows = [row for row in coverage if row["impact"] in {"CRITICAL", "HIGH", "MEDIUM"}]
    priority_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2}
    for row in sorted(priority_rows, key=lambda item: priority_order[item["impact"]]):
        lines.append(
            f"| {row['impact']} | {row['findings']:,} | {row['untagged']:,} | "
            f"Tag-constrained `lookup` cannot retrieve these untagged rows; use `prior-art` full-FTS search. |"
        )
    lines += [
        "",
        "## Interpretation limits",
        "",
        "- `lookup` is tag-filtered and returns a bounded top-N bundle; its output is not a census of all matching findings.",
        "- `prior-art` searches all FTS rows without tag filtering and reports exact lexical match counts plus bounded general/C-H-M examples. Lexical retrieval does not classify semantic duplicates, validity, or novelty.",
        "- A no-match search means only `not_observed_in_scope`; it does not prove novelty.",
        "- This inventory does not measure report-body quality, executable PoC prevalence, per-language completeness, or whether the 73k reports were semantically reviewed. Do not reuse older claims for those metrics without a dedicated measured source.",
        "- Local databases remain read-only. Generated output: `.dsh/audit-data/ai/GAPS.md`.",
        "",
    ]
    return "\n".join(lines)


def cmd_gaps(args):
    idx = load_index()
    path = db_path(idx)
    db = connect_readonly(path)
    cur = db.cursor()
    findings = int(cur.execute("SELECT COUNT(*) FROM findings").fetchone()[0])
    fts_rows = int(cur.execute("SELECT COUNT(*) FROM findings_fts").fetchone()[0])
    coverage = impact_coverage(cur)
    db.close()
    output_path = args.out or os.path.join(DSH_ROOT, "audit-data", "ai", "GAPS.md")
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as output:
        output.write(render_corpus_gaps(findings, fts_rows, coverage))
    print(json.dumps({
        "status": "written",
        "path": os.path.relpath(output_path, PROJECT) if os.path.commonpath((PROJECT, os.path.abspath(output_path))) == PROJECT else output_path,
        "findings": findings,
        "fts_rows": fts_rows,
        "untagged_findings": sum(row["untagged"] for row in coverage),
        "untagged_chm_findings": sum(row["untagged"] for row in coverage if row["impact"] in {"CRITICAL", "HIGH", "MEDIUM"}),
        "database_read_only": True,
    }, indent=2))

def cmd_tags(args):
    """List the read-only vulnerability tags and their row counts."""
    idx = load_index()
    db = connect_readonly(db_path(idx))
    cur = db.cursor()
    counts = {
        int(row[0]): int(row[1])
        for row in cur.execute(
            "SELECT vuln_tag_id, COUNT(*) FROM finding_vuln_tags GROUP BY vuln_tag_id"
        ).fetchall()
    }
    rows = cur.execute("SELECT id, name FROM vuln_tags ORDER BY name").fetchall()
    db.close()
    tags = [
        {"tag_id": int(row[0]), "name": str(row[1]), "findings": counts.get(int(row[0]), 0)}
        for row in rows
    ]
    print(json.dumps({
        "schema": "audit-tags/1",
        "tags": tags,
        "count": len(tags),
        "note": "Tags are historical corpus metadata, not semantic labels and not target evidence.",
    }, indent=2, ensure_ascii=False))


def cmd_critical(args):
    """Return a bounded, read-only index of the highest-impact corpus rows."""
    idx = load_index()
    db = connect_readonly(db_path(idx))
    cur = db.cursor()
    impact = str(args.impact).upper()
    limit = max(1, min(int(args.limit), 5000))
    offset = max(0, int(args.offset))
    total = cur.execute(
        "SELECT COUNT(*) FROM findings WHERE upper(COALESCE(impact, '')) = ?", (impact,)
    ).fetchone()[0]
    rows = cur.execute(
        """
        SELECT id, title, protocol_name, COALESCE(languages, '')
        FROM findings
        WHERE upper(COALESCE(impact, '')) = ?
        ORDER BY id
        LIMIT ? OFFSET ?
        """,
        (impact, limit, offset),
    ).fetchall()
    ids = [int(row[0]) for row in rows]
    tags: dict[int, list[str]] = {}
    if ids:
        marks = ",".join("?" for _ in ids)
        for finding_id, name in cur.execute(
            f"""
            SELECT fvt.finding_id, v.name
            FROM finding_vuln_tags fvt
            JOIN vuln_tags v ON v.id = fvt.vuln_tag_id
            WHERE fvt.finding_id IN ({marks})
            ORDER BY fvt.finding_id, v.name
            """,
            ids,
        ).fetchall():
            tags.setdefault(int(finding_id), []).append(str(name))
    db.close()
    print(json.dumps({
        "schema": "audit-critical/1",
        "impact": impact,
        "total": int(total),
        "offset": offset,
        "returned": len(rows),
        "rows": [
            {
                "finding_id": int(row[0]),
                "title": row[1] or "",
                "protocol": row[2] or "",
                "languages": row[3],
                "tags": tags.get(int(row[0]), []),
            }
            for row in rows
        ],
        "note": "Corpus metadata only; a row is prior art, never target evidence.",
    }, indent=2, ensure_ascii=False))


def cmd_tag_findings(args):
    """Return a bounded, read-only ID list for one tag, ordered by finding ID."""
    idx = load_index()
    db = connect_readonly(db_path(idx))
    cur = db.cursor()
    tag = cur.execute("SELECT id, name FROM vuln_tags WHERE name = ? COLLATE NOCASE", (args.tag,)).fetchone()
    if not tag:
        print(json.dumps({"error": "tag not found", "tag": args.tag}))
        return
    limit = max(1, min(int(args.limit), 1000))
    offset = max(0, int(args.offset))
    total = cur.execute(
        "SELECT COUNT(*) FROM finding_vuln_tags WHERE vuln_tag_id = ?", (tag[0],)
    ).fetchone()[0]
    rows = cur.execute(
        """
        SELECT f.id, f.title, f.impact, f.protocol_name, COALESCE(f.languages, '')
        FROM findings f
        JOIN finding_vuln_tags fvt ON fvt.finding_id = f.id
        WHERE fvt.vuln_tag_id = ?
        ORDER BY f.id
        LIMIT ? OFFSET ?
        """,
        (tag[0], limit, offset),
    ).fetchall()
    db.close()
    print(json.dumps({
        "schema": "audit-tag-findings/1",
        "tag": str(tag[1]),
        "tag_id": int(tag[0]),
        "total": int(total),
        "offset": offset,
        "limit": limit,
        "rows": [
            {
                "finding_id": int(row[0]),
                "title": str(row[1] or ""),
                "impact": str(row[2] or "UNKNOWN").upper(),
                "protocol": str(row[3] or ""),
                "languages": str(row[4] or ""),
            }
            for row in rows
        ],
        "note": "A tag is coarse historical metadata; membership is not proof of relevance or mechanism equivalence.",
    }, indent=2, ensure_ascii=False))


def cmd_tag_labels(args):
    """Return the tags of up to 500 finding IDs, read-only."""
    ids = []
    for token in str(args.ids).split(","):
        token = token.strip()
        if token:
            try:
                ids.append(int(token))
            except ValueError:
                print(json.dumps({"error": f"not an integer finding id: {token!r}"}))
                return
    ids = list(dict.fromkeys(ids))[:500]
    if not ids:
        print(json.dumps({"error": "no finding ids supplied"}))
        return
    idx = load_index()
    db = connect_readonly(db_path(idx))
    cur = db.cursor()
    placeholders = ",".join("?" for _ in ids)
    rows = cur.execute(
        f"""
        SELECT fvt.finding_id, vt.name
        FROM finding_vuln_tags fvt
        JOIN vuln_tags vt ON vt.id = fvt.vuln_tag_id
        WHERE fvt.finding_id IN ({placeholders})
        ORDER BY fvt.finding_id, vt.name
        """,
        ids,
    ).fetchall()
    db.close()
    mapping = {int(item): [] for item in ids}
    for finding_id, name in rows:
        mapping[int(finding_id)].append(str(name))
    print(json.dumps({
        "schema": "audit-tag-labels/1",
        "labels": {str(key): value for key, value in mapping.items()},
        "requested": len(ids),
        "labelled": sum(1 for value in mapping.values() if value),
        "note": "Tags are coarse historical metadata and may be missing or multi-label.",
    }, indent=2, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("stats"); st.set_defaults(fn=cmd_stats)
    tg = sub.add_parser("tags", help="List read-only vulnerability tags and row counts")
    tg.set_defaults(fn=cmd_tags)
    tf = sub.add_parser("tag-findings", help="List bounded finding IDs carrying one tag")
    tf.add_argument("--tag", required=True)
    tf.add_argument("--limit", type=int, default=200)
    tf.add_argument("--offset", type=int, default=0)
    tf.set_defaults(fn=cmd_tag_findings)
    cr = sub.add_parser("critical", help="Index the highest-impact corpus rows (metadata only)")
    cr.add_argument("--impact", default="CRITICAL")
    cr.add_argument("--limit", type=int, default=2000)
    cr.add_argument("--offset", type=int, default=0)
    cr.set_defaults(fn=cmd_critical)
    tl = sub.add_parser("tag-labels", help="Return the tags of bounded finding IDs")
    tl.add_argument("--ids", required=True, help="Comma-separated finding IDs (max 500)")
    tl.set_defaults(fn=cmd_tag_labels)
    gp = sub.add_parser("gaps", help="Regenerate the measured corpus retrieval-gap report")
    gp.add_argument("--out", help="Optional output Markdown path")
    gp.set_defaults(fn=cmd_gaps)
    r = sub.add_parser("route"); r.add_argument("--signals", required=True)
    r.add_argument("--runtime"); r.add_argument("--evidence"); r.set_defaults(fn=cmd_route)
    l = sub.add_parser("lookup"); l.add_argument("--term", required=True)
    l.add_argument("--runtime"); l.add_argument("--signals"); l.add_argument("--limit", type=int)
    l.set_defaults(fn=cmd_lookup)
    ls = sub.add_parser("local-search", help="Search local knowledge and checklist trees without querying SQLite directly")
    ls.add_argument("--query", required=True)
    ls.add_argument("--runtime")
    ls.add_argument("--limit", type=int, default=5)
    ls.set_defaults(fn=cmd_local_search)
    pa = sub.add_parser("prior-art", help="Search the full findings FTS corpus without vulnerability-tag filtering")
    pa.add_argument("--query", required=True, help="Target-derived root cause, trigger, path, and precondition terms")
    pa.add_argument("--runtime", help="Annotate the audited runtime; search is not filtered by language")
    pa.add_argument("--limit", type=int, default=50)
    pa.add_argument("--mode", choices=["all", "any"], default="all",
                    help="Require every normalized token (all) or any token (any, broader recall)")
    pa.set_defaults(fn=cmd_prior_art)
    fd = sub.add_parser("finding", help="Retrieve a bounded full-text report by corpus finding ID")
    fd.add_argument("--id", type=int, required=True)
    fd.add_argument("--max-chars", type=int, default=20000)
    fd.set_defaults(fn=cmd_finding)
    cb = sub.add_parser("corpus-batch", help="Export complete report bodies in audited, unfiltered ID pages")
    cb.add_argument("--after-id", type=int, default=0, help="Resume after this finding ID")
    cb.add_argument("--max-id", type=int, help="Reuse the first page's max_id to keep a stable ID range")
    cb.add_argument("--limit", type=int, default=100, help="Rows per page (1-100)")
    cb.add_argument("--out", required=True, help="New JSON output path; existing files are never overwritten")
    cb.set_defaults(fn=cmd_corpus_batch)
    v = sub.add_parser("validate"); v.add_argument("--report", required=True); v.add_argument("--evidence", required=True)
    v.add_argument("--target-root")
    v.add_argument("--audit-run", help="Completed code-gated audit run ID; also accepted from evidence.audit_run_id")
    v.set_defaults(fn=cmd_validate)
    rn = sub.add_parser("render"); rn.add_argument("--report", required=True); rn.add_argument("--out", required=True)
    rn.set_defaults(fn=cmd_render)
    an = sub.add_parser("analyze"); an.add_argument("--source", required=True); an.add_argument("--runtime")
    an.set_defaults(fn=cmd_analyze)
    sv = sub.add_parser("severity"); sv.add_argument("--impact", help="impact level (legacy)")
    sv.add_argument("--formula", help="Hacken formula L,I,E,C (e.g. 3,4,0,0)")
    sv.set_defaults(fn=cmd_severity)
    gr = sub.add_parser("graph"); gr.add_argument("--tool", required=True,
        choices=["data_flow","value_flow","storage_graph","call_graph","cfg",
                 "storage_functions","call_graph_extract","paths","full_graph"])
    gr.add_argument("--source", required=True); gr.set_defaults(fn=cmd_graph)
    vr = sub.add_parser("verify-receipt"); vr.add_argument("--report", required=True)
    vr.set_defaults(fn=cmd_verify_receipt)
    args = p.parse_args()
    args.fn(args)

if __name__ == "__main__":
    main()
