import { eyesFor, mapDigest } from "/root/SMART_CONTRACT_AUDIT/plugins/dsh-thinking/index.js";

const base = "/root/SMART_CONTRACT_AUDIT";
const digest = mapDigest(base);
const row = eyesFor(
    base,
    { name: "read", arguments: { file_path: "targets/1inch/farming/contracts/FarmingPool.sol" } },
    [{ type: "text", text: " 100: function rescueFunds" }],
);
const none = eyesFor(base, { name: "bash", arguments: { command: "ls" } }, [{ type: "text", text: "x" }]);
console.log(`=== MAP DIGEST (${digest.length} chars)\n${digest}\n\n=== MAP ROW ON READ\n${row}\n\n=== NO MAP FOR A NON-CODE CALL\n[${none}]`);
