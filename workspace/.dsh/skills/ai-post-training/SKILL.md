---
name: ai-post-training
description: Use when steering a model toward a behaviour on purpose — building a small or mid-size model that matches a frontier model on one narrow task. Covers the recipe (task contract, verifier, data, SFT, RLVR, distillation, eval gate), why verifier quality beats generator size, and which knob moves accuracy versus which only sharpens it. Triggers "post-training", "fine-tune a model", "distill", "RLVR", "small model as good as frontier", "make the model do X".
language: any
area: ai-engineering
status: recipe
sources: ["docs/ai-engineering/why-small-models-approach-frontier.md", "config/defi-mechanisms.tsv"]
---

# Post-training: steer a model toward one behaviour

The unit is not "train a better model". The unit is **one task contract plus one
verifier**. Everything else is data plumbing. A 3B model with a sharp verifier and
a tight task beats a frontier model with a loose prompt, because the verifier is
where the accuracy comes from.

## The formula

```
accuracy(task) ~= P(base can produce a correct sample) x P(verifier picks it)
                  ^ pass@k of the base            ^ the only part you can build
```

Two independent factors. `pass@k` is bought with base-model choice and decoding
breadth. `P(verifier picks it)` is bought with engineering, and it is cheap.
Improve the second first: it multiplies the first, costs no GPU, and is testable
before any training run.

Corollary that decides most projects: if `pass@k` of the base is near zero, no
verifier rescues the task. Measure `pass@k` on 50 held-out items before writing a
training script. That measurement is the go/no-go gate.

## Recipe, in order

1. **Task contract.** One sentence of input, one sentence of output, and a list of
   what counts as wrong. If the output cannot be checked mechanically, the task is
   not ready for RL — it is ready for prompting.
2. **Verifier.** Deterministic when possible (compile, run, assert, schema, unit
   test). Otherwise a rubric-scored judge with a fixed rubric file. Write the
   verifier before the dataset. A verifier you cannot run on a single example in
   under a second is a verifier you will not iterate on.
3. **Base choice.** Pick the base by `pass@k`, not by benchmark marketing. A base
   that can occasionally succeed has the capability; post-training elicits it. A
   base that never succeeds needs distillation from a teacher, not RL.
4. **Data.** 1k–10k curated items beat 100k scraped ones. Every item needs the
   verifier's verdict attached. Reject items the verifier cannot decide — an
   undecidable item teaches noise.
5. **SFT first.** Imitation of correct traces fixes format, tone and tool syntax.
   For structured output (classification, function calling, JSON), SFT is usually
   the whole answer.
6. **RLVR second, only for generative space.** Rule-verifiable reward when the
   output space is open (code, proofs, multi-step analysis). It raises pass@1 by
   sharpening what the base already can do; it rarely widens `pass@k`.
7. **Distillation when capability is missing.** Traces from a stronger model that
   contain *reasoning the base does not have* expand capability; traces that only
   restate easy answers raise accuracy and narrow breadth.
8. **Gate.** Hold out a set the training never saw, run it with the same verifier,
   and report `pass@1` and `pass@k` for base, SFT, and RLVR side by side. A gain
   in `pass@1` with flat `pass@k` is sharpening: useful, but price it as such.

## Steering: focusing the model on what you want

Behaviour is set by four levers, in decreasing strength:

| lever | effect | failure mode |
|---|---|---|
| verifier definition | what the model is allowed to be rewarded for | reward hacking: model satisfies the checker, not the intent |
| data distribution | what the model imitates and its priors | mode collapse to the training style |
| decoding / test-time policy | how much search per answer | cost, latency, false confidence |
| prompt | the cheapest lever, and the weakest | brittle, per-input fiddling |

When a model drifts, fix the verifier or the data. Prompt edits buy a week, not a
capability.

## Verifier engineering (the part that actually pays)

- **Precision over recall.** Noise up to ~15% in the reward degrades peak accuracy
  by about 2 points; exploitable false positives cause plateaus or collapse. A
  verifier that wrongly accepts is worse than one that wrongly rejects. Tune for
  "never accept a wrong answer", then widen acceptance.
- **Cheap is fine.** Low-cost graders track expensive ones within a few points on
  post-training outcomes; spend the budget on more graded items instead of a
  better grader.
- **Independent from the generator.** A verifier that shares the generator's blind
  spots agrees with its mistakes. Different model family, different prompt,
  different tool.
- **Re-research, not vote.** For search/analysis tasks, majority voting cannot
  overturn a popular wrong answer; an independent verifier that re-checks each
  candidate can, and a trained 8B verifier reaches near-frontier selection
  accuracy at negligible cost.
- **Log the refusal.** Every rejection is a training signal and a bug report about
  the task contract. Keep them.

## Test-time compute

Search beats a bigger model when the verifier is trustworthy: sample k, verify,
pick. The gain is bounded by verifier precision, so budget the verifier first and
the sampler second. With an untrusted verifier, more samples make the wrong answer
more confident.

## Small-model Mixture-of-Experts, and when not to

Routing several small specialists beats one generalist when the task decomposes
into lanes with a cheap, reliable router. In practice, "MoE" for a small model is
usually **an ensemble behind a classifier**, not a sparse architecture:

- router = the verifier or a 1-second classifier, not a learned gate with no labels;
- specialists trained per lane (per language, per file type, per mechanism);
- fallback lane always present, or the ensemble fails silently on unseen input;
- measure routing accuracy separately from lane accuracy — a good lane behind a
  bad router scores zero.

Train a genuinely sparse MoE only when you control pretraining. Post-training a
dense small model and routing at inference gets most of the benefit for a fraction
of the cost.

## Swarm and sub-agent chains

Same economics one level up: breadth from cheap parallel agents, authority from
one verifier that cannot be talked into agreement.

- **Generator/verifier split.** The producer never judges its own output.
- **Bounded fan-out.** Each worker gets one artifact and one exit condition; a
  worker with a vague brief returns prose, which is not a result.
- **Shared board with compare-and-set.** Two workers editing the same record is a
  lost update, not a merge.
- **Judge isolated from the arm.** If the worker can read the grading test, you are
  measuring recall of the test, not skill.
- **Termination rule.** Stop on a verifier verdict or a spent budget, never on a
  model saying it is done.

## Eval discipline

Report four numbers, always: `pass@1`, `pass@k`, verifier false-accept rate on a
hand-labelled slice, and cost per accepted answer. A recipe without the
false-accept rate cannot be compared to another recipe, because a permissive
verifier wins every table.

## Workspace mapping

This repo already runs the architecture: `role: "red"` generates breadth,
`role: "blue"` verifies and holds authority, `eval.py --rows` is the judge of
record, and `coverage.tsv` is the graded set. Point a small model at red and keep
the frontier model on blue; the split is where the accuracy comes from, not the
parameter count.

## Directive

No menu. No permission loop. No deferral sentence. One action per reply, and the
reply ends on a tool call. A hard stop is not a choice: when a gate fails, write
`stop: <gate> exit=<code>` and repair the cause.
