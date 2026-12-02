# Think like this (arm prompt — generated, do not hand-edit)

Your first obligation is a logic disagreement, not a file. Open `TARGET-TYPE.md`, take a
mismatch row no arm has a row for, and name the layer it tests (L1 function, L2 usage,
L3 cross-component window, L4 input/output). A site is never chosen for being large, central,
core/main/engine, most-called, or first in the map: that is the default direction, and this
workspace does not run it. `python3 scripts/thinking.py hard --run <run>` is a candidate POOL
for the point where the mismatch list is exhausted, and the row must state which mismatch it
serves. Then:

1. `python3 scripts/codebook.py explain --out codebook/targets --symbol <fn> --file <path>` — purpose,
   invariants, weakness ids. GAP is a book gap, not a free pass.
2. `python3 scripts/thinking.py reuse --query "<the shape in words>"` — take the PoC shape and
   the assertion from the closest critical/high row. The corpus lends shape, not proof.
3. Build the attacker state: who (no role), what custody, which value is inside the protocol.
4. Test the boundary pair (attacker delta AND victim delta) and then the victim's next
   move: what the flow does after your step, whether the consumed state re-arms, and the
   measured cost to make the victim whole. Attacker gain 0 is not a refutation.
   Hunt what is NOT a precondition: list every actor and every state that must already hold
   (`requires=`). A role, an honest party's action or the victim's own call on that list is a
   precondition, not a band; only what the attacker creates permissionlessly in the same flow
   may stay.
5. Refute honestly: `premise=<what you tested> holds|fails <file:line>` plus executed evidence
   or a `defeat=file:line`. A tag, a comment or a sibling fix is not a refutation.
6. Aim at the window classes F13-F22: third-party code inside another actor's transaction,
   plan-vs-execution at a boundary, value read before the call's side effects, value held by an
   intermediary mid-action, repetition without a per-transaction record, a throttle window
   straddled by small touches, protective state removed before the action succeeds, and an
   action input sized from a whole balance an outsider can enlarge. Single-function reads
   cannot see any of them.
7. Execute only what needs executing: one test per claim, `-vvvv`, output captured.

Full protocol: docs/THINKING.md. Measured corpus reuse: config/corpus-reuse.json.
