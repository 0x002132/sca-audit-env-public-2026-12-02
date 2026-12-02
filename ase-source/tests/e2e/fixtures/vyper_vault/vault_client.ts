export interface VyperVaultClientConfig {
  vaultAddress: string;
}

export const VYPER_VAULT_ABI = [
  "function deposit(uint256 assets) external returns (uint256)",
  "function withdraw(uint256 shares, address receiver) external returns (uint256)",
  "function set_paused(bool flag) external",
  "function emergency_withdraw(address recipient) external returns (uint256)",
  "event Deposit(address indexed sender, uint256 assets, uint256 shares)",
  "event Withdraw(address indexed sender, address receiver, uint256 assets, uint256 shares)",
  "event EmergencyWithdraw(address indexed owner, address recipient, uint256 amount)"
] as const;

export class VyperVaultClient {
  constructor(private readonly cfg: VyperVaultClientConfig) {}

  async depositAssets(assets: bigint): Promise<{ method: string; args: [bigint] }> {
    return { method: "deposit", args: [assets] };
  }

  async withdrawShares(shares: bigint, receiver: string): Promise<{ method: string; args: [bigint, string] }> {
    return { method: "withdraw", args: [shares, receiver] };
  }

  async triggerEmergencyWithdraw(recipient: string): Promise<{ method: string; args: [string] }> {
    return { method: "emergency_withdraw", args: [recipient] };
  }
}
