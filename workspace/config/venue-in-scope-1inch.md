# 1inch Smart Contract — the venue's OWN in-scope list (fetched from hackenproof.com/programs/1inch-smart-contract, 2026-11-17)

## In-scope vulnerabilities (verbatim)
* Reentrancy
* Reordering
* Overflows and underflows
* Stealing or loss of funds
* Unauthorized transaction
* Transaction manipulation
* Attacks on logic (behavior of the code is different from the business description)

All in-scope reports must include a PoC with real-world impact.

## Excluded (verbatim, key rows)
* Lack of support for Fee-on-Transfer (FoT) tokens
* Theoretical or purely speculative exploits without demonstrated business impact
* Vulnerabilities in imported contracts
* Non-production vulnerabilities are limited to High severity
* Bounty reward is determined by the proportion of potential damage and is limited by a severity rewards range

## Severity (the program's own matrix, config/program-terms/1inch.json)
Critical = loss of funds with NO preconditions | High = loss of funds WITH preconditions, or a lasting freeze

## Routing rule (the guard fix, 2026-11-17)
A severity_guard REFUSAL at CRITICAL that names preconditions is NOT an unreportable finding:
re-band to HIGH and re-run the guard. The venue pays "loss with preconditions" as High and lists
"unauthorized transaction" and "attacks on logic" as in-scope. A refused CRITICAL is a routing
event, never a verdict of "not a finding".
