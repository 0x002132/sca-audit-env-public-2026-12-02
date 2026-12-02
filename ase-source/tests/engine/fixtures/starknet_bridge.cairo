#[starknet::interface]
pub trait IStarkBridge<TContractState> {
    fn init_transfer(ref self: TContractState, amount: u128);
}

#[starknet::contract]
mod StarkBridge {
    use starknet::storage::{Map, StoragePointerReadAccess, StoragePointerWriteAccess};
    use starknet::syscalls::replace_class_syscall;
    use starknet::get_caller_address;

    #[storage]
    struct Storage {
        pause_flags: u8,
        current_nonce: u64,
        completed_transfers: Map<u64, felt252>,
    }

    #[external(v0)]
    fn init_transfer(ref self: ContractState, amount: u128) {
        assert(self.pause_flags.read() == 0, 'PAUSED');
        let n = self.current_nonce.read();
        self.current_nonce.write(n + 1);
    }

    #[external(v0)]
    fn upgrade_bridge(ref self: ContractState, new_hash: felt252) {
        let caller = get_caller_address();
        assert(caller != 0.try_into().unwrap(), 'ZERO_CALLER');
        replace_class_syscall(new_hash);
    }
}
