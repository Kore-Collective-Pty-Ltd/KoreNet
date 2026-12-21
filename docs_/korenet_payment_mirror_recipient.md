# Receiving a KoreNet Payment

### A plain-language guide for payment recipients

---

## TL;DR

Someone has just sent you money over **KoreNet**. The money is **already yours**, even before it lands in your bank account. While the banks settle in the background, KoreNet gives you an **on-chain mirror token** that represents your funds 1-for-1. You can:

- **Hold** it and wait for the cash to arrive in your bank account, **or**
- **Spend it now** — directly transfer, swap to USDT/USDC, or use it as collateral, before the banks have moved the underlying cash.

Your tokens never go anywhere you can't recover them. They are minted into a wallet **paired to your destination bank account**, controlled by KoreNet's KMA (Kore Money Access) layer on your behalf. Every token is fully backed.

---

## Why this exists

International and high-value domestic payments traditionally take hours or days to clear — even when settlement instructions are sent within minutes. The money is "yours" the moment your sender's bank releases it, but you can't *use* it until your bank has processed the inbound credit. KoreNet closes that gap.

For every payment that leaves a KoreNet-orchestrated rail (SWIFT MT103/MT202, RTGS, on-chain transfer, vault egress), KoreNet **mints a digital twin** of the payment — a *KorePaymentMirror* token — into your wallet. The token is spendable from minute one. As your bank-side cash redeems or as you spend the tokens, the tokens burn so the totals always reconcile.

---

## What you receive

### 1. Mirror tokens equal to your payment amount

If someone sends you **USD 50,000**, your KMA-paired wallet receives **50,000 KorePaymentMirror tokens** (denominated in USD against the KoreStable rail). One token = one unit of the underlying currency.

### 2. A receipt NFT

