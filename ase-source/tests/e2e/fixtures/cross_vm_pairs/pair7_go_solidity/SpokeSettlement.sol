// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract SpokeSettlement {
    address public relayer;
    mapping(uint64 => bytes32) public settledRoots;

    event BatchSettled(uint64 indexed batchId, bytes32 merkleRoot, uint256 totalAmount);

    function submitBatch(uint64 batchId, bytes32 merkleRoot, uint256 totalAmount) external {
        require(msg.sender == relayer, "only relayer");
        require(settledRoots[batchId] == bytes32(0), "already settled");
        settledRoots[batchId] = merkleRoot;
        emit BatchSettled(batchId, merkleRoot, totalAmount);
    }
}
