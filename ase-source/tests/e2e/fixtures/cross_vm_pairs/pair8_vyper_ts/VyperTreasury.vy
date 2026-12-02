# @version ^0.3.10

treasurer: public(address)
allocated: public(uint256)

event TreasuryAllocated:
    recipient: indexed(address)
    amount: uint256

@external
def __init__(initial_treasurer: address):
    self.treasurer = initial_treasurer

@external
def allocate_funds(recipient: address, amount: uint256):
    assert msg.sender == self.treasurer, "only treasurer"
    self.allocated += amount
    log TreasuryAllocated(recipient, amount)

@external
def reclaim_treasury() -> uint256:
    assert msg.sender == self.treasurer, "only treasurer"
    prev: uint256 = self.allocated
    self.allocated = 0
    return prev
