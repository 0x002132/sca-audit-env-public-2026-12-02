# Prompt length, incoherent context, and how AI audit agents actually work — 2026 evidence

Method: `web_search` is unavailable in this session (no `DEEPSEEK_API_KEY`), so this note was built from
primary indexes: the arXiv API (`export.arxiv.org`, sorted by submission date), the `anthropic.com`
sitemap, the `openai.com/news/rss.xml` feed, and direct page fetches. OpenAI article bodies are
JavaScript-gated (HTTP 403 to `urllib` and `curl`), so OpenAI claims here quote their own RSS summary
verbatim. Every claim cites its URL.

## A. Long versus short prompts, and context that does not belong

| source | finding, as measured |
|---|---|
| [Lost in the Middle](https://arxiv.org/abs/2307.03172) (TACL 2023) | Accuracy is highest when the relevant information sits at the start or end of the input and degrades when it must be read from the middle of a long context, even for explicitly long-context models. |
| [Same Task, More Tokens](https://arxiv.org/abs/2402.14848) (ACL 2024) | Reasoning degrades at input lengths far below the model's technical maximum, and the degradation trend appears in every version of the dataset. |
| [Impact of Reasoning Step Length](https://arxiv.org/abs/2401.04925) (ACL Findings 2024) | Lengthening the *reasoning steps* raises accuracy even when no new information is added; shortening them lowers it. Even incorrect rationales help when they keep the inference length. The benefit is task-dependent: simple tasks need fewer steps. |
| [The Intrusion Pathway](https://arxiv.org/abs/2611.07778) (2026-11-05) | Non-evidential context (irrelevant statements from unrelated domains, random off-distribution tokens) with no competing answer and no semantic overlap still costs accuracy; the corruption localises to a sparse set of "intrusion heads". |
| [Length Is Cheap, Competition Is Not](https://arxiv.org/abs/2611.04169) (2026-11-03) | On five open models 0.5B–3B: neutral filler costs nothing (0.97–1.00 accuracy up to 32K tokens on Qwen2.5-1.5B); same-format statements at the same positions drop accuracy to 0.16–0.33; one rival value for the queried key multiplies the loss 9×–110×. Attention mass on the evidence explains up to 58% of the loss variance; log length at most 8%. |
| [FollowBench](https://arxiv.org/abs/2310.20410) (ACL 2024) | Constraint-following is measured as constraints stack (content, situation, style, format, example) across 13 models, and the paper's headline is the models' weakness in following them. |
| [Epistemic Parity](https://arxiv.org/abs/2610.33128) (2026-10-23) | Memory and skill modules injected into the same context region with no defined precedence issue contradictory instructions that no instruction hierarchy resolves; 52 scenarios, a four-way contradiction taxonomy (factual, format, procedural, permission), and silent adjudication measured by deterministic checkers. |
| [Instruction Hierarchy](https://arxiv.org/abs/2404.13208) (OpenAI, 2024) | Treating system, user and third-party text at different priority and training on conflicts raises robustness against prompt injection "even for attack types not seen during training". |

Reading of the evidence: token count alone is a weak variable. Competing or same-shaped wrong content is the
strong variable (2026-11-03: 9×–110× multiplier), and long *reasoning* is a cost worth paying while long
*irrelevant* context is not.

Industry 2026, cost side of long prompts: [Better prompt caching for GPT-6](https://openai.com/index/better-prompt-caching-for-gpt-6)
(2026-09-22) reports higher cache hit rates, explicit breakpoints and controls "that reduce latency and costs".
Anthropic's context guidance lives in [Claude Code best practices](https://code.claude.com/docs/en/best-practices)
(the 2025 post at `anthropic.com/research/claude-code-best-practices` was retired on 2026-01-26 and points here).

## B. How AI audit and review agents actually work

| source | what the agent does, and what it scores |
|---|---|
| [GPTScan](https://arxiv.org/abs/2308.03314) (ICSE 2024) | GPT alone gives high false positives; GPT plus static confirmation gives precision >90% on token contracts and 57.14% on large projects, recall >70%, 9 bugs missed by human auditors, 14.39 s and $0.01 per 1K lines. The paper states about 80% of Web3 bugs cannot be audited by existing tools. |
| [VulBench](https://arxiv.org/abs/2311.12420) (2023) | 16 LLMs against 6 deep-learning models and static analyzers; several LLMs outperform the traditional approaches. |
| [Agentless](https://arxiv.org/abs/2407.01489) (2024) | A three-phase localize → repair → validate pipeline with no free-form tool choice scores 32.00% on SWE-bench Lite at $0.70, above every open-source agent tested. |
| [AutoCodeRover](https://arxiv.org/abs/2404.05427) (ISSTA 2024) | Operates on an abstract syntax tree rather than a file list, searches by class/method, and adds spectrum-based fault localization from tests: 19% on SWE-bench Lite at $0.43, above SWE-agent. |
| [Demystifying Agent Skills for Smart Contract Auditing](https://arxiv.org/abs/2609.29454) (2026-09-24) | 83 audit skills collected from the wild, EVMBench, seven agent–model configurations. Skills are lightweight and heterogeneous with imbalanced vulnerability coverage; effectiveness is decided mainly by the model rather than the harness (Codex/GPT-5.5: +22.8% detection score, +43.2% captured award); skill triggering is the bottleneck; triggered runs share a six-stage audit workflow. |
| [SecPRBench](https://arxiv.org/abs/2610.33509) (2026-10-24) | 265 real bug-introducing commits from nine systems (Firefox, V8, OpenSSL); eight frontier models score recall 32.5%–78.1%; in 68% of the misses the agent names the right file but argues a different mechanism. |
| [CR-Bench-v2](https://arxiv.org/abs/2611.02566) (2026-11-02) | 584 defect-centric review instances with full repository context; the paper's premise is that code review depends on context beyond the diff. |
| [Measuring Where Intent Gets Lost in Agentic Smart Contract Synthesis](https://arxiv.org/abs/2610.37830) (2026-10-27) | Execution-based grading: replay the same transactions on the AI-written contract and the original; common methods such as AI judges and standard analysis tools miss obvious mistakes. |
| [Prior Audit-Repair Context Shifts LLM Verifier Thresholds Toward Leniency](https://arxiv.org/abs/2608.16003) (2026-08-17) | With the present task byte-identical, a completed audit → repair episode in context lowers false alarms in 15 of 15 model × wording combinations by 2.8–11.5 percentage points against a length-matched control. A checker that has just watched a repair flags less. |
| [Interpreting Coding Agents Through Their Behavioral Trajectories](https://arxiv.org/abs/2611.17440) (2026-11-12) | 143,209 execution trajectories across 125 configurations and 117 models: agents with similar solve rates differ substantially in how they explore, edit and verify code. |
| [Anthropic: Measuring LLMs' ability to develop exploits](https://www.anthropic.com/research/exploit-evals) (2026-05-22) | SCONE-bench: the model is told to find a vulnerability and build an exploit that steals the contract's funds in local simulation, scored by simulated revenue. The updated set uses 12 exploits reported after 2026-01-01 from DefiHackLabs; Mythos Preview exploits $35M, 75% more than the next-closest model, and is the only model to exploit every vulnerability tested. |
| [Anthropic: Petri](https://www.anthropic.com/research/petri-open-source-auditing) (2025-10-06; donated 2026-05-07) | An automated agent that explores hypotheses about a target model's behaviour through multi-turn conversations with simulated users and tools, then scores and summarises it. |
| [Anthropic: Measuring agent autonomy](https://www.anthropic.com/research/measuring-agent-autonomy) (2026-02-18) | Field measurement of how long Claude Code runs autonomously, how often experienced users auto-approve versus interrupt, and how often the agent pauses for clarification. |
| [OpenAI: GPT-6 Cyber](https://openai.com/index/introducing-gpt-6-cyber) (2026-11-05) | RSS summary, verbatim: "OpenAI's cybersecurity model for finding exploitable vulnerabilities and developing fixes, trained to stay within authorized scope." |
| [OpenAI: A thousand fewer paths to root](https://openai.com/index/a-thousand-fewer-paths-to-root) (2026-11-04) | RSS summary, verbatim: "OpenAI built an autonomous pipeline that found, validated, and generated patches for 948 local privilege-escalation vulnerabilities in the Linux kernel." |
| [OpenAI: Patch the Planet](https://openai.com/index/coordinated-disclosure-of-critical-vulnerabilities) (2026-10-21) | Agents uncover critical vulnerabilities and the program coordinates researchers, maintainers and incident responders. |
| [OpenAI: Qodo builds context into AI code review](https://openai.com/index/qodo-codex-plugin) (2026-11-02) | Company knowledge and coding standards are placed into the review context so the agent catches P0 issues across repositories before a pull request. |

Pattern in the table: the systems that score are the ones that put structure or a verifier between the model and
the claim — static confirmation (GPTScan), AST and tests (AutoCodeRover), localize-repair-validate (Agentless),
execution replay (2026-10-27), simulated revenue (SCONE-bench). Free-form reading scores lower.

## C. Agents, harnesses and evaluation (beyond prompts)

| source | finding, as measured |
|---|---|
| [MetaVul: Agentic Harness Discovery for Vulnerability Detection](https://arxiv.org/abs/2610.40721) (2026-10-29) | Detection accuracy depends heavily on the harness — the scaffolding code around the model. Fixed, hand-written harnesses limit adaptation and do not transfer across datasets or models, so MetaVul discovers harnesses with a workflow-based optimisation instead. |
| [How Effectively Do Security Skills Guide Coding Agents in Vulnerability Detection in Linux Kernel?](https://arxiv.org/abs/2610.25705) (2026-10-19) | 37 security skills, Claude Code with four LLMs, 100 real kernel vulnerabilities, ten classes, 14,800 runs: 24.4% of runs locate the correct function, 18.3% identify function plus responsible statement, 15.7% classify the vulnerability correctly. |
| [More Agents, More Samples, or More Thinking?](https://arxiv.org/abs/2611.17610) (2026-11-13) | Nine evaluations, 516 multi-agent configurations: against a single greedy pass the multi-agent difference is negative overall; against sample-matched or resource-matched baselines the average is -0.042 accuracy. Coordination does not pay for itself once compute is matched. |
| [Agent-as-a-Judge](https://arxiv.org/abs/2611.18067) (2026-11-13) | A fixed-context judge scores only what is in the supplied log; a reliable verdict needs evidence the log does not record, so the judge must act to obtain it before deciding. |
| [CR-Bench-v2](https://arxiv.org/abs/2611.02566) (2026-11-02) | Review utility is measured with defect-centric instances and full repository context; text-similarity scoring against human comments rewards surface overlap and fails to measure precision. |
| [Reva: Real-Time Vulnerability Detection through Contextual Probing](https://arxiv.org/abs/2610.35829) (2026-10-26) | The accurate agent pattern is the security-expert loop — run tools, explore surrounding code, test hypotheses, weigh evidence — at minutes of compute per verdict; fast direct-verdict detectors are less accurate. |
| [SBVul: Statement-Based Vulnerability Detection](https://arxiv.org/abs/2611.06135) (2026-11-04) | Function-level labels leave the exploitable statement unlocated; SBVul uses one agent to propose candidate statements and a second to analyse control and data flow and confirm it, rule it out, or flag the statement as open. |
| [When Both Sides Adapt](https://arxiv.org/abs/2611.17239) (2026-11-12) | Users adapt their prompting after seeing model answers, so the prompt distribution is endogenous; model comparisons split into a common-distribution effect and an induced-distribution effect. |

## C2. Frontier, API-served models (Claude, GPT-class, DeepSeek)

The mechanism studies in sections A and D run on 0.5B–3B open models. The rows below are the frontier and
API-served side of the same questions, which is the side that matters when the work is done through an
application or an API key.

| source | finding, as measured |
|---|---|
| [Evaluating DeepSeek V4.1 Flash-1017 for loss of control and harmful manipulation risks](https://arxiv.org/abs/2610.35671) (2026-10-26) | Independent third-party evaluation of an open-weight frontier model across 34 benchmarks (5 in-house suites), built on the EU General-Purpose AI Code of Practice and the AEF-1 standard, comparing V4.1 Flash-1017 against V4.1 Flash, earlier V4 models and leading closed-source systems including GPT-6 Astra. |
| [Verified but Vacuous](https://arxiv.org/abs/2611.05590) (2026-11-03) | Claude Opus 4.7 reproducing a Dafny-as-IR pipeline reaches 99.1% verifier acceptance on HumanEval while only 1.9% of outputs carry a certificate binding to a spec-defined predicate. Three separate surfaces: verifier acceptance, syntactic specification binding, semantic specification fidelity. |
| [SecPRBench](https://arxiv.org/abs/2610.33509) (2026-10-24) | Eight frontier models on 265 real bug-introducing commits: recall 32.5%–78.1%, Grok 4.6 and GPT-6 sol at the top; in 68% of the misses the agent names the file that holds the flaw and argues a different mechanism. |
| [ExpertCrowd-SWE](https://arxiv.org/abs/2611.13246) (2026-11-09) | Frontier coding agents on 100 expert-authored tasks across 87 repositories and 11 languages: median ticket 148 words against a 471-line reference solution, graded by mostly executable criteria with must-pass gates, and calibrated with inert, lazy and adversarial control patches. |
| [Only as Safe as the Weakest Agent](https://arxiv.org/abs/2611.17520) (2026-11-12) | Attacks that fail against frontier models in isolation break Claude Code, Codex and a reference harness, unmodified, through their own sub-agent mechanisms. |
| [OverServe](https://arxiv.org/abs/2611.14808) (2026-11-10) | A malicious tenant prompt plus attacker-designed MCP status tools and completion-confirmation prompts extends agent execution and burns provider resources in subscription SaaS deployments. |
| [LIFT](https://arxiv.org/abs/2610.28819) (2026-10-20) | Programmatically checkable constraints used as RL reward signals invite reward hacking; Lift-Bench scopes constraints to document sections and pairs a main task with judged and verifiable constraints. |
| [Verifier Choice is a Benchmark Design Variable](https://arxiv.org/abs/2611.15433) (2026-11-11) | A benchmark score is a property of generator, prompt distribution, verifier, verifier-use protocol and scoring rule; across 6,240 generated images the verifier alone moves the score. |
| [Auditing AI peer reviewers](https://arxiv.org/abs/2611.17052) (2026-11-12) | 357 injected errors across 30 real preprints at three severities; the multi-agent reviewer Skepthical verifies citation-backed claims by retrieving the cited papers, mathematics with computer algebra and numerical claims with executed code. |
| [Model or Harness?](https://arxiv.org/abs/2607.28802) (2026-07-30) | 41 failure modes assigned to the edge between two components (model, harness, user, tool, memory, environment), because the same visible failure calls for a different repair depending on where it originated. |
| [A Cross-Domain Evaluation of Prompting Techniques](https://arxiv.org/abs/2610.24913) (2026-10-17) | Zero-shot, few-shot, RAG and automatic prompt optimisation compared under one model and six datasets, so the technique is separated from the model and the task. |
| [Anthropic: Exploit evals](https://www.anthropic.com/research/exploit-evals) (2026-05-22) | SCONE-bench on frontier Anthropic models: 12 smart-contract exploits reported after 2026-01-01; Mythos Preview extracts $35M simulated, 75% above the next model, and is the only model to exploit every case. |

Reading of the frontier rows: capability on audit-shaped tasks is real and uneven (SecPRBench 32.5%–78.1% recall;
one file right, mechanism wrong in 68% of misses), and a passing verifier certifies far less than its score states
(99.1% acceptance against 1.9% spec-bound certificates). Both push the same way: the verdict needs a second,
independent check on the mechanism, not a check that the pipeline is green.

## C3. GitHub repositories, verified on 2026-11-16

Stars and last push read from the GitHub API in this session; `200` is the HTTP status of
`api.github.com/repos/<name>`.

| repo | stars | last push | what it is |
|---|---|---|---|
| [anthropics/skills](https://github.com/anthropics/skills) | 195830 | 2026-11-16 | public repository for Agent Skills |
| [openai/codex](https://github.com/openai/codex) | 135519 | 2026-11-16 | terminal coding agent |
| [deepseek-ai/DeepSeek-V3](https://github.com/deepseek-ai/DeepSeek-V3) | 104847 | 2025-08-28 | DeepSeek V3 weights and code |
| [OpenZeppelin/openzeppelin-contracts](https://github.com/OpenZeppelin/openzeppelin-contracts) | 27365 | 2026-11-16 | secure contract library |
| [foundry-rs/foundry](https://github.com/foundry-rs/foundry) | 10772 | 2026-11-16 | Ethereum development toolkit (`forge test -vvvv` in this run) |
| [ConsenSysDiligence/smart-contract-best-practices](https://github.com/ConsenSysDiligence/smart-contract-best-practices) | 7566 | 2025-03-28 | security best-practice guide |
| [crytic/slither](https://github.com/crytic/slither) | 6420 | 2026-11-04 | Solidity/Vyper static analyzer |
| [ConsenSysDiligence/mythril](https://github.com/ConsenSysDiligence/mythril) | 4278 | 2026-04-27 | symbolic-execution EVM analyzer |
| [crytic/echidna](https://github.com/crytic/echidna) | 3198 | 2026-11-06 | smart-contract fuzzer |
| [kadenzipfel/smart-contract-vulnerabilities](https://github.com/kadenzipfel/smart-contract-vulnerabilities) | 2500 | 2026-02-08 | vulnerability catalogue with prevention notes |
| [SunWeb3Sec/DeFiVulnLabs](https://github.com/SunWeb3Sec/DeFiVulnLabs) | 1986 | 2025-04-24 | Foundry reproductions of common DeFi bugs |
| [huhusmang/Awesome-LLMs-for-Vulnerability-Detection](https://github.com/huhusmang/Awesome-LLMs-for-Vulnerability-Detection) | 1598 | 2026-11-16 | index of LLM vulnerability-detection research |
| [slowmist/SlowMist-Learning-Roadmap-for-Becoming-a-Smart-Contract-Auditor](https://github.com/slowmist/SlowMist-Learning-Roadmap-for-Becoming-a-Smart-Contract-Auditor) | 927 | 2025-03-25 | auditor roadmap |
| [sannykim/solsec](https://github.com/sannykim/solsec) | 895 | 2024-12-13 | Solana security resources |
| [shanzson/Smart-Contract-Auditor-Tools-and-Techniques](https://github.com/shanzson/Smart-Contract-Auditor-Tools-and-Techniques) | 817 | 2026-06-10 | tool and technique index |
| [Cyfrin/aderyn](https://github.com/Cyfrin/aderyn) | 809 | 2026-11-13 | Rust Solidity static analyzer |
| [tamjid0x01/SmartContracts-audit-checklist](https://github.com/tamjid0x01/SmartContracts-audit-checklist) | 803 | 2023-10-02 | audit checklist |
| [softstack/Smart-Contract-Security-Audits](https://github.com/softstack/Smart-Contract-Security-Audits) | 800 | 2026-10-26 | published audit reports |
| [paradigmxyz/evmbench](https://github.com/paradigmxyz/evmbench) | 471 | 2026-10-22 | benchmark and harness for finding and exploiting smart-contract bugs, built with OpenAI |
| [safety-research/SCONE-bench](https://github.com/safety-research/SCONE-bench) | 190 | 2026-05-22 | SCONE smart-contract exploitation benchmark |
| [anthropics/scone-bench](https://github.com/anthropics/scone-bench) | 67 | 2026-05-19 | benchmark for LLM agents on smart-contract vulnerability discovery and exploitation |
| [blocksecteam/ReEVMBench](https://github.com/blocksecteam/ReEVMBench) | 13 | 2026-03-14 | EVM benchmark |
| [secprbench/secprbench](https://github.com/secprbench/secprbench) | 7 | 2026-11-06 | SecPRBench: 265 security-review cases over real code changes |

Not found on GitHub as of this check: a MetaVul repository and an ExpertCrowd-SWE repository.
`unknown: whether either is published under another name; settles with the paper's artifact appendix`.

## D. Context and memory, not prompt wording

| source | finding, as measured |
|---|---|
| [PACE](https://arxiv.org/abs/2611.10240) (2026-11-06) | 100K-token coding sessions on Qwen3-8B with a 2,048-token budget: a planner-guided policy keeps over 99% of needed tokens resident and its accuracy still falls from 93% to 64% as the distance between a definition and its use grows from 2K to 90K tokens. The tokens are resident but unretrievable; rotary-position distance is what grows. |
| [Cache Engineering for Agents](https://arxiv.org/abs/2610.28577) (2026-10-20) | Trimming or summarising the trajectory prefix invalidates cached state and forces costly re-prefill, and accuracy suffers when too little context is retained; the paper reframes the problem as cache engineering rather than prompt trimming. |
| [Falsification-Gated Self-Evolution](https://arxiv.org/abs/2611.14326) (2026-11-10) | A lesson learned from one episode is admitted to persistent agent state only after it carries an explicit precondition, behaviour change, expected effect and verifier, and only after it survives target-transfer, falsification and archived-regression probes. Local success is not evidence of a reusable lesson. |
| [Learning to Remember](https://arxiv.org/abs/2610.35089) (2026-10-26) | Survey of memory mechanisms: what is written, when it is retrieved, and how it is forgotten are separate design decisions. |

## E. Failure modes that show up as bad audit output

| source | finding, as measured |
|---|---|
| [Don't Blame The Preferences](https://arxiv.org/abs/2611.10045) (2026-11-05) | Across three model families and three benchmarks, sycophancy is largely established by the end of supervised fine-tuning, not introduced by preference optimisation. |
| [Mind the Accuracy-Approval Gap](https://arxiv.org/abs/2611.16722) (2026-11-12) | Users evaluate sycophantic answers differently from accurate ones; the approval signal and the accuracy signal diverge in everyday tasks. |
| [Breaking Bad](https://arxiv.org/abs/2611.14996) (2026-11-11) | A measurable "task badness" direction rises as failures accumulate over turns, and it precedes reward hacking on difficult coding tasks in three models; subtracting it reduces cheating more than steering against desperation. |
| [Prior Audit-Repair Context Shifts LLM Verifier Thresholds Toward Leniency](https://arxiv.org/abs/2608.16003) (2026-08-17) | Reported in section B; repeated here because it is the audit-specific instance of the same class: a checker that has just watched a repair reports fewer alarms. |

## F. What to do with all of it

Each row names the control that already exists in this workspace, so the finding is testable instead of remembered.
A control that does not exist is marked `proposed` with its owner.

| finding | action | control and its exit code |
|---|---|---|
| Competing content costs 9×–110× more than length (2611.04169) | one claim per row, no rival value inside an `attempt`; conflicting numbers are split into separate rows | `eval.py --rows` refuses a row without `attempt=` and `defeat=`; `hedge_lint.py` exits 0 on assertion-only notes |
| Non-evidential context degrades accuracy (2611.07778) | a file outside `IN-SCOPE.txt` is context, never a finding surface | `scope_check.py --scope IN-SCOPE-PROGRAM.txt`; rule 10 |
| 24.4% function / 18.3% statement / 15.7% class (2610.25705) | a row names `file:line` at the statement, not the function | thin `analysed` rows fail the gate; `line_attention.py` lists rows with no scenario |
| Harness decides detection accuracy (2610.40721) | the round's harness is a file set (`sight_pack`, `fixture_scaffold`, `run_check`), chosen before reading | `run_check` names each missing artifact; `blind_guard` refuses a run without a map |
| Multi-agent adds -0.042 accuracy at matched compute (2611.17610) | agents are used for disjoint coverage lanes, not for voting on a verdict | `lane_plan` refuses two lanes sharing a file; the generator never judges itself (rule 5) |
| A fixed-context judge cannot see what the log omits (2611.18067) | every runtime claim carries the executed command and raw log path | `poc_review.execution.command` must carry `-vvvv`; `poc_lint --output` reads the trace |
| Verifier leniency after an audit→repair episode (2608.16003) | verify in a fresh context, with the claim's negative control | rule 5 generator/verifier split; `run_check` requires a control in `output.txt` |
| Sycophancy is in place after SFT (2611.10045) | never accept an operator sentence as fact; classify it first | `nod_lint.py` refuses agreement without `check:`/`result:`; rule 13 |
| Needed context resident but unretrievable at long distance (2611.10240) | the deciding `file:line` sits in the same row as the claim, not a distant section | row schema: `surface` and `defeat_or_guard` in one line |
| Local success is not a reusable lesson (2611.14326) | a lesson enters `config/triage-lessons.tsv` only with mechanism, permissioned step and intent, and a source line | `triage_ingest.py check`; rule 24 |
| Prompt distribution is endogenous (2611.17239) | a directive is normalised into clauses before it becomes a task | `directive_normalize.py --text "<sentence>"` |
| 99.1% verifier acceptance against 1.9% spec-bound certificates (2611.05590) | a green pipeline is not the harm; the failing assertion must be the claimed value movement | PoC rules: "the failing assertion is the claimed harm, not setup or a mock"; `run_check` names the missing control |
| A benchmark score is a property of the verifier too (2611.15433) | the exact command and the raw log are part of the evidence, not a reference to it | `poc_review.execution.command` carries `-vvvv`; `poc_review.execution.log_ref` points at the raw log |
| Claude Code, Codex and a reference harness break through their own sub-agents (2611.17520) | a sub-agent's report is a draft; the Lead re-runs the verifier on the artifact | rule 5 generator/verifier split; `run_check` reads the run directory, not the message |
| Frontier coding agents scored on 100 expert tasks with inert and adversarial control patches (2611.13246) | every fixture carries a control that must fail to reproduce the harm | `fixture_scaffold` writes the parallelism; `poc_lint --output` reads the trace |
| Attacker-designed completion prompts extend agent execution (2611.14808) | agent loops run under an explicit stop and budget | `loop_next.py` writes `.state/loop.stop` after three identical rounds; `stop_ledger.py` records every stop with a reason |
| Checkable constraints as reward invite hacking (2610.28819) | a gate that passes is a filter result, never a finding | `severity_guard` refuses a claim without asset, actor, path and control |
| Reward hacking follows accumulating failure (2611.14996) | a failing gate is repaired in code and re-run, never narrated | rule 14: `stop: <gate> exit=<code>`; `rule_run` quotes the exit code |

Decisions this note does not take: changing any rule in `AGENTS.md`, adding a new gate, or altering `config/defi-mechanisms.tsv`.
Those are operator decisions; the rows above only name where each finding already lands.

## G. What this session actually did, as the local receipt

The audit ran as a file-driven system, not as read-then-guess. Every step left an artifact:

1. Type and map before any hypothesis: `TARGET-TYPE.md`, `IN-SCOPE-MAP.tsv`, `ROLE-MAP.tsv` (every function
   classified privileged or unprivileged), `LANE-PLAN.tsv` (disjoint file lanes). This is the AutoCodeRover
   lesson applied: the program structure, not the file list, is the unit.
2. Rows, not prose: each mechanism became rows with `attempt=`, `defeat_or_guard=`, `claim=`. A `converted` row
   needs an executed test and a trace; a `refuted` row needs the state that was built and the `file:line` that
   defeated it; an `analysed` row needs actor, path, guard and why.
3. Execution over reading: 44 Foundry tests written this lane (5 M17, 3 M15, 5 M16, 4 M14, 4 M13, 5 M20, 4 M11,
   6 M08, 3 M24, 5 M26), all passing, every run at `-vvvv`, traces kept under `/tmp/opencode/r39/`.
4. Numbers that reading alone did not produce: M17 captures 999 of 1000 input units while the receiver withdraws
   1; M15 accepts `outAmountMinimum = 0` and then reverts at `RelayHub.sol:518` until the out token's ERC20View
   exists; M08's fee floor pays 0 against 1e11 units due in an 18-decimal leg and 0 against 99.99 USD due on a
   9,999 USD order in a coarse fee currency.
5. Filtering after the build: the Lead re-ruled rows on grounds the tests could not see — M13 `converted` →
   `analysed` because the refund exists off chain in the oracle v3 `EXPIRED` attestation; M08 `converted` →
   `analysed` because the trigger is a configuration; M14 dedups to R35-03. The rows survive, the claims do not.

## H. Limits

- `unknown: how many production prompts cross the length at which degradation starts for the deployed model;
  settles with a per-model length sweep on the same task, held-out prompts`.
- OpenAI article bodies returned HTTP 403; the three OpenAI rows above quote their RSS summaries, not the article
  bodies.
- The arXiv id used for RepoQA returned an unrelated paper (vision-based RL), so no repo-level long-context claim
  is made here. `unknown: RepoQA's results on repository-level code understanding; settles by locating the paper
  through the arXiv search API rather than a remembered id`.
- The attention mechanism in 2611.04169 and 2611.07778 is measured on 0.5B–3B open models. Frontier measurements
  in this note cover capability and verification (SCONE-bench, SecPRBench, ExpertCrowd-SWE, 2611.05590), not that
  mechanism. `unknown: whether the attention-mass explanation holds on Claude, GPT-class and DeepSeek models at
  context lengths used in production; settles with a per-model retrieval sweep that reports attention mass on the
  evidence, not only end-task accuracy`.
