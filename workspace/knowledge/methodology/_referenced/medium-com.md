# https://medium.com/@0xjayne/how-to-freely-borrow-all-the-tvl-from-the-jet-protocol-25d40e35920e

_Fetched from a referenced link. Source type: text/html; charset=utf-8_

---

- Medium 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- How to freely borrow all the TVL from the Jet Protocol | by jayne | Medium 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
- 
 Sitemap 
- 

 Open in app 

 Sign up 

 Sign in 

 

 
 
 Get app 
 
 Write 
 
 Search 

 Sign up 

 Sign in 

 
 
 

 

 

 
 
 

## jayne 
 

 

 

 

 Bug Bounty 

 Solana Network 

# How to freely borrow all the TVL from the Jet Protocol 

 

 
 

 jayne 
 
 
 4 min read 
 · Jan 4, 2022 

 

 

 -- 

 

 
 
 

 

 

 

 

Listen 

 

Share 
Recently I discovered a critical vulnerability that could possibly lead to the loss of funds in the smart contract of Jet Protocol , a decentralized lending-borrowing protocol on Solana. A huge thank you to the team at Jet Protocol for their quick response in deploying a fix and also for awarding me a bug bounty through Immunefi . 

## The Bug 
In a recent mainnet upgrade to the Jet program, a feature to close accounts to recover rent was added. This introduced an inaccuracy in the calculation of a user’s total loan and total collateral values and thereby the calculation of a user’s collateral-to-loan ratio. 
The functions collateral_value ( https://github.com/jet-lab/jet-v1/blob/e9cfe1810a6614b78934704ac46dffef67a8d794/programs/jet/src/state/obligation.rs#L293 ) and loan_value ( https://github.com/jet-lab/jet-v1/blob/e9cfe1810a6614b78934704ac46dffef67a8d794/programs/jet/src/state/obligation.rs#L301 ) are used to calculate the total market value of all the collateral a user has supplied and the total market value of all the loans owed by the user respectively. Both these functions are used further at multiple places to calculate if the collateral-to-loan ratio is healthy or if the user is at risk of liquidation and use the below function _market_value for the market value calculation. 
 Press enter or click to view image in full size 

 
The break statement in the above code breaks this calculation when Pubkey::default() is encountered. This wasn’t an issue earlier as encountering Pubkey::default() meant that there were no loans or collateral beyond this point. However with the addition of the new feature to close accounts especially the instructions close_loan_account and close_collateral_account , since these set the pos.account value to Pubkey::default() after closing the account, it now leads to the ignoring of loans and collateral after the first Pubkey::default() is encountered resulting in the inaccuracy in the loan and collateral value calculation. 
Additionally, the below function is_healthy is used to check if the user’s collateral-to-loan ratio is healthy before letting a user borrow more funds from the protocol’s reserve and if the collateral-to-loan ratio is unhealthy before liquidating a user’s collateral. 
 Press enter or click to view image in full size 

 
The use of the take_while statement that iterates only till a Pubkey::default() is encountered introduces an inaccuracy in determining if a user’s collateral-to-loan ratio is healthy in a similar idea to that of the break statement in the _market_value function. Basically, if the loan account in the first position is closed which sets the corresponding p.account value to Pubkey::default() , the loans beyond this point is ignored and a user’s collateral-to-loan ratio is always considered as healthy. 

## How to exploit 
Following a certain steps to exploit this slight inaccuracy in calculation can be used to borrow a large sum from the protocol without ever getting liquidated or having to provide the sufficient collateral in the first place. 
A rough outline of steps to exploit the bug can be as follows: 

- deposit x SOL as collateral 
- borrow 0.2x SOL loan 
- deposit y USDC as collateral 
- borrow 0.2y USDC loan 
- repay the 0.2x SOL loan call the close_loan_account instruction to close this loan account. This sets the position.account value to Pubkey::default() in the first position and all loan value beyond this point is ignored in all calculations here on 
- Now, borrow any amount of USDC you want to from the protocol without getting liquidated or having to even provide sufficient collateral in the first place! 
This is possible as the protocol checks if the user’s collateral-to-loan ratio will be healthy before letting the user borrow the requested funds. Since the p.account value in the first position is set to Pubkey::default() , the is_healthy function returns true all the time here on. 

## Impact 
While this vulnerability can be exploited by anyone through the above steps to borrow any amount the please without any liability from their end, it is also important to note that several users can also wrongly get liquidated despite providing sufficient collateral. 

## The Fix 
Funnily, the fix to this bug is simply replacing the break statement with a continue statement and replacing take_while to filter . The fix to the bug was deployed in the following two commits: fix#1 and fix#2 . 

## Takeaways 
Honestly, when I first came across the bug and things didn’t seemed to add up in the calculations, I thought that I was missing something and wasn’t very confident that something was actually wrong with program itself. Only when I was filling up the report in Immunefi did I realize how critical the issue was and how it could be exploited. So the three biggest takeaways for me are as follows: 

- code isn’t always perfect and neither are smart contracts 
- how powerful open source is in that it can take your code one step closer to being safer 
- while most critical vulnerabilities that I have seen in Solana programs arise from missing account verifications or rounding/overflow issues, it was interesting to see one arise from the use of a break statement 

 Bug Bounty 

 Solana Network 
 

 
 
 
 
 
 

 

 

## Written by jayne 

 13 followers 
 · 1 following 

 

 

 
 

 
 
 

 

 
 

 
 
 

 
 
 
 
 

 
 
 
 
 

 
 
 
 
 

 
 
 
 
 

 

 
Help 
 
Status 
 
About 
 
Careers 
 
Press 
 
Blog 
 
Store 
 
Privacy 
 
Rules 
 
Terms 
 
Text to speech
