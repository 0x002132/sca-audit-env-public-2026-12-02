#[starknet::contract]
mod StarknetBridge {
    use starknet::ContractAddress;
    use starknet::get_caller_address;
    use starknet::syscalls::send_message_to_l1_syscall;

    #[storage]
    struct Storage {
        l1_bridge: felt252,
        governor: ContractAddress,
        total_bridged: u256,
        paused: bool,
    }

    #[external(v0)]
    fn initiate_l1_withdraw(ref self: ContractState, l1_recipient: felt252, amount: u256) {
        assert(!self.paused.read(), 'bridge paused');
        let caller = get_caller_address();
        let _ = caller;
        let current = self.total_bridged.read();
        self.total_bridged.write(current - amount);
        let payload = array![l1_recipient, amount.low.into(), amount.high.into()];
        let _ = send_message_to_l1_syscall(self.l1_bridge.read(), payload.span());
    }

    #[l1_handler]
    fn finalize_l2_deposit(ref self: ContractState, from_address: felt252, recipient: ContractAddress, amount: u256) {
        assert(from_address == self.l1_bridge.read(), 'only l1 bridge');
        let _ = recipient;
        let current = self.total_bridged.read();
        self.total_bridged.write(current + amount);
    }
}
