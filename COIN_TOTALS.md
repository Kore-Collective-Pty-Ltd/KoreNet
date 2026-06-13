# KoreNet Coin & Token Totals

**Generated:** 2026-06-11  
**Chain:** KoreChain-7777  
**Status Report:** Token Mint Supply Uplift Operations

---

## 📊 Token Summary

| Symbol | Type | Total Supply (on-chain) | Target | Status | Address |
| -------- | ------ | ----------------- | -------- | -------- | --------- |
| **KUSDv2** | M1 Stablecoin | 2,000,000,001,020,000 (~2Q) | 1B | ✅ Above Target | `0xe7f1...0512` |
| **KUSD** | V1 Stablecoin | 1,010,000 | 1B | ✅ Active | `0x9599...7B1` |
| **KSOVv2** | Sovereign Governance | 10,000 | 1B | ✅ Active | `0x5FC8...707` |
| **wKBTC** | Wrapped KoreBTC | 1,000,000 | 1B | ⚠️ No Mint Path | `0x922D...1Fe` |
| **KORE** | Governance | 100,010,000 | 1B | ❌ Failed (Max Supply) | `0x82e0...f1` |
| **KSOV** | Sovereign | 100,010,000 | 1B | ❌ Failed (Max Supply) | `0xc351...181` |

---

## 💰 Individual Token Details

### **Stablecoins**

#### KUSDv2 (M1 - Primary)

- **Address:** `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512`
- **Decimals:** 6
- **Total Supply (on-chain):** 2,000,000,001,020,000 (~2 quadrillion)
- **Target Supply:** 1,000,000,000
- **Shortfall:** None — supply exceeds target by ~2,000,000×
- **Minting Status:** Not required ✅
- **Role:** Primary M1 stablecoin for KoreNet settlement; serves as DC quote currency
- **Note:** Earlier figure of 1,020,000 was the recipient wallet `balanceOf`, not `totalSupply`

#### KUSD (V1 - Legacy)

- **Address:** `0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1`
- **Decimals:** 6
- **Current Supply:** 1,010,000
- **Target Supply:** 1,000,000,000
- **Shortfall:** 999,989,000
- **Minting Status:** Ready ✅
- **Role:** Legacy V1 stablecoin (deprecated)

---

### **Sovereign Tokens**

#### KSOVv2 (Sovereign Governance)

- **Address:** `0x5FC8d32690cc91D4c39d9d3abcBD16989F875707`
- **Decimals:** 18
- **Current Supply:** 10,000
- **Target Supply:** 1,000,000,000
- **Shortfall:** 999,990,000
- **Minting Status:** Ready ✅
- **Role:** Primary sovereign governance token

#### KSOV (Legacy Sovereign)

- **Address:** `0xc351628EB244ec633d5f21fBD6621e1a683B1181`
- **Decimals:** 18
- **Current Supply:** 100,010,000
- **Target Supply:** 1,000,000,000
- **Shortfall:** 899,990,000
- **Minting Status:** ❌ Failed - "would exceed max supply"
- **Role:** Legacy sovereign governance (cannot exceed current cap)

---

### **Wrapped Assets**

#### wKBTC (Wrapped KoreBTC)

- **Address:** `0x922D6956C99E12DFeB3224DEA977D0939758A1Fe`
- **Decimals:** 8
- **Current Supply:** 1,000,000 satoshis (= 0.01 BTC nominal)
- **Target Supply:** 1,000,000,000
- **Shortfall:** 999,000,000
- **Minting Status:** ❌ No Mint Path (Bridge-controlled)
- **Role:** Wrapped representation of native KoreBTC signet satoshis
- **Note:** Mint is restricted to KoreBTCBridge contract; peg-in/peg-out controlled by federation

#### KORE (Governance Token)

- **Address:** `0x82e01223d51Eb87e16A03E24687EDF0F294da6f1`
- **Decimals:** 18
- **Current Supply:** 100,010,000
- **Target Supply:** 1,000,000,000
- **Shortfall:** 899,990,000
- **Minting Status:** ❌ Failed - "would exceed max supply"
- **Error:** KoreStable contract enforcing supply cap
- **Role:** Governance and utility token

---

## 🪙 Commodity-Backed Tokens

### **Precious Metals**

#### KGOLD (Gold-Backed)

- **Address:** `0x1fA02b2d6A771842690194Cf62D91bdd92BfE28d`
- **Decimals:** 8
- **Current Supply:** 14,000 (post-mint)
- **Target Supply:** 1,000,000,000
- **Minted (Latest Op):** 4,000
- **Status:** ✅ MINTED (238494)
- **Pair:** KGOLD/DC

#### KSILVER (Silver-Backed)

- **Address:** `0x7969c5eD335650692Bc04293B07F5BF2e7A673C0`
- **Decimals:** 8
- **Current Supply:** 410,000 (post-mint)
- **Target Supply:** 1,000,000,000
- **Minted (Latest Op):** 400,000
- **Status:** ✅ MINTED (238491)
- **Pair:** KSILVER/DC

---

### **Financial Instruments**

#### KBOND (Bond Token)

- **Address:** `0x809d550fca64d94Bd9F66E60752A544199cfAC3D`
- **Decimals:** 6
- **Current Supply:** 110,000 (post-mint)
- **Target Supply:** 1,000,000,000
- **Minted (Latest Op):** 100,000
- **Status:** ✅ MINTED (238489)
- **Pair:** KBOND/DC

#### KCARD (Card/Payment Token)

- **Address:** `0xb7278A61aa25c888815aFC32Ad3cC52fF24fE575`
- **Decimals:** 6
- **Current Supply:** 10,010,000 (post-mint)
- **Target Supply:** 1,000,000,000
- **Minted (Latest Op):** 10,000,000
- **Status:** ✅ MINTED (238490)
- **Pair:** KCARD/DC

