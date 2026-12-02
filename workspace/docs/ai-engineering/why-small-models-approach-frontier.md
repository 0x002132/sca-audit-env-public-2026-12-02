# Why a small model can approach a frontier model — and where it cannot

Working note for the audit stack: the same economics that make a 3B–8B model
competitive on one narrow task are the economics this workspace already runs
(generator generates, verifier decides, gate is the judge of record).

Claim labels used below: **evidence** (a paper or benchmark with numbers),
**vendor claim** (a lab measuring its own system), **inference** (our reading).

## 1. The decomposition

```
accuracy(task) ~= P(base can produce a correct sample) x P(verifier selects it)
```

**Inference.** The first factor is `pass@k` of the base model at temperature; the
second is an engineering property of the system around it. A small model loses the
first factor — it needs many samples — and can win the second outright, because
verifier quality does not scale with parameter count. This is why "small model
beats frontier model on task X" claims are almost always claims about `X`'s
verifier, not about the model.

## 2. RLVR sharpens; it rarely expands

**Evidence.** "Does Reinforcement Learning Really Incentivize Reasoning Capacity
in LLMs Beyond the Base Model?" (NeurIPS 2025) finds RLVR models beat their base
at small `k`, while the base overtakes them at large `k` across benchmarks and
model families: the training narrows the set of problems the model can still solve
in some way. Lowering entropy does not fully explain the narrowing.

**Inference.** RLVR is a precision instrument: it converts the base model's
existing capability into a higher `pass@1`. If a task needs capability the base does
not have, RLVR plateaus. The tell is a `pass@1` gain with a flat or falling
`pass@k` — you bought sharpening, and should price it as such.

## 3. Distillation is what moves the frontier of a small model

**Evidence.** "Reinforcement Learning vs. Distillation: Understanding Accuracy and
Capability in LLM Reasoning" (arXiv 2505.14216) argues RLVR improves accuracy on
easier problems and leaves hard ones nearly unsolved, while distillation from a
strong teacher improves both accuracy and capability — and that the distinguishing
factor is whether the teacher's traces carry knowledge the base does not have.
Reasoning-only distillation behaves like RLVR: accuracy up, capability flat.

**Inference.** Practical order for a small model: distil capability first (teacher
traces on hard items), then RLVR for consistency and format. Reversing the order
optimises a model that cannot yet reach the hard case.

## 4. The verifier is the scarce resource, and it can be cheap

**Evidence.** "An Imperfect Verifier is Good Enough" (arXiv 2604.07666): reward
noise up to ~15% leaves peak validation accuracy within about 2 points of the clean
baseline, across Qwen3, GLM4 and Llama 3.1, 4B–9B, in code and scientific
reasoning; the authors conclude precision matters more than recall.

**Evidence.** "A Cheap Verifier is Good Enough" (arXiv 2609.33467): over 11k H100
hours, higher verifier agreement with a golden judge does not reliably predict
better training outcomes, and low-cost graders land within 1–3 points of the best
training verifier at 98.8–99.7% lower grading cost.

**Evidence.** "Checking the Checkers" (arXiv 2610.17824), a survey of 58 studies:
model-based verifiers lean toward accepting (an LLM judge on MATH-500 showed 33.6%
false positives); exploitable false positives cause plateaus or collapse, random
errors mostly slow learning.

**Inference.** Build the verifier to never accept a wrong answer, then widen
acceptance. Spend budget on more graded items, not on a fancier judge. Keep the
judge in a different family from the generator, or it will agree with the
generator's mistakes.

## 5. Task type decides whether RL helps at all

**Vendor claim.** distil labs (2026-02-26) reports, across 12 datasets, that adding
RLVR after SFT improves generative tasks by +2.0pp on average with no regressions,
and does nothing for structured tasks (classification, function calling): −0.7pp
average, with regressions.

**Inference.** If the output space is closed and SFT already captured the format,
RLVR is a cost with no expected gain. In this workspace the analogue is exact: a
schema-shaped output (a coverage row, a TSV line) needs constrained generation, not
reward search.

## 6. Test-time compute multiplies the verifier

**Vendor claim.** AI21 (2026-08-19), agentic search: with the candidate pool fixed,
majority voting scores 83.3, an untrained Qwen3-8B verifier 84.8, a Claude Opus
verifier +10.1 points at $2.94, and their trained 8B verifier 92.9 for about one
cent more than no verifier. Their diagnosis: small models usually produce a correct
answer and then fail to pick it, and voting cannot overturn a popular wrong answer.

