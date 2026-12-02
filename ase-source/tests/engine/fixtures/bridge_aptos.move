module omni_bridge::bridge_aptos {
    use std::signer;
    use aptos_std::table::{Self, Table};

    const E_UNAUTHORIZED: u64 = 1;
    const E_PAUSED: u64 = 2;

    struct BridgeState has key {
        pause_flags: u8,
        current_nonce: u64,
        completed_transfers: Table<u64, u128>,
    }

    #[event]
    struct InitTransfer has drop, store {
        sender: address,
        amount: u128,
    }

    public entry fun init_transfer(account: &signer, amount: u128) acquires BridgeState {
        let addr = signer::address_of(account);
        let st = borrow_global_mut<BridgeState>(@omni_bridge);
        assert!(st.pause_flags == 0, E_PAUSED);
        st.current_nonce = st.current_nonce + 1;
        let _ = addr;
        let _ = amount;
    }

    public entry fun emergency_rescue(admin: &signer) acquires BridgeState {
        let addr = signer::address_of(admin);
        assert!(addr == @omni_bridge, E_UNAUTHORIZED);
        let st = borrow_global_mut<BridgeState>(@omni_bridge);
        st.pause_flags = 1;
    }
}
