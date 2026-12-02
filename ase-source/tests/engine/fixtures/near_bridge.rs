use near_sdk::{ext_contract, near, require, AccountId, Promise};
use near_plugins::{access_control_any, pause, AccessControlRole};

const SIGN_PATH: &str = "RelayEscrow";

#[ext_contract(ext_token)]
pub trait ExtToken {
    fn ft_transfer(&mut self, receiver_id: AccountId, amount: u128);
}

#[near(contract_state)]
pub struct OmniBridgeNear {
    pub paused: bool,
    pub nonce: u64,
}

#[near]
impl OmniBridgeNear {
    #[pause]
    pub fn init_transfer(&mut self, receiver: AccountId, amount: u128) -> Promise {
        self.nonce += 1;
        ext_token::ext(receiver.clone())
            .ft_transfer(receiver, amount)
            .then(Self::ext(near_sdk::env::current_account_id()).on_transfer_callback())
    }

    #[private]
    pub fn on_transfer_callback(&mut self) {}

    pub fn ft_on_transfer(&mut self, sender_id: AccountId, amount: u128, msg: String) -> u128 {
        require!(amount > 0, "ERR_ZERO");
        0
    }

    #[access_control_any(Role::DAO)]
    pub fn fin_transfer(&mut self, amount: u128) {
        self.nonce += 1;
    }
}
