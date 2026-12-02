use anchor_lang::prelude::*;

declare_id!("So1anaVault11111111111111111111111111111111");

#[program]
pub mod solana_vault {
    use super::*;

    pub fn deposit_spl(ctx: Context<DepositSpl>, amount: u64, evm_recipient: [u8; 20]) -> Result<()> {
        let vault = &mut ctx.accounts.vault_state;
        require!(!vault.paused, VaultError::Paused);
        vault.total_deposited += amount;
        emit!(BridgeDepositEvent {
            amount,
            evm_recipient,
        });
        Ok(())
    }
}

#[account]
pub struct VaultAccount {
    pub authority: Pubkey,
    pub paused: bool,
    pub total_deposited: u64,
}

#[derive(Accounts)]
pub struct DepositSpl<'info> {
    #[account(mut)]
    pub vault_state: Account<'info, VaultAccount>,
    pub depositor: Signer<'info>,
}

#[event]
pub struct BridgeDepositEvent {
    pub amount: u64,
    pub evm_recipient: [u8; 20],
}

#[error_code]
pub enum VaultError {
    #[msg("Vault is paused")]
    Paused,
}
