use near_sdk::{ext_contract, near, AccountId, Promise};

#[ext_contract(ext_aurora)]
pub trait AuroraEngine {
    fn receive_from_near(&mut self, sender: AccountId, amount: u128);
}

#[near(contract_state)]
pub struct NearBridgeRouter {
    pub aurora_account: AccountId,
    pub owner: AccountId,
    pub paused: bool,
    pub total_routed: u128,
}

#[near]
impl NearBridgeRouter {
    pub fn ft_on_transfer(&mut self, sender_id: AccountId, amount: u128, msg: String) -> Promise {
        assert!(!self.paused, "paused");
        self.total_routed += amount;
        let _ = msg;
        ext_aurora::ext(self.aurora_account.clone())
            .receive_from_near(sender_id, amount)
    }
}
