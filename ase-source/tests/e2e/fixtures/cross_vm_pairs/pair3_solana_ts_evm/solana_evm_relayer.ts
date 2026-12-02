export interface SolanaBridgeEvent {
  program: "solana_vault";
  instruction: "deposit_spl";
  amount: bigint;
  evmRecipient: string;
}

export class SolanaEvmRelayer {
  async relayDepositSpl(evt: SolanaBridgeEvent) {
    return {
      sourceInstruction: evt.instruction,
      targetContract: "EvmSpoke",
      targetMethod: "submitSolanaProof",
      args: [evt.evmRecipient, evt.amount],
    };
  }
}
