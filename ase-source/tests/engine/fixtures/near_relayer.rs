use near_sdk::{ext_contract, near, AccountId, Promise};

#[ext_contract(ext_bridge)]
pub trait ExtBridge {
    fn ft_on_transfer(&mut self, sender_id: AccountId, amount: u128, msg: String);
    fn fin_transfer(&mut self, amount: u128);
}

#[near]
pub struct TokenRelayer;

#[near]
impl TokenRelayer {
    pub fn forward_to_bridge(&self, bridge: AccountId, amount: u128) -> Promise {
        ext_bridge::ext(bridge).fin_transfer(amount)
    }
}
