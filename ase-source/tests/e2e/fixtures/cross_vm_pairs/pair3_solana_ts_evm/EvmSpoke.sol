// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract EvmSpoke {
    address public relayer;
    uint256 public bridgedFromSolana;

    event SolanaProofSubmitted(address indexed recipient, uint256 amount);

    function submitSolanaProof(address recipient, uint256 amount) external {
        require(msg.sender == relayer, "only relayer");
        bridgedFromSolana += amount;
        emit SolanaProofSubmitted(recipient, amount);
    }
}
