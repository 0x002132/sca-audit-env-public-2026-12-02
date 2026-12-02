# Who counts: role scope for this venue

Do not guess which actors are off-limits. The competition document names them, and the list is
short.

## The rule, verbatim

`PROMPT-cantina-competition.md` section 2, item 5:

> Centralization/trusted roles (vault owner, hook owner, approved operators/transformers).

That is the whole exclusion. "Out of scope" means unscored, not false: the behaviour can be real
and still not payable.

## What is NOT on the list

A **position owner** is any address holding the position NFT. The code says so:
`RevertHookAccess._validateCaller` accepts `ownerOf(tokenId) == msg.sender`, and nothing gates
who may own a position (the whitelists in `V4Vault.sol:145` and `:208` are for hooks and
transformers, not users). A finding whose actor is a position owner is therefore in scope.

The document's own banked set proves it: #01 (AUTO_RANGE limits overwritten) and #06 (maxRedeem
lockout) are MEDIUM and prize-relevant, and both are driven by a position owner.

## What actually decides validity

Not who acts. Who loses:

- a third party loses (lender, LP, the next user) -> in scope;
- the actor loses by their own documented flow, and the guarantee is broken -> in scope, but
  the severity doc puts "user errors" at informational;
- the loss needs the vault owner, the hook owner, or an approved transformer to act -> out of
  scope.

## Consequence for shard selection

Exclude **role-based** paths (a vault-owner action, a hook-owner action, a transformer-only
action). Do not exclude a path because the word "owner" appears: in this codebase that word
usually means "any user".

Legacy-configuration states (a retired hook still on the allowlist, retained collateral) are not
trusted-role paths: the trigger is permissionless and the harm lands on a third party. They are
in scope, and they need a differentiation paragraph against the accepted-risk boundary they sit
next to.
