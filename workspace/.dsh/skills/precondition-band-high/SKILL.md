---
name: precondition-band-high
description: "Use whenever a loss or freeze has ANY precondition - a role, a registration, a delay, a whitelisted counterparty, a config state. A precondition is a BAND, not a refusal: the venue's own matrix prices loss-with-preconditions at High (up to USD 12k Probable) and Critical runs to USD 50k. Triggers: role-gated, whitelisted, registered, resolver, relayer, delay, timelock wait, preconditions, authorized caller, privileged trigger."
language: any
area: any
status: proven
sources: ["the escrow rescue finding (executed harm+control 2/2, severity_guard HIGH-ALLOW, USD 12k Probable tier per the program matrix)", "HackenProof OPENEDCA-98 (High paid, quota-holder trigger - a preconditioned actor)", "the venue matrix config/program-terms/1inch.json (High = loss of funds WITH preconditions)"]
---

# The precondition band — role-gated and preconditioned losses that pay High, not refusals

## When this fires

A harm needs something to be true first: a role, a registration, a delay, a whitelisted
counterparty, a config state. The default reflex is to refuse it as "not permissionless" - that
reflex DROPS findings the venue pays for. The venue's own matrix (1inch program):
Critical = loss of funds with NO preconditions, **High = loss of funds WITH preconditions, or a
lasting freeze**. Reward tiers: High Probable 12000 / Possible 6000 / Rare 2000; Critical runs
50000 / 20000 / 5000. A preconditioned loss is a PAID HIGH, not a dead row.

## Mechanism

The trigger taxonomy - three classes, and each maps to a band:

1. **Unprivileged trigger** (any address, free): loss or freeze -> **Critical** (the no-precondition band).
2. **Whitelisted adversary / onboarded counterparty** - an EXTERNAL participant the security model
   assumes hostile. Split by WHO can hold the role (the census measures this per deployment,
   executed, never from the word "whitelist"):
   - **2a. Economic-precondition, ANY user** (stake-gated: `balance*1e4 >= totalSupply*threshold`
     at CrosschainWhitelistRegistry:61-64; purchase-gated: a transferable access token at
     NativeOrderImpl:67-73): the barrier is capital, not identity - this is ANY USER, not "their
     team". Loss to a different party -> **High** at minimum, and the cost-to-trigger feeds the
     likelihood tier (Probable when cheap).
   - **2b. Identity-granted, TEAM-ONLY** (authority signature per grant: the solana
     `whitelist::register` behind `whitelist_state.authority == authority.key()`, executed
     `census_register` 2/2): the trigger is their own operator. User-money loss -> **High** with
     the role fact stated (the rescue finding); protocol-owned value -> refused (VR-18).
   The executed rescue finding sits at 2b: the hashlock exists to defend the maker from the taker;
   the taker bypassing it is protection-loss with preconditions (registration + delay).
3. **Trusted operator action** (owner/admin moving protocol-owned value): refused - the loss is
   operator-owned (VR-18). The line between 2 and 3: whose money moves. User money moved by an
   onboarded counterparty = class 2. Protocol-owned value moved by its operator = class 3.

## The three precondition subtypes (learned from a venue Informative closure, 2026-11-18)

BEFORE banding, ask one reachability question: CAN THE ATTACKER ARRANGE the precondition?
- **(a) Attacker-arrangeable or neutral-routine** (their own call, a scheduled public event they
  can front-run, ordinary user flow): the precondition is a BAND input - loss with preconditions =
  High. This is the case this skill was written for.
- **(b) Operator/sequencer-controlled** (the trusted party decides when the event happens and the
  production flow routes through them): the attacker CANNOT construct the ordering - the finding is
  a "constructed ordering" = the venue closes it Informative ("intended semantics"), and the PoC
  that bypasses the trusted party proves nothing about the production flow. Do not band this at all
  - write the row as the design's semantics and cite the design statement.
- **(c) Victim-controlled**: consent, not a finding.

The venue's own words that define (b): "the attached PoC drives the engine functions directly with
inputs chosen by the reporter, bypassing the [trusted party]... it shows reallocation under a
constructed ordering rather than theft or insolvency on the production transaction flow."

