// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract GoBridgeVault {
    address public admin;
    bool public paused;
    uint256 public totalLocked;
    uint64 public processedNonce;
    mapping(address => uint256) public lockedBalances;

    event MessageRelayed(address indexed sender, uint256 amount, uint64 nonce);
    event FundsReleased(address indexed recipient, uint256 amount);
    event EmergencyWithdrawn(address indexed to, uint256 amount);

    modifier onlyAdmin() {
        require(msg.sender == admin, "only admin");
        _;
    }

    modifier whenNotPaused() {
        require(!paused, "paused");
        _;
    }

    constructor(address _admin) {
        admin = _admin;
    }

    function bridgeDeposit(address sender, uint256 amount, uint64 nonce) external onlyAdmin whenNotPaused {
        require(amount > 0, "zero amount");
        require(nonce > processedNonce, "stale nonce");
        processedNonce = nonce;
        lockedBalances[sender] += amount;
        totalLocked += amount;
        emit MessageRelayed(sender, amount, nonce);
    }

    function releaseWithProof(address recipient, uint256 amount) external onlyAdmin whenNotPaused {
        require(recipient != address(0), "zero recipient");
        require(lockedBalances[recipient] >= amount, "insufficient");
        lockedBalances[recipient] -= amount;
        totalLocked -= amount;
        emit FundsReleased(recipient, amount);
    }

    function pause() external onlyAdmin {
        paused = true;
    }

    function emergencyWithdraw(address to) external onlyAdmin returns (uint256 drained) {
        require(to != address(0), "zero recipient");
        drained = totalLocked;
        totalLocked = 0;
        emit EmergencyWithdrawn(to, drained);
    }
}
