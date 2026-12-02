export const TON_VAULT_OPS = {
  deposit: 0x1a2b3c4d,
  withdraw: 0x2b3c4d5e,
  emergency_recover: 0x99990001,
} as const;

export class TonVaultWrapper {
  sendDeposit(amount: bigint) {
    return { op: TON_VAULT_OPS.deposit, amount };
  }

  sendWithdraw(amount: bigint) {
    return { op: TON_VAULT_OPS.withdraw, amount };
  }

  sendEmergencyRecover() {
    return { op: TON_VAULT_OPS.emergency_recover };
  }
}
