// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

interface IStarknetCore {
    function sendMessageToL2(uint256 toAddress, uint256 selector, uint256[] calldata payload) external payable returns (bytes32, uint256);
    function consumeMessageFromL2(uint256 fromAddress, uint256[] calldata payload) external returns (bytes32);
}

contract L1StarknetBridge {
    IStarknetCore public starknetCore;
    uint256 public l2BridgeAddress;

    function sendDepositToL2(uint256 l2Recipient, uint256 amount) external {
        uint256[] memory payload = new uint256[](2);
        payload[0] = l2Recipient;
        payload[1] = amount;
        starknetCore.sendMessageToL2(l2BridgeAddress, 0x1234, payload);
    }

    function finalizeL1Withdraw(uint256 l1Recipient, uint256 amountLow, uint256 amountHigh) external {
        uint256[] memory payload = new uint256[](3);
        payload[0] = l1Recipient;
        payload[1] = amountLow;
        payload[2] = amountHigh;
        starknetCore.consumeMessageFromL2(l2BridgeAddress, payload);
    }
}
