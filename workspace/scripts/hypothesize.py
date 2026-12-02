#!/usr/bin/env python3
"""
hypothesize.py — static signal-based candidate generation.
Outputs unvalidated review candidates; it does not derive proven properties
or generate executable tests. Supports Solidity, Move (Sui/Aptos), Rust (Solana).
Output: audit/hypotheses.jsonl
"""
import os, re, json, glob, argparse
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
DSH_ROOT = os.path.join(PROJECT, ".dsh")
AUDIT = os.path.join(DSH_ROOT, "audit")

INVARIANT_PATTERNS = {
    'evm': [
        {'name': 'conservation', 'regex': r'(?:balance|totalSupply|totalShares)\s*(?:[-+*/]?=)', 'desc': 'Balance or supply state update detected; derive accounting relations and units from target semantics'},
        {'name': 'access_control', 'regex': r'(?:onlyOwner|onlyRole|require\s*\(\s*msg\.sender)', 'desc': 'Authorization-related syntax detected; map protected functions, roles, and transitions'},
        {'name': 'overflow', 'regex': r'(?:\+\+|--|\+=|-=|\*=)', 'desc': 'Arithmetic state-update syntax detected; inspect checked and unchecked behavior plus domain bounds'},
        {'name': 'external_call', 'regex': r'\w+\.\w+\s*\(', 'desc': 'Member-call syntax detected; determine whether it is external and inspect call ordering'},
        {'name': 'vault_accounting', 'regex': r'\b(?:deposit|withdraw|redeem|totalAssets|totalSupply|convertToShares|convertToAssets|previewDeposit|previewWithdraw)\b', 'desc': 'Vault/share accounting signals; derive asset/share relations from target semantics'},
        {'name': 'lending_accounting', 'regex': r'\b(?:borrow|repay|liquidat\w*|collateral|healthFactor|totalDebt|debt)\b', 'desc': 'Lending/collateral signals; derive position and solvency bounds from target semantics'},
        {'name': 'oracle_dependency', 'regex': r'\b(?:latestRoundData|latestAnswer|priceFeed|oracle|answer|updatedAt)\b', 'desc': 'Oracle signals; derive validation and freshness constraints from target semantics'},
        {'name': 'interest_accrual', 'regex': r'\b(?:interest|borrowRate|supplyRate|accrue|borrowIndex|debtIndex)\b', 'desc': 'Interest signals; derive accrual behavior and exceptions from target semantics'},
        {'name': 'timestamp', 'regex': r'(?:block\.timestamp|now)', 'desc': 'Timestamp-dependent syntax detected; validate timing assumptions and boundary behavior'},
        {'name': 'delegatecall', 'regex': r'delegatecall', 'desc': 'Delegatecall syntax detected; inspect target selection and storage context'},
        {'name': 'selfdestruct', 'regex': r'selfdestruct|suicide', 'desc': 'Selfdestruct-related syntax detected; check compiler and EVM semantics plus reachability'},
        {'name': 'reentrancy', 'regex': r'\.call\{value:', 'desc': 'Low-level value-call syntax detected; test callback reachability and state ordering'},
    ],
    'move': [
        {'name': 'resource_safety', 'regex': r'(?:move_to|move_from|borrow_global)', 'desc': 'Resource safety: verify no resource leak or double spend'},
        {'name': 'signer_check', 'regex': r'signer\s*:', 'desc': 'Signer validation: verify signer is authorized'},
        {'name': 'arithmetic', 'regex': r'(?:\+|\-|\*|/)', 'desc': 'Arithmetic: Move aborts on overflow, but check logic'},
        {'name': 'cross_module', 'regex': r'(\w+)::(\w+)', 'desc': 'Cross-module call: verify module dependency'},
        {'name': 'timestamp', 'regex': r'(?:timestamp|epoch|now)', 'desc': 'Time dependency: verify oracle freshness'},
    ],
    'rust': [
        {'name': 'overflow', 'regex': r'(?:wrapping_|overflowing_|checked_|saturating_)', 'desc': 'Integer handling: verify overflow behavior'},
        {'name': 'account_validation', 'regex': r'(?:owner|signer|authority)', 'desc': 'Account validation: verify ownership checks'},
        {'name': 'cpi', 'regex': r'invoke(?:_signed)?\s*\(', 'desc': 'CPI: verify program ID and account ownership'},
        {'name': 'pda', 'regex': r'find_program_address|create_program_address', 'desc': 'PDA: verify derivation seeds and bump'},
        {'name': 'token_account', 'regex': r'(?:TokenAccount|token::)', 'desc': 'Token account: verify mint, owner, amount'},
    ],
}