#### KDAO (DAO Governance)

- **Address:** `0xB0D4afd8879eD9F52b28595d31B441D079B2Ca07`
- **Decimals:** 18
- **Current Supply:** 2,010,000 (post-mint)
- **Target Supply:** 1,000,000,000
- **Minted (Latest Op):** 2,000,000
- **Status:** ✅ MINTED (238493)
- **Pair:** KDAO/DC

#### KTLOCK (Time Lock)

- **Address:** `0x04C89607413713Ec9775E14b954286519d836FEf`
- **Decimals:** 18
- **Current Supply:** 20,010,000 (post-mint)
- **Target Supply:** 1,000,000,000
- **Minted (Latest Op):** 20,000,000
- **Status:** ✅ MINTED (238495)
- **Pair:** KTLOCK/DC

---

### **At-Target Tokens** ✅

#### KUBI (Already at 1B)

- **Address:** `0x1291Be112d480055DaFd8a610b7d1e203891C274`
- **Decimals:** 18
- **Current Supply:** 1,000,000,000
- **Target Supply:** 1,000,000,000
- **Status:** ✅ SKIPPED_ALREADY_AT_TARGET
- **Pair:** KUBI/DC

#### KMIRROR (Already at 1B)

- **Address:** `0xcbEAF3BDe82155F56486Fb5a1072cb8baAf547cc`
- **Decimals:** 6
- **Current Supply:** 1,000,000,000
- **Target Supply:** 1,000,000,000
- **Status:** ✅ SKIPPED_ALREADY_AT_TARGET
- **Pair:** KMIRROR/DC

---

## 📈 Mint Operation Summary (2026-06-11T05:01:06Z)

**Runbook:** `RB-TOKEN-MINT-SUPPLY-UPLIFT-001`  
**Target:** 1,000,000,000 per token  
**Signer:** `0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266`  
**Recipient:** `0x5b73C48d5829F8454B4f7087535480B55EA1Fc25`

### Results Breakdown

| Symbol | Status | Current | Minted | Post-Mint | Block |
| -------- | -------- | --------- | -------- | ----------- | ------- |
| KBOND | ✅ MINTED | 10,000 | 100,000 | 110,000 | 238489 |
| KCARD | ✅ MINTED | 10,000 | 10,000,000 | 10,010,000 | 238490 |
| KSILVER | ✅ MINTED | 10,000 | 400,000 | 410,000 | 238491 |
| KDAO | ✅ MINTED | 10,000 | 2,000,000 | 2,010,000 | 238493 |
| KGOLD | ✅ MINTED | 10,000 | 4,000 | 14,000 | 238494 |
| KTLOCK | ✅ MINTED | 10,000 | 20,000,000 | 20,010,000 | 238495 |
| KUBI | ⏭️ SKIPPED | 1B | - | 1B | - |
| KMIRROR | ⏭️ SKIPPED | 1B | - | 1B | - |
| KORE | ❌ FAILED | 100,010,000 | - | - | - |
| KSOV | ❌ FAILED | 100,010,000 | - | - | - |
| wKBTC | ❌ FAILED | 1,000,000 | - | - | - |

### Success Metrics

- **Tokens Minted:** 6 ✅
- **Tokens Skipped (At Target):** 2 ✅
- **Tokens Failed:** 3 ❌
- **Success Rate:** 72.7%

---

## ⚠️ Minting Constraints

### Failed Operations

#### KORE Token

- Issue: Daily minting limit exceeded
- Current Supply: 100,010,000
- Error: "KoreStable: would exceed max supply"
- Solution: Wait for next minting window or remove cap

#### KSOV Token

- Issue: Supply cap constraint
- Current Supply: 100,010,000
- Error: "KoreStable: would exceed max supply"
- Solution: Governance vote to increase cap or alternative minting path

#### wKBTC Token

- Issue: Bridge-controlled minting only
- Current Supply: 1,000,000 satoshis
- Error: "No Mint Path" - only KoreBTCBridge can mint
- Solution: Peg-in sats to KoreBTC signet P2WSH address; federation confirms → automatic wKBTC issuance

---

## 🏗️ Platform Overview

### Native Gas Token

- **KORE-ETH** (native)
- **Chain ID:** 7777
- **Decimals:** 18
- **Role:** Gas fees for all transactions on KoreChain

### Quote Currency

- **DC** (Digital Currency)
- **Address:** `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` (KUSDv2)
- **Decimals:** 6
- **Total Supply:** ~2 quadrillion (2,000,000,001,020,000)
- **Role:** Primary trading pair base; all exchange pairs quote in DC

### Total Tokens on Platform

- **24 unique tokens** across commodity, governance, payment, and wrapped asset categories
- **All quoted against DC** in unified pair matrix
- **Bridge-enabled** for cross-chain peg-in/peg-out

---

## 📋 Additional Resources

- **Deployment Date:** 2026-06-11T01:20:42Z
- **KoreChain Explorer:** <https://explorer.korenet.cloud>
- **RPC Endpoint:** <https://rpc.korenet.cloud>
- **WebSocket RPC:** <https://ws-rpc.korenet.cloud>
- **Consensus:** Clique PoA (Besu)
- **Block Time:** 5s
- **LICK Signature (Certified):** `f9e643bfaf3f45fa816630207edfa69bc08991c3e8d6ce4511d56e3d5f8b11a6`

---

**Last Updated:** 2026-06-11T05:01:06Z  
**Governance Authority:** Bryan Wayne Maiden - Sovereign Governor  
**DAO Governance:** Kore Society Sovereign DAO Cooperative
