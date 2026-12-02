#!/usr/bin/env python3
"""Build per-finding report.json (flat AGENTS.md schema) and generate report.md
via scripts/report_generator.py, in the order AGENTS.md mandates:
  validate -> report.json -> report_generator -> verify-receipt.
"""
import json, os, subprocess, sys, re, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.basename(ROOT) != "SMART_CONTRACT_AUDIT":
    ROOT = "/root/SMART_CONTRACT_AUDIT"
BASE = os.path.join(ROOT, "audits", "ember-vaults-evm-2026")
REPO = os.path.join(ROOT, "audits", "ember-vaults-evm-2026", "repo")
GEN = os.path.join(ROOT, "scripts", "report_generator.py")
AB = os.path.join(ROOT, "scripts", "audit_brain.py")
OUT = os.path.join(BASE, "report-json")
AUDIT_RUN_ID = os.environ.get("AUDIT_RUN_ID")

TARGET = "Ember Protocol EVM — Ember-Vaults-EVM @ 102ed27 (AtomicLiquidity + EmberVault)"
T_PATH = "https://github.com/ember-protocol/Ember-Vaults-EVM/tree/102ed27"


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    return r


def main():
    if not AUDIT_RUN_ID:
        print("AUDIT_RUN_ID must reference a completed code-gated audit before report generation")
        sys.exit(2)
    # ---- Step 1: validate (AGENTS.md step 3, run first so the hash we embed is current)
    grounding = os.path.join(BASE, "reports", "grounding-report.json")
    evidence = os.path.join(BASE, "reports", "grounding-evidence.json")
    with open(evidence, encoding="utf-8") as evidence_file:
        if json.load(evidence_file).get("audit_run_id") != AUDIT_RUN_ID:
            print("grounding evidence audit_run_id must match AUDIT_RUN_ID")
            sys.exit(2)
    r = run(["python3", AB, "validate", "--report", grounding, "--evidence", evidence, "--target-root", REPO, "--audit-run", AUDIT_RUN_ID])
    txt = r.stdout[r.stdout.find("{"):]
    v = json.loads(txt)
    print("validate ->", v["verdict"], "| receipt:", v.get("receipt_hash"))
    if v["verdict"] != "PASS":
        print(v["errors"])
        sys.exit(1)
    rcpt_path = grounding.replace(".json", ".receipt.json")
    rcpt = json.load(open(rcpt_path))
    RECEIPT = rcpt["receipt_hash"]
    VALIDATED = rcpt["validated_at"]

    outputs = json.load(open(os.path.join(OUT, "_outputs.json")))
    os.makedirs(OUT, exist_ok=True)

    specs = build_specs(outputs, RECEIPT, VALIDATED)

    LIST_FIELDS = {"impacts", "poc_commands", "references",
                   "finding_ids", "check_ids", "target_refs"}
    for spec in specs:
        for k, v in list(spec.items()):
            # a parenthesised multi-line literal with a trailing comma is a 1-tuple
            if isinstance(v, (list, tuple)) and k not in LIST_FIELDS:
                spec[k] = "".join(v)

    for i, spec in enumerate(specs, 1):
        p = os.path.join(OUT, f"report-{i:02d}.json")
        json.dump(spec, open(p, "w"), indent=2, ensure_ascii=False)
        poc = os.path.join(BASE, "poc-submission", spec["_poc_file"])
        outp = os.path.join(OUT, f"output-{i:02d}.txt")
        open(outp, "w").write(spec["poc_output"])
        r = run(["python3", GEN, "--report", p, "--poc", poc, "--poc-output", outp, "--force"])
        print(r.stdout.strip())
        if r.returncode != 0:
            print(r.stdout, r.stderr)
            sys.exit(1)

    # ---- verify (read-only)
    r = run(["python3", AB, "verify-receipt", "--report", grounding])
    print(r.stdout[:400])


