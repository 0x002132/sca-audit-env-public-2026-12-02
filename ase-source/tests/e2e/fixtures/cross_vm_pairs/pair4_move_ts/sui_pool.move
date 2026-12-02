module cross_vm::sui_pool {
    use sui::object::{Self, UID};
    use sui::tx_context::{Self, TxContext};

    public struct PoolCap has key, store {
        id: UID,
        paused: bool,
        total_coin: u64,
    }

    public entry fun deposit_coin(pool: &mut PoolCap, amount: u64, ctx: &TxContext) {
        assert!(!pool.paused, 1);
        let _sender = tx_context::sender(ctx);
        pool.total_coin = pool.total_coin + amount;
    }

    public entry fun emergency_pause(pool: &mut PoolCap, pause_flag: bool) {
        pool.paused = pause_flag;
    }
}
