export const VYPER_TREASURY_ABI = [
  "function allocate_funds(address recipient, uint256 amount) external",
  "function reclaim_treasury() external returns (uint256)",
  "event TreasuryAllocated(address indexed recipient, uint256 amount)"
] as const;

export class TreasuryAdapter {
  allocateFunds(recipient: string, amount: bigint) {
    return { fn: "allocate_funds", args: [recipient, amount] };
  }

  reclaimTreasury() {
    return { fn: "reclaim_treasury", args: [] };
  }
}