Two venue receipts for subtype (b) (both closed Informative, 2026-11-18): the tick-window report
("the programme treats this as the intended semantics of a tick-based funding model... the attached
PoC drives the engine functions directly... bypassing the sequencer") and the NLP-lock report
("NLP is not a tradable product by design... reaching the market sale path requires the sequencer
to match NLP orders... falls under sequencer-trust scope... the proof of concept calls updateBalance
directly as the offchain exchange"). In both, the code observation was CONFIRMED by the vendor and
closed as defense-in-depth. The signature of a doomed claim: the PoC calls the engine directly
instead of walking the production path - if the PoC cannot name the production route that avoids
the trusted party, the claim is subtype (b) before any band is discussed.

Third receipt (2026-11-18, ember rate-window): the venue ACCEPTED the structural-window
argument ("the stale rate is observable for the whole interval and a depositor does not need to
race any transaction"), OVERTURNED its own earlier front-running-based closure of a sibling
report (EMBEREVM-388), and accepted the sub-1% pair as the damping answer - then closed on the
by-design ground: "a property of pricing shares from an epoch-updated rate rather than a defect".
Lesson: the structural-window + sub-1% pair arguments WIN the reasoning and still lose the scope
when the design itself prices the behaviour. Record the design semantics and stop at the venue's
wording - the win is the overturned closure, not the payout. AND the venue leaked the next hunt:
the withdrawal-fee damper is NOT enabled on deployed vaults and "whether that fee can be evaded
when it is enabled is already tracked on its own submission" - the fee-evasion-when-enabled class
is a live direction (fee-window family).

AND run the by-design gate (reportability #3) against the target's OWN design statements - a
documented semantic ("a tick-based funding model assigns funding at tick time") is the intended
behaviour, and a duplicate of a previously reviewed submission pays zero however exact the PoC.

## Procedure

1. Name the precondition exactly (role? delay? registration? config?) and the venue row that
   prices it: "loss of funds with preconditions" = High.
2. Execute the harm + control pair at full wei regardless of the trigger class; the measurement
   does not change with the band.
3. Run severity_guard TWICE: first at CRITICAL; when it refuses naming preconditions, RE-BAND to
   HIGH (privilege_required=true, role_obtainable_permissionless=<the executed fact>) and re-run.
   A refusal is a routing event, never a verdict.
4. Check the venue's in-scope list (config/venue-in-scope-1inch.md): "unauthorized transaction"
   and "attacks on logic" are in-scope classes that preconditioned findings fit exactly.

## Detection in a new repo

grep the entry structs for role PDAs, onlyRole/authority constraints, whitelists, delays
(RESCUE_DELAY, TIMELOCK, INTERVAL) - then for EACH such entry ask: what user money moves through
it, and does the entry carry the same bounds as its neighbours (the rescue finding was the ONE
exit missing the mint constraint every sibling carried)?

## Proof

Executed runners in this workspace:

- `cargo test --test rescue_window -- --nocapture` (output.txt 2/2 beside the rescue report):
  the preconditioned taker moves 100000 of 100000 escrowed principal; the control returns it;
  severity_guard verdict HIGH - ALLOW.
- The venue's own paid receipt: OPENEDCA-98 (High, quota-holder trigger).

## Refusals

- Class 3 (operator moving protocol-owned value) is refused - name whose money moves before any conclusion is drawn.
- A precondition that the VICTIM themselves controls (they can exit at will) is consent, not class 2.
- Do not let the word "unprivileged" anchor the hunt: half the paid value sits in class 2.

## Sources

- The executed rescue finding (HIGH-ALLOW) + config/program-terms/1inch.json matrix + OPENEDCA-98.

## Invariants

See INVARIANTS.tsv.

## Directive

No menu, no permission loop, no deferral sentence. One action per reply, and the reply ends on
a tool call. A hard stop is not a choice: when a gate fails the next line is
`stop: <gate> exit=<code>` and the work is to repair the cause. Deleting that sentence is a
defect, not a clean-up.