Each payment also mints a non-transferable **receipt NFT** (built on KoreNet's MasterWallet ERC-721 standard) tying the on-chain mint to the off-chain payment reference (UETR, sender details, amount, currency, originating rail). This is your audit trail.

### 3. A unified balance view

Through KMA your wallet, vault, and incoming bank balance show as a single unified position. You see:

- Bank-side cash balance (cleared and uncleared)
- Mirror-token balance (live, on-chain)
- Tombstone-fiat balance (cash earmarked for you at the destination bank, awaiting clearance)
- Citi Infinity backstop headroom (the credit line that bridges any timing gap)

---

## What you can do with the tokens

| Action | Result |
|---|---|
| **Hold** | Tokens stay in your wallet. When the bank clears the inbound payment, the tokens automatically burn 1:1 against the released fiat. |
| **Spend / transfer on-chain** | Send the tokens to anyone with a wallet. The recipient receives the same instant-redeemable claim. |
| **Swap to USDT / USDC** | Sell at the best venue (CryptoHost pool → KoreExchange → private Uniswap pair). You receive USDT/USDC at parity (minus a tiny venue spread). |
| **Pledge as collateral** | Use the tokens as collateral for short-term credit, including via KoreVault and partner platforms. |
| **Wait for fiat redemption** | At any point, request fiat redemption to your bank account. The tokens burn; the cash lands. |

You are **never forced** to convert. If you do nothing, the tokens simply burn against the fiat as the banking-side settlement completes.

---

## How redemption works

Three redemption paths, all 1-for-1:

### A. Automatic fiat redemption (default)

When the destination bank's inbound credit clears for your payment, KoreNet automatically burns the equivalent number of tokens from your wallet and your bank balance increases by the cleared amount. Net effect to you: you spent the mirror tokens for fiat at par.

### B. On-demand fiat redemption

Tap *Redeem to fiat* in your KoreNet-connected wallet at any time. KoreNet burns your tokens and either:

1. Releases the equivalent fiat from the tombstone (KoreNet's holding account at your destination bank), **or**
2. Draws temporarily from the **Citibank Infinity** credit line if the tombstone hasn't been funded by the originating rail yet — fully bridged for you, repaid automatically once the inbound settles.

### C. Crypto exit (USDT / USDC)

Sell on the venue router. You get USDT/USDC into your wallet immediately. KoreNet's treasury absorbs the burned tokens, releases the equivalent tombstone fiat, and uses the absorbed treasury position to maintain the system-wide invariant.

In all three cases the system enforces:

```
your_outstanding_tokens
+ fiat_redeemed_to_your_bank
+ usdt_or_usdc_you_received
= your_payment_amount
```

This invariant is enforced **on-chain** by the KorePaymentMirror smart contract — minting and burning revert if any path would break it.

---

## Where your tokens live

### KMA-paired wallet

Every KMA address has a paired **KoreSafe wallet** and **vault** automatically provisioned. Mirror tokens land in the wallet paired to your specific destination bank account. If you receive payments to multiple bank accounts, each account has its own wallet — the tokens for each are tracked separately.

### Recovery

- The wallet is custodied by KoreNet's KMA layer with hardware-security-module-backed key material.
- You authenticate via your existing KoreID identity and any LICK-signed actions you initiate.
- You can recover access through KoreID's standard recovery process — the tokens are never tied to a specific device.

You never need to manage a private key, seed phrase, or any other wallet artifact. If you want to bring your own wallet (e.g. a vault-paired hardware wallet), KMA supports that too.

---

## Safety and backing

Every mirror token in circulation is backed by **at least one** of these on a 1:1 basis:

1. **Tombstone fiat** at the destination bank (cash already inbound, just not yet your spendable balance)
2. **Citi Infinity credit line** drawn on KoreNet's behalf as a short-term bridge
3. **BENJI** (Franklin Templeton's tokenised on-chain US-government money-market fund) held in **Standard Chartered** custody as treasury reserve

Backing positions are **mirrored on-chain** — Standard Chartered publishes a daily collateral mirror that anyone can verify against the live KorePaymentMirror supply.

If KoreNet's KMA service ever cannot resolve your destination bank account to a wallet (network failure, identity mismatch, etc.), the mint **aborts immediately** and the original payment is held safely off-chain — no tokens are minted to addresses no one controls.

---

## Costs

There is **no fee** to hold or burn-redeem your tokens at par. Fees only apply where you actively choose to use a paid service:

- **Network gas** for any transfer you initiate (covered by KoreNet for routine receive + redeem operations on KoreChain mainnet 7777)
- **Venue spread** if you swap to USDT/USDC (typically a few basis points)
- **Bridge cost** if you cross to Polygon / Ethereum mainnet for external use

---

## What changes for you vs traditional receiving

| | Traditional payment | KoreNet payment |
|---|---|---|
| Time until usable | Hours to days | **Seconds** |
| Visible while pending | "Inbound, pending" | Token balance + bank balance + tombstone + headroom (unified view) |
| Spendable while pending | No | **Yes** — directly, or via USDT/USDC swap |
| Recoverable if a bank link fails | Manual investigation | KoreNet KMA layer auto-recovers; mint aborts safely if resolution can't complete |
| Audit trail | Bank statement only | Statement + on-chain receipt NFT + UETR |

---

## What you do not need to do

- You do not need to install a wallet. KoreNet provisions one paired to your account.
- You do not need to learn cryptocurrency. The tokens behave like a working balance.
- You do not need to convert. If you ignore them, they burn into fiat automatically.
- You do not need to pay anything to receive or redeem at par.

---

## Where to read more

- **Full ecosystem detail** (BENJI / Standard Chartered / OKX-via-BENJIIP / Citi Infinity / FlashLoan / FlashMint / KMA / LICK): see *KoreNet Payment Mirror — Ecosystem White Paper*.
- **Technical specification**: `docs/korenet_payment_mirror.md`.
- **On-chain contract**: `KoreNet.Blockchain/contracts/KorePaymentMirror.sol`.
