import { parseAbi } from "viem";

export const PROTOCOL_NAME = Buffer.from("RelayEscrow");

export const Opcodes = {
  setAllocator: 0xebfa1273,
};

export const VAULT_ABI = parseAbi([
  "function depositNative(uint256 amount)",
  "event RelayNativeDeposit(address indexed sender, uint256 amount)"
]);

export async function queryTonAllocator(provider: any) {
  return provider.get("get_allocator", []);
}

export async function callSolanaDeposit(program: any, amount: bigint) {
  return program.methods.depositNative(amount).rpc();
}

export async function loadDbDeposits(db: any) {
  return db.query(`SELECT id, amount FROM deposits WHERE status = 'pending'`);
}
