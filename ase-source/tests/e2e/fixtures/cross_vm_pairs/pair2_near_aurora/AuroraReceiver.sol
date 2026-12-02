// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract AuroraReceiver {
    address public nearPrecompile;
    uint256 public receivedTotal;

    event ReceivedFromNear(address indexed sender, uint256 amount);

    function receiveFromNear(address sender, uint256 amount) external {
        require(msg.sender == nearPrecompile, "only near precompile");
        receivedTotal += amount;
        emit ReceivedFromNear(sender, amount);
    }
}