PROTOCOL_INVARIANTS = [
    {
        'name': 'vault_liability_backing',
        'statement': 'Candidate: successful redemptions remain within protocol-defined realizable backing.',
        'runtime': 'evm', 'signals': ['vault_accounting'],
        'questions': ['How are strategy assets, fees, donations, losses, and reserved liabilities counted?',
                      'Which conversion and rounding rules define redeemable assets?'],
    },
    {
        'name': 'share_conversion_bounds',
        'statement': 'Candidate: asset/share conversions obey the target-defined rounding and redemption bounds.',
        'runtime': 'evm', 'signals': ['vault_accounting'],
        'questions': ['Are shares and assets compared in compatible units and decimals?',
                      'What are the exact preview/deposit/withdraw rounding guarantees?'],
    },
    {
        'name': 'collateralized_position_bounds',
        'statement': 'Candidate: successful borrow/withdraw transitions obey the protocol-defined collateral and debt limits.',
        'runtime': 'evm', 'signals': ['lending_accounting'],
        'questions': ['What oracle, decimals, liquidation threshold, and account-health relation apply?',
                      'Which undercollateralized states are intentionally reachable before liquidation?'],
    },
    {
        'name': 'oracle_observation_validity',
        'statement': 'Candidate: accepted oracle observations satisfy the target-defined answer, round, and freshness constraints.',
        'runtime': 'evm', 'signals': ['oracle_dependency'],
        'questions': ['What are valid answer bounds, decimals, round-completion rules, and maximum age?',
                      'Can the test mock or fork represent the relevant feed behavior?'],
    },
    {
        'name': 'interest_accrual_consistency',
        'statement': 'Candidate: interest/debt updates match the target model across time and state transitions.',
        'runtime': 'evm', 'signals': ['interest_accrual'],
        'questions': ['Which actions can reduce debt or reset indices?',
                      'What time, precision, compounding, and rounding rules are specified?'],
    },
    {
        'name': 'authorization_preservation',
        'statement': 'Candidate: restricted state changes require the target-defined role, except explicit authorized grants/revocations.',
        'runtime': 'any', 'signals': ['access_control', 'signer_check', 'account_validation'],
        'questions': ['Which functions and state transitions are privileged?',
                      'How do initialization, role transfer, revocation, and upgrade paths work?'],
    },
]

ADVERSARIAL_SEQUENCES = [
    {'name': 'flash_loan_cycle', 'desc': 'Borrow -> manipulate -> repay in one transaction', 'terms': ['flashloan', 'flash_loan', 'borrow', 'swap'], 'min_terms': 2},
    {'name': 'donation_attack', 'desc': 'Donate tokens to inflate share price, then deposit', 'terms': ['donate', 'balanceOf', 'shares', 'first depositor'], 'min_terms': 2},
    {'name': 'sandwich', 'desc': 'Front-run -> victim -> back-run', 'terms': ['swap', 'slippage', 'minAmountOut'], 'min_terms': 2},
    {'name': 'reentrancy_callback', 'desc': 'External call -> reenter before state update', 'terms': ['call', 'transfer', 'send', 'callback'], 'min_terms': 1},
    {'name': 'cross_function', 'desc': 'Call function A to set up state, then function B to exploit', 'terms': ['deposit', 'withdraw', 'borrow', 'repay'], 'min_terms': 2},
]

def detect_language(source_dir):
    """Detect target language from file extensions."""
    langs = set()
    for ext in ('*.sol',): 
        if glob.glob(os.path.join(source_dir, '**', ext), recursive=True):
            langs.add('evm')
    for ext in ('*.move',):
        if glob.glob(os.path.join(source_dir, '**', ext), recursive=True):
            langs.add('move')
    for ext in ('*.rs',):
        if glob.glob(os.path.join(source_dir, '**', ext), recursive=True):
            langs.add('rust')
    return langs or {'evm'}

def extract_code_signals(source_dir, lang):
    """Extract code signals relevant to invariant checking."""
    signals = defaultdict(list)
    ext_map = {'evm': '*.sol', 'move': '*.move', 'rust': '*.rs'}
    for path in glob.glob(os.path.join(source_dir, '**', ext_map.get(lang, '*.sol')), recursive=True):
        with open(path, encoding='utf-8', errors='replace') as source:
            text = source.read()
        for inv in INVARIANT_PATTERNS.get(lang, []):
            matches = re.findall(inv['regex'], text, re.IGNORECASE)
            if matches:
                signals[inv['name']].append({
                    'file': os.path.relpath(path, source_dir),
                    'count': len(matches),
                    'desc': inv['desc'],
                })
    return dict(signals)

def source_files(source_dir, lang):
    ext_map = {'evm': '*.sol', 'move': '*.move', 'rust': '*.rs'}
    pattern = ext_map.get(lang)
    if not pattern or not os.path.isdir(source_dir):
        return []
    return sorted(glob.glob(os.path.join(source_dir, '**', pattern), recursive=True))

