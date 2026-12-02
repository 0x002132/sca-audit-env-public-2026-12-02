# Skill routing — which installed skill answers which question

Skills live in `.agents/skills/` (installed by `npx skills`, pinned in `skills-lock.json`) and
`.dsh/skills/`. They are advisory text: **`AGENTS.md` wins over any skill**. A skill that defines its
own passes, gate, report or severity does not replace `docs/audit-loop-v3.md`, `eval.py` or
`report_generator.py`. This page routes skills; it adds no coverage obligation.

| when | load |
|---|---|
| unfamiliar target, before hunting | `audit-context-building`; pre-audit recon → `x-ray` |
| a suspected bug needs a verdict | `fp-check` |
| a bug is confirmed, ask where else it occurs | `variant-analysis` |
| reviewing a diff, upgrade or PR | `differential-review` |
| proxy, delegatecall storage, upgrade safety | `proxy-upgrade-safety` + `upgrade-solidity-contracts` |
| writing or repairing a finding report | `audit-report` — verbatim source embed, the bound that missed, sibling contrast, impact as a formula, explicit boundary |
| scoring a finding | `cvss-scoring` — it emits **v4.0**, convert to v3.1 before `report.json` |
| invariant / fuzz suite | `fizz`, `property-based-testing` — they want echidna or medusa, neither installed here |
| first contact with a repo, any language | `code-scan` — map + gate before a hypothesis |
| adding a tool, hook or command | `plugin-author` |
| adding or debugging an MCP server | `mcp-author` |
| looking for a skill that does not exist yet | `find-skills` |
| a window / ordering / two-components-one-state question | `hunt-interaction-timing` |
| a removal path touching a summed state | `accounting-corruption-removal-flows` |
| announced-versus-measured value at an attestation or settlement door | `attestation-announced-vs-measured` |
| two bounded defects composed into one loss | `chained-multi-defect` |
| a quote at one time and execution at another | `quote-execution-slippage` |
| a slot keyed by an identifier one writer overwrote | `concurrent-fulfillment-overwrite` |
| a settlement path that finalizes a void | `settlement-void-no-verification` |
| a control enforced on one path and reachable through another | `integration-lock-bypass` |
| any oracle or signer value entering state | `oracle-price-validation` |
| any verified off-chain signature | `signature-replay`, `static-domain-separator-replay` |
| upgradeable or clone-based contract | `proxy-initialization` |
| a vault or accumulator priced from `balanceOf(this)` | `first-depositor-inflation`, `lending-erc4626-share-inflation` |
| maintenance / rescue / sweep paths | `housekeeping-exit-missing-bounds` |
| the smallest-unit and rounding question | `micro-gap-cognition` |
| order / overlap / not-from-1 inputs | `rule-overlap` |
| a rate clock that refreshes before it settles | `jit-yield-observation-window` |
| fee leaks composed over many steps | `fee-window-bad-debt-composition` |
| timelock / queue / scheduled execution | `timelock-queue-cancellation` |
| a transfer that invokes code mid-update | `transfer-hook-callback-reentrancy` |
| a reset, re-queue or re-enroll path | `duplicate-entry-state-reset` |
| config change leaving a position owed-but-weightless | `zombie-weight-debt-socialization` |
| `tx.origin` / `code.length` / 7702 / 4337 | `eoa-boundary` |
| before any claim is written | `critical-path`, `verification-before-claim` |
| the loop stops when nobody talks | `loop-engineering` |
| the row contract and unit dispatch | `unit-row-contract` |
| writing or changing a model-facing tool definition | `agent-experience` |

## AI engineering (model training, steering, research)

These route knowledge, not audit work. `AGENTS.md` still wins; no skill here may define a competing
gate, report or severity.

| when | load |
|---|---|
| train, post-train, fine-tune or distil a model | `huggingface-llm-trainer`, `trl-training`, `peft-fine-tuning`, `verl-rl-training`, `fine-tuning-expert`, `finetuning-method-selection`, `knowledge-distillation` |
| steer a model toward one behaviour; the recipe | `ai-post-training` (task contract → verifier → data → SFT → RLVR → gate) |
| prompt and context shaping | `prompt-engineering-patterns`, `ai-prompt-engineering-safety-review`, `ai-first-engineering` |
| data and evaluation for a model | `generate-synthetic-data`, `dataset-curation`, `eval-engineering`, `llm-evaluation`, `evaluation-methodology` |
| small-model MoE, routing, specialist lanes | `moe-training`, `ai-post-training` §Mixture-of-Experts |
| swarm, sub-agent chain, group of agents | `multi-agent-orchestration`, `multi-agent-patterns`, `subagents-orchestration-guide`, `agent-swarm`, `agent-swarm-deployer`, `agent-orchestration-multi-agent-optimize`, `crewai-multi-agent`, `deep-agents-memory` |
| research a question and cite sources | `research`, `firecrawl-deep-research`, `firecrawl-research-papers`, `ai-research-explore` |
| serving or quantising a trained model | `gguf-quantization` |

**Do not load `solidity-auditor` as a round driver.** Its description triggers on the word "audit",
which is every task in this workspace, and it defines its own passes, ledger, report and gate —
exactly the competing unit of work that `docs/audit-loop-v3.md` forbids. At most a second opinion on
one file, with the round's `DISPOSITIONS.tsv` still authoritative.
