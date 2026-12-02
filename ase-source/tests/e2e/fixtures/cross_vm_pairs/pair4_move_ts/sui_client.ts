export class SuiPoolClient {
  buildDepositCoinTx(packageId: string, poolId: string, amount: bigint) {
    return {
      kind: "moveCall",
      target: `${packageId}::sui_pool::deposit_coin`,
      arguments: [poolId, amount],
    };
  }

  buildEmergencyPauseTx(packageId: string, poolId: string, pauseFlag: boolean) {
    return {
      kind: "moveCall",
      target: `${packageId}::sui_pool::emergency_pause`,
      arguments: [poolId, pauseFlag],
    };
  }
}
