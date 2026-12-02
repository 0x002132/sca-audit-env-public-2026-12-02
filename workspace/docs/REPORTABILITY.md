# Reportability — every target, before `report.json`

A proven defect is not yet a payable finding. The gates below are checked in this order, for **every**
target and **every** program.

1. **Exposure, lifecycle & client-flow consistency.** Does the code run for anyone but its author, is the target lifecycle (deployment, initialization, unlocking, parameter setup) genuinely permissionless in production, and how do official SDKs, frontends, and live mainnet transactions populate gas/fee attachments and optional fields? Passing a contract's on-chain minimum guard does not prove honest production users send values that low; verify supported client flows and recent live transactions. Cite a deployment entry, an SDK/backend import, or a program statement that the component is paid for. Defects reachable only on an admin-initialized, locked-by-default, self-deployed, or sub-client surface — or remediations that break valid production payloads — fail consistency unless an untrusted caller can reach that state on live production flows.
2. **Consent, counterfactual delta & impact scope.** Who must misconfigure for the state to exist, and who is harmed relative to an honest baseline? If harm lands solely on the submitting caller (including single-submitter failures filtered by standard pre-broadcast wallet/frontend simulation with no cross-user or protocol solvency impact), occurs only when the affected party disables their own standard slippage/minimum-output protections, or already occurs under honest baseline inputs / intentional test-fixture boundaries, the program treats it as user-chosen risk or design intent, not a protocol bug. Documented alternatives ("set this flag", "use amount 1") count against reportability, not for it.
3. **Novelty, cross-session root-cause non-duplication & artifact fidelity.** On any continuation session (`Session N > 1`), build the Excluded Root-Cause Register (`node bin/prior-art-check.mjs --target <prefix> --register`) before reading source so prior root causes stay excluded, prior refuted/by-design paths re-open only when code or assumptions change, and hunting targets uncovered surfaces. Pin every coupled repository in a chain to its latest upstream release/commit, check the program's submission history, full vendor audit reports, and repo docs, and apply the **Patch-Collapse Test**: if one minimal patch to an earlier root defect automatically eliminates the new candidate regardless of entrypoint, caller, parameter, or downstream symptom, both share one root cause and are duplicates paying zero. Same-commit variants of a prior defect are duplicates; re-entering a prior site is reportable only as a `FIX-RESIDUAL` on a newer commit whose patch left an unguarded branch/twin bypassable (citing the exact commit/patch diff), or as an independent defect requiring a distinct patch. Keep quoted source verbatim against its cited line range; `scripts/novelty_gate.py` blocks unresolved sibling file+symbol, fingerprint, and prose collisions.
4. **Dampers, runtime & proof-chain consistency.** Enumerate the protocol's designed mitigations (withdrawal fee, timelock, cooldown, rate limit, change caps) and their ENABLED state per deployment, match all three live layers together (live bytecode, live instance reserves/parameters, and live network runtime config), forbid legacy or default test-suite network presets (`*_LEGACY`, stale VM/simulator fee tables) unless verified against live mainnet gas price, fee/storage schedules, protocol version, and resource limits, and sanity-check `Δfee / Δgas` directly from the PoC trace. Quantify caller capital cost against actual damage on live pool/instance scale (reject toy parameters or capital costs far exceeding damage), and execute both upstream producer and downstream consumer with schema-valid inputs for any cross-component claim. Harm existing only because a damper is disabled, because sandbox fee/gas pricing lags live mainnet, because inputs are below supported client attachments or mocked, or because the downstream consumer was never executed is not a proven live defect.
5. **Design semantics.** Does the harm fall out of the pricing/accounting MODEL itself (epoch-updated
   rates, pro-rata-at-recognition) or out of a defect in the code path? A model consequence is
   by-design and dies at triage. Answer three sub-questions in the row: (a) structural window or
   race-dependent? (a structural window with no front-running is the stronger claim and can overturn
   prior closures); (b) does the measured pair sit INSIDE the configured change limits (so dampers
   cannot be cited against it)? (c) is the trigger inside the design's own intended beneficiary set?
   Four venue rules (2026-11-18): (d) PARAMETER REALISM — the measured reach must sit near DEPLOYED
   parameters, not PoC extremes, and a report admission that the deployed distance is unmeasured
   becomes the closing ground; (e) a FAIL-OPEN/SWALLOW policy documented as intentional is not a link
   in a harm chain; (f) MITIGATION INHERITANCE — a composition must bypass the safeguard that saves
   each single link, or it is a duplicate of the single-link report; (g) a DOCUMENTED AUDIT ASSUMPTION
   is a design basis — the claim must show the assumption fails.
6. **Trust split and architecture (nado closures 2026-11-18).** Name what the on-chain layer
   deliberately delegates to engine/sequencer/ops; "on-chain does not check X" dies when X is the
   documented invariant of the trusted component. Check deployment architecture: exploits needing
   coexisting instances are informative on a single-instance architecture (record the re-open
   trigger). Measure the attacker's staging cost and run the ops recovery before claiming.
7. **Flow semantics and harm ontology (the deep test, reward-stream closure 2026-11-18).**
   (a) ONTOLOGY: did the victim ever own or was ever owed what was lost? A shortfall of reward never
   enrolled for is an opportunity that never became property — magnitude without ontology measures the
   wrong thing. (b) AGENCY: who controls the ordering, publication timing or trigger? A self-controlled
   timeline or a documented recovery one call away is not an imposed harm. (c) FLOW BINDING: at which
   event does the state bind, what did the design EXPLICITLY exclude, and what recovery does it
   document? RUN both user exit paths and existing in-contract admin/operational parameter recovery (e.g. parameter retune + rebalance or retry) yourself before claiming a freeze is permanent or requires a code upgrade/timelock: if your own test confirms an existing exit or admin parameter recovery restores the state without code upgrade, downgrade or close the claim accordingly.

Any failed gate → the row stays `analysed` with the failing gate named. Receipts:
`audits/relay-core-20261125/RULINGS.md` (each ruling names the gate that decided it: a design-intent
negative, a precondition, a prior-art duplicate) and `audits/relay-oracle-20261123/ROUND-CLOSE.md`
(a HIGH candidate demoted to `analysed` on the production numbers). The 2026-11-12 closures of the
1inch programme — HIGH as Duplicate + non-production, MEDIUM as maker-side configuration — are the
same shape and are recorded in the decision ledger. Full writing procedure: skill `audit-report`;
severity and the three hunt levels: `docs/TARGET-LEVEL.md`.