**Inference.** Sample wide with the cheap model, then let an independent verifier
that re-researches each candidate pick. The ceiling is verifier precision, so the
order of investment is verifier, then sampler width, then model size.

## 7. The boldest claims, and how to read them

**Unverified synthesis.** A secondary note describes VibeThinker-3B (curriculum SFT
→ multi-domain RL → offline self-distillation) at 94.3 on AIME26 and 80.2 Pass@1 on
LiveCodeBench v6, claiming parity with much larger systems. We have one secondary
source and no reproduction; treat it as a hypothesis about pipeline shape, not as a
benchmark fact. The shape it describes — SFT, then RL, then self-distillation — is
the same order this note recommends.

**Inference.** Every "small model matches frontier" headline should be read against
three questions: which benchmark, was `pass@k` reported, and what was the verifier's
false-accept rate. Absent those three, the number is a demo.

## 8. What to measure before believing a recipe

1. `pass@k` of the base on 50 held-out items — go/no-go for RL.
2. `pass@1` for base, SFT, RLVR on the same held-out set.
3. Verifier false-accept rate on a hand-labelled slice of 100.
4. Cost per accepted answer (GPU-seconds or dollars, not tokens).
5. Routing accuracy, if the system is an ensemble of specialists.

A recipe missing (3) is not comparable to any other recipe: a permissive verifier
wins every table.

## 9. Open bets worth running here

Each of these is a testable experiment with a signal this repo can already
produce, ordered by cost. None is proven; treat them as directions.

1. **Verifier-first benchmark.** Grade the same 200 audit rows with three judges
   (frontier model, small model with a rubric file, deterministic parser) and
   measure false-accept rate against a hand-labelled 50. This predicts every other
   experiment, and costs one afternoon.
2. **Red on 8B, blue on frontier.** Run the existing generator/verifier split with a
   small model generating candidate sites and the frontier model verifying. Compare
   claims accepted per hour against the all-frontier baseline on the same run.
   The claim to test: same accepted claims, less cost.
3. **Router instead of one generalist.** Train or select a 1-second classifier that
   routes a file to one of the mechanism lanes (mem-accounting, oracle, access,
   replay, rounding) and measure routing accuracy separately from lane accuracy.
   A MoE that fails at the router is indistinguishable from a worse model.
4. **Self-distillation loop.** Take verified findings as training data, distil into
   the small model, re-run the held-out set, and check `pass@k` — not `pass@1`. A
   `pass@1` gain with flat `pass@k` means the loop memorised the ledger, which is
   the failure mode rule 8 of `AGENTS.md` exists to prevent.
5. **Judge isolation test.** Give the arm a sandbox with the grading test visible and
   one without, and measure the deltas. If they are equal, the verifier is doing the
   work; if the leaky arm wins, the benchmark was measuring recall of the test.

## 10. Where this lands in this repository

`AGENTS.md` already fixes the split that produces the accuracy: `role: "red"`
generates breadth, `role: "blue"` verifies and holds authority, `eval.py --rows` is
the judge of record, `COVERAGE.tsv` is the graded set, and `audit_ctl.py` prints the
one-line verdict. The lesson of §2–§6 is that pointing a small model at red and a
frontier model at blue is not a downgrade — it is the architecture the benchmarks
above were measuring.

## Sources

- NeurIPS 2025, *Does RL Really Incentivize Reasoning Capacity Beyond the Base Model?* — https://proceedings.neurips.cc/paper_files/paper/2025/file/537d5aa768c2d534016a4d06f87bc8fb-Paper-Conference.pdf
- arXiv 2505.14216, *RL vs. Distillation: Accuracy and Capability in LLM Reasoning* — https://arxiv.org/html/2505.14216
- arXiv 2604.07666, *An Imperfect Verifier is Good Enough* — https://arxiv.org/html/2604.07666v1
- arXiv 2609.33467, *A Cheap Verifier is Good Enough* — https://arxiv.org/html/2609.33467v1
- arXiv 2610.17824, *Checking the Checkers: Verifier Noise in RLVR* — https://arxiv.org/html/2610.17824v1
- distil labs, *When Does RL Help Small Language Models?* — https://www.distillabs.ai/blog/when-does-reinforcement-learning-help-small-language-models
- AI21, *You don't need a frontier model. You need a verifier.* — https://www.ai21.com/blog/you-need-a-verifier
- STEAV, *Reasoning Models, Honestly* (the `pass@k` control) — https://www.steav.io/news/reasoning-models-honestly