def build_specs(outputs, RECEIPT, VALIDATED):
    S = {}

    # ---------------- Finding 1: CRITICAL ----------------
    S["f1"] = {
        "_poc_file": "PoCEmberShareSwapFeeSocialization.t.sol",
        "title": "Cross-vault EmberShare swap books incoming shares at pre-fee gross and "
                 "deterministically charges the source vault's redemption fee, socializing "
                 "that fee onto AtomicLiquidity's pooled depositors",
        "severity": "CRITICAL",
        "category": "Accounting / Balance Tracking",
        "target": TARGET,
        "target_path": T_PATH,
        "impacts": [
            "Unbacked claims: AtomicLiquidity collateral falls below totalAssets() after every "
            "swap into a source vault that charges a redemption fee",
            "Direct value extraction: a fee-waived swapper receives the source vault's entire "
            "redemption fee out of pooled collateral",
            "Insolvency: repeated swaps drive backing below claims with no on-chain detection",
        ],
        "summary": "AtomicLiquidity.swapEmberShares books incoming EmberVault shares at their "
                   "pre-fee gross, pays the swapper out of pooled collateral immediately, and "
                   "later redeems those shares having guaranteed that the source charges its "
                   "full time-based redemption fee. Each swap therefore leaves pooled collateral "
                   "short by exactly (sourceFee - ALfee) while totalAssets() never moves. Any "
                   "unprivileged holder of a whitelisted EmberShare can repeat this once per "
                   "24-hour epoch.",
        "root_cause": (
            "```solidity\n"
            "// AtomicLiquidityLib.sol:473 — booked PRE-FEE: the source's convertToAssets is\n"
            "// pure shares*1e18/rate (EmberVault.sol:1513-1531), no fee term\n"
            "uint256 grossAmount = IERC4626(a.share).convertToAssets(a.shareAmount);\n\n"
            "// AtomicLiquidityLib.sol:522,540-543 — paid out of pooled collateral now\n"
            "netAmount = grossAmount - feeAmount - holdbackAmount;\n"
            "_ensureLiquidity(a.collateralToken, a.strategy, netAmount);\n"
            "IERC20(a.collateralToken).safeTransfer(a.receiver, netAmount);\n\n"
            "// AtomicLiquidityLib.sol:953 — AL redeems with AL as owner; AL never deposits\n"
            "IEmberVaultRedeemable(share).redeemShares(amount, address(this));\n\n"
            "// EmberVaultValidator.sol:228-243 — lastDeposit is permanently 0 for AL\n"
            "uint256 lastDeposit = _lastDepositTimestamp[vault][owner_];\n"
            "if (lastDeposit == 0 || currentTime < lastDeposit ||\n"
            "    fee.timeBasedFeeThreshold > currentTime - lastDeposit) {\n"
            "  timeBasedFeeCharged = FixedPointMath.mul(withdrawAmount, tbFeePercent);\n"
            "}\n"
            "```\n\n"
            "Two independent halves combine. (a) `grossAmount` at `AtomicLiquidityLib.sol:473` is "
            "pre-fee because the source's `convertToAssets` (`EmberVault.sol:1513-1531`) is pure rate "
            "math; the source's withdrawal fee is applied only later, inside `_processRequest` "
            "(`EmberVault.sol:2064`, deducted at `:2130-2133` before the transfer to "
            "`request.receiver`, which is AL). So AL's `feeAmount`/`holdbackAmount` are AL's own "
            "charges — the source's fee appears nowhere in the arithmetic. (b) `redeemShares` is the "
            "only call AL ever makes into a source vault and AL has no function that deposits into "
            "one (its sole `.deposit(` targets its collateral *strategy*, `AtomicLiquidity.sol:1317`), "
            "so `_lastDepositTimestamp[source][AL]` is permanently 0 and the validator's anti-bypass "
            "short-circuit charges the full time-based fee on every AL redemption forever. "
            "The validator's own comment at `EmberVaultValidator.sol:148-153` instructs operators to "
            "manually fee-exempt custodial-flow recipients \"or they will trip the no-recorded-deposit "
            "-> fee fires branch\" — AL is exactly such an integrator and is not exempted by default. "
            "(c) `totalAssets()` (`AtomicLiquidity.sol:1893-1900`) is `convertToAssets(totalShares)` "
            "and a swap never changes `totalShares`, so the claim is blind to the payout. Net per swap "
            "= `ALfee - sourceFee`, taken from the collateral backing other users' `totalShares`.",
        ),
        "vulnerability_details": (
            "**Trigger / path / role.** Any ordinary account (no privilege) holding a whitelisted "
            "EmberShare with `shareAmount >= sourceVault.minWithdrawableShares` (deploy default "
            "`1e6`, `scripts/deploy/ember-vault.ts:116`):\n\n"
            "1. `swapper.swapEmberShares(source, amount, swapper, 0)` (`AtomicLiquidity.sol:1537`) → "
            "`AtomicLiquidityLib.swapEmberShares`: books `gross` (`:473`), computes `net` (`:522`), "
            "transfers `net` from pooled collateral (`:540-543`).\n"
            "2. Operator `redeemCollectedEmberShares(source, amount)` (`AtomicLiquidity.sol:1712`) → "
            "`AtomicLiquidityLib.redeemCollectedEmberShares` → `source.redeemShares(amount, AL)` "
            "(`:953`), which queues a withdrawal request owned by AL.\n"
            "3. Source operator `processWithdrawalRequests(1)` → `_processRequest` "
            "(`EmberVault.sol:2064`) charges the time-based fee and delivers `gross - sourceFee` to AL.\n"
            "4. AL's `totalAssets()` is unchanged, so the shortfall is invisible until a depositor "
            "exits.\n\n"
            "**Configuration preconditions (stated plainly, not hidden).** `_withdrawalFees[vault]` "
            "defaults to zero, so a source vault with no configured withdrawal fee yields a zero "
            "shortfall. The loss requires the source to have `timeBasedFeePercentage` and/or "
            "`permanentFeePercentage` set (`EmberVaultValidator.sol:221-243`; both supported and "
            "capped by `EmberProtocolConfig.sol:515-519`) and AL not to be manually fee-exempt on it. "
            "The permanent fee fires regardless of timestamps and so does not depend on the "
            "`lastDeposit == 0` branch at all; the time-based fee is what makes the loss automatic and "
            "unavoidable. The documented mitigation `setVaultFeeExemptionList` "
            "(`EmberProtocolConfig.sol:489` → `EmberVaultValidator.sol:277-284`, vault operator only) "
            "is never invoked in AL's whitelist flow and is neither automatic on whitelisting nor "
            "retroactive.\n\n"
            "**Bounding, not refuting.** `AtomicLiquidityLib.sol:1266-1284` caps swaps into one "
            "whitelisted share at `maxCapacityPercentage × sourceTVL` per 24h epoch. The deploy scripts "
            "use `1e18` (100%), so an actor holding a source vault's shares can move that vault's "
            "entire TVL each epoch indefinitely. `solvencyMargin()` does net `accrued` out of claims "
            "(`AtomicLiquidityLib.sol:1119-1131`) but is documented *\"purely informational — there is "
            "NO on-chain enforcement\"* (`AtomicLiquidity.sol:1955-1957`), so even the calculation that "
            "does the netting cannot stop anything.",
        ),
        "impact_details": (
            "Measured control-vs-exploit (Foundry, source time-based fee 2% vs 0%, AL swap fee 0.5%, "
            "holdback 0, AL deposit 1,000,000, swapper swaps 100,000 shares):\n\n"
            "| scenario | AL backing | AL totalAssets() | shortfall | swapper received |\n"
            "|---|---|---|---|---|\n"
            "| CONTROL — source fee 0% | 1,000,500 | 1,000,000 | 0 (surplus 500 = AL's own fee) | 99,500 |\n"
            "| EXPLOIT — source fee 2% | 998,500 | 1,000,000 | **1,500** | 99,500 (vs 98,000 self-redeem) |\n"
            "| EXPLOIT — fee-waived swapper | 998,000 | 1,000,000 | **2,000** | 100,000 (full source fee) |\n"
            "| REPEAT ×3 (3 epochs) | 998,500 → 997,000 → 995,500 | 1,000,000 (pinned) | 1,500 → 3,000 → 4,500 | linear |\n"
            "| FIX — AL fee-exempt on source | 1,000,500 | 1,000,000 | 0 | 99,500 |\n\n"
            "The shortfall is exactly `sourceFee - ALfee`: 2,000 - 500 = 1,500 in the exploit case and "
            "2,000 - 0 = 2,000 for a fee-waived swapper. The swapper nets 99,500 where self-redeeming "
            "on the source would have netted 98,000 — 1,500 extracted from the pool. Fee-exempting AL "
            "on the source restores full backing, proving the fee, not the conversion, is the defect. "
            "Every ordinary AL depositor ends up holding a claim the vault cannot honour, and because "
            "`totalAssets()` never moves the shortfall is only discovered at exit.",
        ),
        "poc_commands": [
            "cd audits/ember-vaults-evm-2026/repo",
            "FOUNDRY_PROFILE=default forge test --match-path \"test/foundry/PoCEmberShareSwapFeeSocialization.t.sol\" -vvvv",
        ],
        "poc_output": outputs["PoCEmberShareSwapFeeSocialization"],
        "mitigation": (
            "```solidity\n"
            "// 1. Book incoming shares at post-fee value instead of a bare convertToAssets\n"
            "//    grossAmount = previewRedeemFor(a.share, a.shareAmount);   // fee-inclusive\n\n"
            "// 2. Make the exemption structural: refuse to whitelist a share unless the source\n"
            "//    has AL fee-exempt, rather than leaving it a manual off-chain step\n"
            "if (IEmberVaultValidator(IEmberVault(a.share).vaultValidator())\n"
            "        .feeExempt(a.share, address(this)) == false)\n"
            "    revert EmberShareNotFeeExempt();\n\n"
            "// 3. Reserve the source fee at swap time so totalAssets() cannot overstate\n"
            "//    platformFee.reservedForSourceFees += sourceFeeEstimate;\n\n"
            "// 4. Guard finalisation: refuse to complete a swap the source has already shorted\n"
            "uint256 received = collateralAfter - collateralBefore;\n"
            "if (received < expectedGross) revert SourceFeeShortfall();\n"
            "```\n\n"
            "Prefer (2) over relying on operators to remember `setVaultFeeExemptionList`: it converts "
            "the documented off-chain coordination step into a structural precondition of whitelisting. "
            "(3) or (4) additionally make the loss visible instead of silently absorbed by depositors.",
        ),
        "references": [
            "audits/ember-vaults-evm-2026/repo/contracts/libraries/AtomicLiquidityLib.sol:473",
            "audits/ember-vaults-evm-2026/repo/contracts/libraries/AtomicLiquidityLib.sol:522",
            "audits/ember-vaults-evm-2026/repo/contracts/libraries/AtomicLiquidityLib.sol:541",
            "audits/ember-vaults-evm-2026/repo/contracts/libraries/AtomicLiquidityLib.sol:953",
            "audits/ember-vaults-evm-2026/repo/contracts/libraries/AtomicLiquidityLib.sol:1276",
            "audits/ember-vaults-evm-2026/repo/contracts/AtomicLiquidity.sol:1893",
            "audits/ember-vaults-evm-2026/repo/contracts/AtomicLiquidity.sol:1963",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVaultValidator.sol:148",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVaultValidator.sol:228",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVault.sol:2064",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberProtocolConfig.sol:489",
        ],
        "finding_ids": [275, 280, 284, 272, 973],
        "check_ids": [396, 455, 145, 146, 369],
        "target_refs": [
            "repo/contracts/libraries/AtomicLiquidityLib.sol:473",
            "repo/contracts/libraries/AtomicLiquidityLib.sol:522",
            "repo/contracts/libraries/AtomicLiquidityLib.sol:541",
            "repo/contracts/libraries/AtomicLiquidityLib.sol:953",
            "repo/contracts/libraries/AtomicLiquidityLib.sol:1276",
            "repo/contracts/AtomicLiquidity.sol:1893",
            "repo/contracts/EmberVaultValidator.sol:228",
            "repo/contracts/EmberVaultValidator.sol:238",
            "repo/contracts/EmberProtocolConfig.sol:489",
        ],
        "receipt_hash": RECEIPT,
        "validated_at": VALIDATED,
    }

    # ---------------- Finding 2: HIGH ----------------
    S["f2"] = {
        "_poc_file": "PoCWithdrawalQueueFreeze.t.sol",
        "title": "Unbounded per-owner O(n) scan in the withdrawal queue lets any depositor "
                 "permanently and permissionlessly freeze every exit in the vault",
        "severity": "HIGH",
        "category": "DoS with Block Gas Limit",
        "target": TARGET,
        "target_path": T_PATH,
        "impacts": [
            "Permanent freeze of every withdrawal request behind the head — the queue is the "
            "only exit path on these vaults",
            "Permissionless trigger: any depositor with no privilege can cause it",
            "Operator absorbs O(n^2) gas while the requester pays flat O(1) per request",
        ],
        "summary": "Settling one withdrawal request costs a linear scan of the requesting owner's "
                   "entire pending-request array, which is unbounded because nothing limits how "
                   "many requests one address may have in flight. The queue settles strictly FIFO "
                   "with no skip path, so once the scan for one request exceeds the block gas "
                   "limit that request and every request behind it can never be mined. "
                   "`withdraw()` and `redeem()` are disabled on these vaults, so this is a total "
                   "loss of access to funds for every depositor queued behind the head.",
        "root_cause": (
            "```solidity\n"
            "// WithdrawalQueueLib.sol:107-132 — unbounded array, scanned linearly,\n"
            "// removed by swap-and-pop taken from the FRONT\n"
            "uint256[] storage pendingSeqNums = accountState.pendingWithdrawalRequestSequenceNumbers;\n"
            "uint256 pendingLength = pendingSeqNums.length;\n"
            "for (uint256 i; i < pendingLength; ) {\n"
            "  if (pendingSeqNums[i] == reqSeqNum) { seqNumIndex = i; found = true; break; }\n"
            "  unchecked { ++i; }\n"
            "}\n"
            "if (seqNumIndex != lastIndex) {\n"
            "  pendingSeqNums[seqNumIndex] = pendingSeqNums[lastIndex];\n"
            "}\n"
            "pendingSeqNums.pop();\n\n"
            "// EmberVault.sol:1367 — strict FIFO, no skip; start index only advances\n"
            "// by actually processing, and _processRequest reverts the WHOLE batch\n"
            "uint256 startIndex = withdrawalQueueStartIndex;\n"
            "```\n\n"
            "Because removal swaps the last element into the freed slot, the k-th request settled for "
            "an owner with n requests sits at array position **k-1** while k <= n/2, so it costs **k "
            "cold SLOADs** and peaks at n/2. `_processRequest` (`EmberVault.sol:2064`) reverts the "
            "entire `processWithdrawalRequests` call if any request cannot be settled, so "
            "`withdrawalQueueStartIndex` can never advance past an unprocessable head, and there is no "
            "skip, peek, or priority escape hatch in `EmberVault`, `EmberProtocolConfig`, or the "
            "guardian pause path. There is also no per-address cap on concurrent pending requests and "
            "no cooldown that would bound the array.",
        ),
        "vulnerability_details": (
            "**Trigger / path / role.** Any ordinary depositor (no privilege): deposit, "
            "`vault.approve(vault, max)` (`EmberVault.sol:1196-1197`), then N × "
            "`vault.redeemShares(minWithdrawableShares, self)` (deploy default `1e6`, "
            "`scripts/deploy/ember-vault.ts:116`). The operator then calls `processWithdrawalRequests(1)` "
            "repeatedly until the settlement gas exceeds the block gas limit. The requests need only be "
            "queued; the operator cannot refuse them without refusing to process the vault.\n\n"
            "**Measurement method (important).** Foundry executes a whole test as a single transaction, "
            "so storage slots stay warm across calls and an un-cooled measurement understates the cost "
            "by roughly 20× (warm SLOAD 100 gas vs cold 2,100). Every number below calls `vm.cool()` on "
            "the vault before each measurement, reproducing per-transaction cold pricing — what a real "
            "chain pays, each settlement being its own transaction.\n\n"
            "**Measured cold cost, n = 400 requests from one owner:**\n\n"
            "| k | 25 | 50 | 100 | 150 | 200 (= n/2, peak) |\n"
            "|---|---|---|---|---|---|\n"
            "| cold gas | 202,806 | 262,706 | 382,506 | 502,306 | 622,106 |\n\n"
            "Marginal slope **2,396 gas per queue position** — exactly one cold SLOAD (2,100) plus loop "
            "overhead, confirming one storage slot read per array position. Peak occurs at k = n/2 as "
            "predicted by the front-swap removal. Extrapolating the fitted line "
            "(`gas ≈ 145,302 + 2,396 × (k-1)`): **24,920 requests** from one owner push a single "
            "settlement past the 30,000,000 Ethereum mainnet block gas limit.\n\n"
            "**Cost asymmetry.** Requester: 293,247 gas for the first request (incl. one-time "
            "zero→nonzero SSTOREs) and 224,988 at the 300th — flat, so **O(n)** total (~5.6 Ggas for "
            "24,920 requests). Operator: grows linearly with queue position, **O(n²)** total (~374 Ggas "
            "over the whole queue). Capital: 24,920 × 1e6 ≈ 24,920 collateral units. At 1 gwei on "
            "Ethereum mainnet the gas cost is ≈ 5.6 ETH; on the Base / Pharos deployments the same code "
            "ships to, gas is orders of magnitude cheaper.\n\n"
            "**Cancellation does not rescue the queue.** `cancelPendingWithdrawalRequest` only appends "
            "to the owner's cancel list; shares are returned only when the operator settles that same "
            "request — the call that has become unaffordable. Measured: settling a CANCELLED head costs "
            "**157,771** gas vs **145,457** for an uncancelled one, because `_processRequest` "
            "additionally walks the cancel list — cancelling makes the wedge strictly worse.\n\n"
            "**Mechanism proof.** With the head at queue position 191 (600,549 cold gas), an operator "
            "call capped below the cost of the next position reverts and leaves "
            "`getPendingWithdrawalsLength()` unchanged at **210**: the head cannot advance and every "
            "request behind it stays frozen, including an ordinary depositor queued last who receives "
            "zero collateral while their shares remain escrowed with no reachable exit.",
        ),
        "impact_details": (
            "**Total, permanent, permissionless loss of access to funds.** `withdraw()` and `redeem()` "
            "are disabled on these vaults in favour of the queue, so freezing it removes the only exit. "
            "Blast radius is every depositor behind the head, including ones who never interacted with "
            "the triggering account — measured: the victim's 1,000,000-claim depositor received 0 "
            "collateral while `getPendingWithdrawalsLength()` stayed at 210.\n\n"
            "**No on-chain remedy.** Cancellation does not help and makes it worse (157,771 vs 145,457 "
            "gas); the operator cannot skip; the guardian can only pause. The sole recovery path is a "
            "full UUPS implementation upgrade by the owner.\n\n"
            "**Reachability is bounded by the block gas limit, not by an extreme scenario.** The "
            "operator must process requests in FIFO order from `withdrawalQueueStartIndex`, so the "
            "un-affordable request sits directly in front of every legitimate withdrawal; there is no "
            "configuration under which the queue can be drained past it.\n\n"
            "Scale: at the deployed `minWithdrawableShares` of 1e6, 24,920 requests require only "
            "≈ 24,920 collateral units of capital — trivial against the deployed TVLs (up to "
            "10,000,000 USDC on `emberUdl`).",
        ),
        "poc_commands": [
            "cd audits/ember-vaults-evm-2026/repo",
            "FOUNDRY_PROFILE=default forge test --match-path \"test/foundry/PoCWithdrawalQueueFreeze.t.sol\" -vvvv",
            "FOUNDRY_PROFILE=default forge test --match-path \"test/foundry/PoCQueueDiag.t.sol\" -vvvv",
        ],
        "poc_output": outputs["PoCWithdrawalQueueFreeze"],
        "mitigation": (
            "```solidity\n"
            "// 1. Bound the per-owner array so the worst-case scan is a single-digit-kiloga cost\n"
            "uint256 constant MAX_PENDING_PER_OWNER = 512;\n"
            "if (accountState.pendingWithdrawalRequestSequenceNumbers.length >= MAX_PENDING_PER_OWNER)\n"
            "    revert TooManyPendingRequests();\n\n"
            "// 2. Replace the linear scan with O(1) lookup (removes the quadratic operator cost too)\n"
            "mapping(uint256 => uint256) seqNumToIndex;\n"
            "// seqNumToIndex[reqSeqNum] -> array position, maintained on push and swap-and-pop\n\n"
            "// 3. Add a skip path so one unprocessable head cannot wedge the vault\n"
            "//    (re-queue to tail, or return the escrowed shares to the owner)\n"
            "```\n\n"
            "(1) is the minimal fix and caps the freeze out of existence. (2) also removes the O(n^2) "
            "operator cost that makes the queue expensive to run honestly. (3) removes the single point "
            "of failure entirely — the recommended remediation in the closest prior art.",
        ),
        "references": [
            "audits/ember-vaults-evm-2026/repo/contracts/libraries/WithdrawalQueueLib.sol:107",
            "audits/ember-vaults-evm-2026/repo/contracts/libraries/WithdrawalQueueLib.sol:113",
            "audits/ember-vaults-evm-2026/repo/contracts/libraries/WithdrawalQueueLib.sol:126",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVault.sol:1345",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVault.sol:1367",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVault.sol:1411",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVault.sol:1987",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVault.sol:2064",
            "audits/ember-vaults-evm-2026/poc/PoCQueueDiag.t.sol",
        ],
        "finding_ids": [141, 44, 145, 260, 5],
        "check_ids": [10, 6, 8, 9],
        "target_refs": [
            "repo/contracts/libraries/WithdrawalQueueLib.sol:107",
            "repo/contracts/libraries/WithdrawalQueueLib.sol:113",
            "repo/contracts/libraries/WithdrawalQueueLib.sol:126",
            "repo/contracts/EmberVault.sol:1345",
            "repo/contracts/EmberVault.sol:1367",
            "repo/contracts/EmberVault.sol:1411",
            "repo/contracts/EmberVault.sol:1987",
            "repo/contracts/EmberVault.sol:2064",
        ],
        "receipt_hash": RECEIPT,
        "validated_at": VALIDATED,
    }

    # ---------------- Finding 3: HIGH ----------------
    S["f3"] = {
        "_poc_file": "PoCPlatformFeeAccounting.t.sol",
        "title": "collectPlatformFee has no solvency floor and pays the platform out of "
                 "depositors' principal, leaving totalAssets() unbacked and wedging the "
                 "withdrawal queue",
        "severity": "HIGH",
        "category": "Accounting / Balance Tracking",
        "target": TARGET,
        "target_path": T_PATH,
        "impacts": [
            "Unbacked claims: totalAssets() stays pinned at the pre-fee value while real collateral "
            "is paid to the fee recipient",
            "Withdrawal queue wedges with InsufficientBalance once backing falls below a queued request",
            "Depositors pay: the rate-manager reconciliation charges their principal (measured -100,000)",
        ],
        "summary": "EmberVault.collectPlatformFee transfers platformFee.accrued to the fee recipient "
                   "with no check that the vault can still honour its own claims — no solvency floor, "
                   "no loss parameter, no liquidity pull. Meanwhile totalAssets() is "
                   "convertToAssets(totalSupply()) and does not net out accrued, so the vault keeps "
                   "reporting a claim it has already partly paid away. Three years of fee collection "
                   "leave backing at 700,000 against an unchanged 1,000,000 claim, and the divergence "
                   "only becomes visible when a depositor exits, at which point "
                   "processWithdrawalRequests reverts InsufficientBalance and wedges the queue.",
        "root_cause": (
            "```solidity\n"
            "// EmberVault.sol:937 — no solvency floor, no loss parameter\n"
            "function collectPlatformFee() external nonReentrant onlyOperator returns (uint256 amount) {\n"
            "  // transfers platformFee.accrued to the fee recipient; its only check is the\n"
            "  // vault's own token balance (EmberVault.sol:953-955)\n"
            "}\n\n"
            "// EmberVault.sol:1474 — accrued is NOT netted out of the claim\n"
            "function totalAssets() public view virtual override returns (uint256) {\n"
            "  return convertToAssets(totalSupply());\n"
            "}\n"
            "```\n\n"
            "The codebase makes three different choices about whether `platformFee.accrued` is a "
            "liability. `EmberVault.totalAssets()` (`:1474`) **ignores** it. "
            "`EmberVault._chargeAccruedPlatformFees()` (`:1749-1813`) **nets it out** "
            "(`tvlForFeeCalc = tvl - accrued`). `AtomicLiquidity.solvencyMargin()` "
            "(`AtomicLiquidityLib.sol:1119-1131`) treats it as **a liability** "
            "(`claims = totalAssets + accrued`). EmberVault never computes a solvency margin at all.\n\n"
            "The documented reconciliation path — accrued fees as a junior claim against future yield, "
            "reconciled by `collectPlatformFee(loss)` — exists **only in AtomicLiquidity** "
            "(`AtomicLiquidity.sol:1248-1299`), where a `loss` parameter drives reconciliation and "
            "`solvencyMargin()` enforces it. `EmberVault.collectPlatformFee()` and "
            "`EmberETHVault.collectPlatformFee()` take no `loss`, never pull strategy liquidity, and "
            "never reconcile. This is not the README's documented \"totalAssets may differ from real "
            "balance due to operator sub-account withdrawals\" — that note describes a transient "
            "divergence from funds held in sub-accounts, whereas this is a permanent divergence caused "
            "by the platform taking collateral that was never reserved, growing monotonically with each "
            "collection.",
        ),
        "vulnerability_details": (
            "**Trigger / path / role.** The vault **operator** calling `collectPlatformFee()` — a "
            "routine, expected operational action and the documented way the platform is paid: "
            "`_chargeAccruedPlatformFees()` accrues against `tvl - accrued` (`EmberVault.sol:1749-1813`) "
            "→ `collectPlatformFee()` (`:937`) transfers `accrued` to the fee recipient → backing "
            "reduced, `totalAssets()` unchanged → a depositor `redeemShares` → operator "
            "`processWithdrawalRequests` (`:1345`) → `_processRequest` reverts `InsufficientBalance`.\n\n"
            "**Preconditions (configuration, not privileges).** Any nonzero `platformFeePercentage` up "
            "to `MAX_FEE_PERCENTAGE` (0.1e18, i.e. 10%/yr) and enough elapsed time for `accrued` to "
            "exceed the vault's idle collateral. Both are ordinary production states.\n\n"
            "**Measured (control vs exploit, 1,000,000 deposit, rate 1e18, 10% platform fee).**\n\n"
            "CONTROL — no fee collection: backing == claim == 1,000,000, solvency margin zero, depositor "
            "exits at par.\n\n"
            "EXPLOIT — one year of collection:\n\n"
            "| quantity | value |\n"
            "|---|---|\n"
            "| collected after exactly one year | 100,000 (10% of 1,000,000) |\n"
            "| platformFee.accrued after collection | 0 — nothing on-chain records the shortfall |\n"
            "| vault backing (real collateral) | 900,000 |\n"
            "| vault.totalAssets() | 1,000,000 — unchanged |\n"
            "| solvency margin before vs after collection | identical — collection does not change the recorded shortfall |\n"
            "| depositor's claim | 1,000,000 > backing 900,000 |\n"
            "| withdrawal queue after their request | getPendingWithdrawalsLength() == 1 — head wedged |\n\n"
            "**Permanent and compounding:** year 1 collected 100,000 → backing 900,000; year 2 → "
            "800,000; year 3 → **700,000**, claims still **1,000,000**, shortfall **300,000 == "
            "cumulative fees**. Nothing on-chain ever records it.\n\n"
            "**No solvency floor even when fully invested:** with the vault fully invested (margin "
            "exactly 0), a single collection drives `backing < totalAssets()` — insolvent by "
            "construction immediately after, with no guard.\n\n"
            "**Who actually pays:** when the rate-manager reconciliation finally brings the claim in "
            "line (claimAfter 900,000 == backing 900,000), the collateral comes straight out of "
            "depositors — their balance nets **-100,000** while the fee recipient nets **+100,000**. "
            "The rate move changes the claim but not the backing, so in substance the platform "
            "collected from depositors' principal.",
        ),
        "impact_details": (
            "Depositors' claims are silently backed by less collateral than the vault reports; "
            "`totalAssets()` — the number every integrator, UI and downstream contract reads — stays "
            "pinned at the pre-fee value. Measured: backing 700,000 vs claims 1,000,000 after three "
            "years, a 300,000 shortfall exactly equal to cumulative fees collected.\n\n"
            "The shortfall is invisible until exit, and by then it is too late: "
            "`processWithdrawalRequests` reverts `InsufficientBalance` and, per the withdrawal-queue "
            "finding, every request behind the head is permanently frozen.\n\n"
            "The loss is real, not a bookkeeping artefact — the rate-manager reconciliation moves "
            "collateral out of depositors' pockets (measured: depositor -100,000, fee recipient "
            "+100,000).\n\n"
            "It grows monotonically with every collection and the vault has no mechanism to detect or "
            "arrest it: `collectPlatformFee` will hand over the last unit of collateral without "
            "complaint (measured: a fully-invested vault with margin exactly 0 goes immediately "
            "insolvent). Affects every `EmberVault` and `EmberETHVault` deployment on all chains.",
        ),
        "poc_commands": [
            "cd audits/ember-vaults-evm-2026/repo",
            "FOUNDRY_PROFILE=default forge test --match-path \"test/foundry/PoCPlatformFeeAccounting.t.sol\" -vvvv",
        ],
        "poc_output": outputs["PoCPlatformFeeAccounting"],
        "mitigation": (
            "```solidity\n"
            "// 1. Solvency floor: never let the platform take collateral the vault owes depositors\n"
            "uint256 owed = convertToAssets(totalSupply());          // gross claim\n"
            "uint256 free = collateralToken.balanceOf(address(this));\n"
            "if (free <= owed) return 0;                             // nothing distributable\n"
            "amount = _min(amount, free - owed);\n"
            "if (amount == 0) return 0;\n\n"
            "// 2. Net accrued out of the claim so totalAssets() cannot overstate backing\n"
            "//    return convertToAssets(totalSupply()) - platformFee.accrued;\n\n"
            "// 3. Persist evidence instead of zeroing accrued on collection\n"
            "//    feesCollected += amount;   // feesEarned - feesCollected == live shortfall\n"
            "```\n\n"
            "(1) is the direct fix for the unbounded transfer. (2) makes the divergence visible to "
            "every integrator rather than only at exit. (3) restores on-chain detectability of a "
            "shortfall that currently vanishes when `accrued` is zeroed. Longer term, backport "
            "`collectPlatformFee(loss)` and `solvencyMargin()` from `AtomicLiquidity` so these vaults "
            "actually implement the documented junior-claim model.",
        ),
        "references": [
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVault.sol:937",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVault.sol:1345",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVault.sol:1474",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVault.sol:1749",
            "audits/ember-vaults-evm-2026/repo/contracts/libraries/AtomicLiquidityLib.sol:1116",
            "audits/ember-vaults-evm-2026/repo/contracts/EmberVaultValidator.sol:228",
            "audits/ember-vaults-evm-2026/repo/contracts/AtomicLiquidity.sol:1963",
        ],
        "finding_ids": [182, 196, 186, 194],
        "check_ids": [396, 455, 10, 145],
        "target_refs": [
            "repo/contracts/EmberVault.sol:937",
            "repo/contracts/EmberVault.sol:1345",
            "repo/contracts/EmberVault.sol:1474",
            "repo/contracts/EmberVault.sol:1749",
            "repo/contracts/libraries/AtomicLiquidityLib.sol:1116",
            "repo/contracts/EmberVaultValidator.sol:228",
        ],
        "receipt_hash": RECEIPT,
        "validated_at": VALIDATED,
    }

    return [S["f1"], S["f2"], S["f3"]]


if __name__ == "__main__":
    main()
