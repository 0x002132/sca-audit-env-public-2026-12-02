# @version ^0.3.10

owner: public(address)
paused: public(bool)
total_assets: public(uint256)
total_shares: public(uint256)
balances: public(HashMap[address, uint256])
allowances: public(HashMap[address, HashMap[address, uint256]])

event Deposit:
    sender: indexed(address)
    assets: uint256
    shares: uint256

event Withdraw:
    sender: indexed(address)
    receiver: address
    assets: uint256
    shares: uint256

event EmergencyWithdraw:
    owner: indexed(address)
    recipient: address
    amount: uint256

event PauseToggled:
    paused: bool

@external
def __init__(initial_owner: address):
    self.owner = initial_owner
    self.paused = False

@internal
@view
def _preview_shares(assets: uint256) -> uint256:
    if self.total_shares == 0 or self.total_assets == 0:
        return assets
    return (assets * self.total_shares) // self.total_assets

@internal
def _burn_shares(account: address, shares: uint256):
    assert self.balances[account] >= shares, "insufficient shares"
    self.balances[account] -= shares
    self.total_shares -= shares

@external
@nonreentrant("lock")
def deposit(assets: uint256) -> uint256:
    assert not self.paused, "paused"
    assert assets > 0, "zero assets"
    shares: uint256 = self._preview_shares(assets)
    self.balances[msg.sender] += shares
    self.total_assets += assets
    self.total_shares += shares
    log Deposit(msg.sender, assets, shares)
    return shares

@external
@nonreentrant("lock")
def withdraw(shares: uint256, receiver: address) -> uint256:
    assert not self.paused, "paused"
    assert receiver != empty(address), "zero receiver"
    assert shares > 0, "zero shares"
    assets: uint256 = (shares * self.total_assets) // self.total_shares
    self._burn_shares(msg.sender, shares)
    self.total_assets -= assets
    log Withdraw(msg.sender, receiver, assets, shares)
    return assets

@external
def set_paused(flag: bool):
    assert msg.sender == self.owner, "only owner"
    self.paused = flag
    log PauseToggled(flag)

@external
def emergency_withdraw(recipient: address) -> uint256:
    assert msg.sender == self.owner, "only owner"
    assert recipient != empty(address), "zero recipient"
    amount: uint256 = self.total_assets
    self.total_assets = 0
    log EmergencyWithdraw(msg.sender, recipient, amount)
    return amount
