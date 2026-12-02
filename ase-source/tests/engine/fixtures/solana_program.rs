use anchor_lang::prelude::*;
use anchor_lang::solana_program::program::invoke_signed;

declare_id!("11111111111111111111111111111111");

#[program]
pub mod relay_depository {
    use super::*;

    pub fn deposit_native(ctx: Context<DepositNative>, amount: u64) -> Result<()> {
        require!(amount > 0, ErrorCode::ZeroAmount);
        invoke_signed(&ctx.accounts.system_program.key(), &[], &[])?;
        Ok(())
    }

    pub fn admin_withdraw(ctx: Context<AdminWithdraw>, amount: u64) -> Result<()> {
        require_keys_eq!(ctx.accounts.authority.key(), ctx.accounts.vault.owner);
        Ok(())
    }
}

#[account]
pub struct DepositoryVault {
    pub owner: Pubkey,
    pub total_deposited: u64,
    pub paused: bool,
}

#[derive(Accounts)]
pub struct DepositNative<'info> {
    #[account(mut)]
    pub depositor: Signer<'info>,
    #[account(mut, seeds = [b"vault"], bump)]
    pub vault: Account<'info, DepositoryVault>,
    pub system_program: Program<'info, System>,
}

#[derive(Accounts)]
pub struct AdminWithdraw<'info> {
    pub authority: Signer<'info>,
    #[account(mut, has_one = owner)]
    pub vault: Account<'info, DepositoryVault>,
}
