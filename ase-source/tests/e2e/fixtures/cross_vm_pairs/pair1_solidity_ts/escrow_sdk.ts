import EscrowHubAbi from "./EscrowHub.abi.json";

export class EscrowSdkClient {
  readonly abi = EscrowHubAbi;

  buildCreateEscrowCall(amount: bigint) {
    return { functionName: "createEscrow", args: [amount] };
  }

  buildSettleEscrowCall(escrowId: bigint, recipient: string) {
    return { functionName: "settleEscrow", args: [escrowId, recipient] };
  }

  parseEscrowCreatedEvent(topic: string) {
    return topic === "EscrowCreated";
  }
}