def source_term_evidence(source_dir, lang, terms):
    term_tokens = {
        term: re.findall(r'[a-z0-9]+', term.lower())
        for term in terms
    }
    matched_terms = set()
    evidence_paths = set()
    for path in source_files(source_dir, lang):
        try:
            with open(path, encoding='utf-8', errors='replace') as source:
                text = source.read().lower()
        except OSError:
            continue
        identifiers = [token.lower() for token in re.findall(r'[a-zA-Z_][a-zA-Z0-9_]*', text)]
        identifier_set = set(identifiers)
        for term, words in term_tokens.items():
            if not words:
                continue
            matched = ''.join(words) in {re.sub(r'[^a-z0-9]', '', token) for token in identifiers}
            if len(words) > 1:
                matched = matched or all(word in identifier_set for word in words) or any(
                    identifiers[index:index + len(words)] == words
                    for index in range(len(identifiers) - len(words) + 1)
                )
            else:
                matched = matched or words[0] in identifier_set
            if matched:
                matched_terms.add(term)
                evidence_paths.add(os.path.relpath(path, source_dir))
    return sorted(matched_terms), sorted(evidence_paths)

def generate_hypotheses(source_dir, lang, signals):
    """Generate hypotheses from invariants + adversarial sequences."""
    hypotheses = []

    # BUG FIX: don't generate hypotheses if no signals found
    if not signals:
        print("  WARNING: no code signals found — skipping hypothesis generation")
        return hypotheses

    for inv in PROTOCOL_INVARIANTS:
        if inv['runtime'] in ('any', lang):
            relevant_signals = [name for name in inv['signals'] if signals.get(name)]
            if not relevant_signals:
                continue
            evidence_paths = sorted({
                item['file']
                for signal_name in relevant_signals
                for item in signals[signal_name]
            })
            hypotheses.append({
                'id': f"inv-{inv['name']}",
                'type': 'invariant',
                'invariant': inv['name'],
                'statement': inv['statement'],
                'runtime': lang,
                'status': 'candidate_unvalidated',
                'generation_basis': 'static_regex_signal_match',
                'signals_found': relevant_signals,
                'evidence_paths': evidence_paths,
                'preconditions_to_resolve': inv['questions'],
                'falsification_test': 'Not generated: derive an assertion and handler from target evidence before writing a test.',
            })

    # Adversarial sequences require lexical evidence in target source, not signal descriptions.
    for seq in ADVERSARIAL_SEQUENCES:
        relevant_terms, evidence_paths = source_term_evidence(source_dir, lang, seq['terms'])
        if len(relevant_terms) < seq.get('min_terms', 1):
            continue
        hypotheses.append({
            'id': f"adv-{seq['name']}",
            'type': 'adversarial_sequence',
            'sequence': seq['name'],
            'statement': seq['desc'],
            'runtime': lang,
            'relevant_terms': relevant_terms,
            'evidence_paths': evidence_paths,
            'generation_basis': 'target_source_token_match',
            'falsification_test': 'Not generated: define a target-backed property and action sequence before writing a test.',
        })

    # Signal-based hypotheses
    for sig_name, sig_data in signals.items():
        total_count = sum(d['count'] for d in sig_data)
        hypotheses.append({
            'id': f"sig-{sig_name}",
            'type': 'signal',
            'signal': sig_name,
            'statement': f"Code contains {total_count} instances of '{sig_name}' pattern",
            'runtime': lang,
            'locations': sig_data[:5],
            'falsification_test': f"Review each '{sig_name}' location for correctness",
        })

    for hypothesis in hypotheses:
        hypothesis['validation_status'] = 'candidate_unvalidated'

    return hypotheses

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True, help='Path to source directory')
    parser.add_argument('--runtime', default=None, help='Force runtime (evm/move/rust)')
    args = parser.parse_args()

    # Detect language
    langs = {args.runtime} if args.runtime else detect_language(args.source)
    print(f"=== Detected runtime(s): {', '.join(langs)} ===")

    all_hypotheses = []
    for lang in langs:
        print(f"\n--- Processing {lang} ---")
        signals = extract_code_signals(args.source, lang)
        print(f"  Signals found: {len(signals)}")
        for name, data in signals.items():
            total = sum(d['count'] for d in data)
            print(f"    {name}: {total} instances in {len(data)} files")

        hypotheses = generate_hypotheses(args.source, lang, signals)
        all_hypotheses.extend(hypotheses)
        print(f"  Hypotheses generated: {len(hypotheses)}")

    # Write output
    os.makedirs(AUDIT, exist_ok=True)
    out_path = os.path.join(AUDIT, 'hypotheses.jsonl')
    with open(out_path, 'w') as f:
        for h in all_hypotheses:
            f.write(json.dumps(h, ensure_ascii=False) + '\n')

    # Summary
    by_type = defaultdict(int)
    for h in all_hypotheses:
        by_type[h['type']] += 1

    print("NOTE: generated entries are unvalidated candidates, not executable properties, findings, or severity assessments.")
    print(f"\n=== DONE ===")
    print(f"Total hypotheses: {len(all_hypotheses)}")
    print(f"By type: {dict(by_type)}")
    print(f"Output: {out_path}")

if __name__ == '__main__':
    main()
