// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract EscrowHub {
    address public owner;
    uint256 public nextEscrowId;
    mapping(uint256 => uint256) public escrowAmounts;

    event EscrowCreated(uint256 indexed escrowId, address indexed depositor, uint256 amount);
    event EscrowSettled(uint256 indexed escrowId, address indexed recipient, uint256 amount);

    modifier onlyOwner() {
        require(msg.sender == owner, "only owner");
        _;
    }

    constructor() {
        owner = msg.sender;
    }

    function createEscrow(uint256 amount) external returns (uint256 escrowId) {
        require(amount > 0, "zero amount");
        escrowId = ++nextEscrowId;
        escrowAmounts[escrowId] = amount;
        emit EscrowCreated(escrowId, msg.sender, amount);
    }

    function settleEscrow(uint256 escrowId, address recipient) external onlyOwner {
        uint256 amount = escrowAmounts[escrowId];
        require(amount > 0, "empty escrow");
        escrowAmounts[escrowId] = 0;
        emit EscrowSettled(escrowId, recipient, amount);
    }
}
