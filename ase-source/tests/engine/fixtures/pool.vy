# @version ^0.3.10

event Deposit:
    sender: indexed(address)
    amount: uint256

owner: public(address)
paused: public(bool)
balances: public(HashMap[address, uint256])

@external
@payable
@nonreentrant("lock")
def deposit() -> uint256:
    assert not self.paused, "PAUSED"
    self.balances[msg.sender] += msg.value
    log Deposit(msg.sender, msg.value)
    return msg.value

@external
def rescue_funds(to: address):
    assert msg.sender == self.owner, "ONLY_OWNER"
    send(to, self.balance)
