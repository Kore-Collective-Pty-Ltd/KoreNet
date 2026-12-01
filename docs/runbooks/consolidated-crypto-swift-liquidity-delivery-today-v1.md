# Consolidated Runbook: Deliver Liquidity via Crypto + SWIFT (T+0)

**Runbook ID:** `RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1`  
**Risk:** CRITICAL  
**Confirmation phrase (exact):** `CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1`  
**Correlation alias:** `SOV-LIQUIDITY-CRYPTO-SWIFT-TODAY-V1`

Single operator path to move **spendable liquidity** out of the sovereign stack for urgent obligations. Covers **fiat SWIFT/nostro** (primary for bank payments) and **on-chain crypto** (exchange / corridor / bridge settlement) as parallel lanes — not substitutes for each other.

> **Hard rule:** Bridge tokens (`kETH`, `kKUSD`, KMIRROR) are **not** SWIFT-spendable. Urgent SWIFT requires **nostro / M1 cleared balance** on a live correspondent rail. Crypto lanes fund exchange wallets or on-chain corridors only.

---

## 0. Operator decision matrix

| Need | Use lane | Do **not** use |
|------|----------|----------------|
| Urgent outbound **SWIFT / Fedwire / RTGS** to a bank beneficiary | **Lane B — SWIFT / nostro** | kETH, kKUSD, KMIRROR, bridge escrow `PENDING_CALLER_LOCK` |
| **Native ETH / USDT** at an exchange (e.g. Binance) | **Lane A — Crypto** (USDC deposit + atomic swap, or liquidity-bridge USDT) | Expecting `mintFromLock` kETH to credit as native ETH on Binance |
| KoreChain ? mainnet **USDC** for swap gas | **Lane A.2 — KUSD bridge** | kKUSD on treasury (no Uniswap pool; not USDC) |
| Policy / corridor **arming only** (no funds move) | `sovereign-liquidity-production-deploy-v1` | This runbook — that runbook does not release nostro |

**Current posture (2026-06-15):**

| Asset / account | Balance (last verified) | Implication |
|-----------------|-------------------------|-------------|
| Treasury `0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524` | ~0 USDC, ~0.003 native ETH, 387,600 kKUSD | **Atomic swap blocked** until real USDC lands in treasury |
| Binance dest `0x189e68461cde198755291c35933a2191ac7915d0` | **1,000 kETH** (wrapped ERC-20) | Not native ETH; Binance deposit credit requires unwrap/off-ramp path |
| KoreChain operator | ~8,694 KC native ETH | Gas source for `fund_mainnet_gas_from_korechain` only |
| Live EscrowVault | `0x742489F22807ebB4C36ca6cD95c3e1C044B7B6c8` | **All lock jobs must target this vault** (not `0x655354…`) |

---

## 1. Universal prerequisites (fail-closed)

All lanes refuse execution when any gate fails.

### 1.1 PNR GO-LIVE

```bash
curl -sS "${PNR_PREFLIGHT_URL:-https://pnr.korenet.cloud}/api/v1/pnr/go-live/status" \
  -H "Authorization: Bearer ${PNR_PREFLIGHT_TOKEN:-$SENTINEL_BEARER}"
```

Require: `state == "Armed"`, `killSwitchArmed == false`.  
If HTTP **401**: set `PNR_PREFLIGHT_TOKEN` or `SENTINEL_BEARER` from Key Vault (`koreconfigsa`) before any runbook job.

### 1.2 SPENDABLE gates (sovereign liquidity)

```bash
python docs/treasury/sovereign-liquidity/scripts/spendable_gates.py \
  --evidence evidence/sovereign-liquidity
```

Require gate 9.2 **SPENDABLE** approvals sealed. Pools/corridors **CATALOGUED / ARMED** alone do not release nostro.

### 1.3 Secrets (names only — never paste values)

| Variable | Purpose |
|----------|---------|
| `SENTINEL_BEARER` / `PNR_PREFLIGHT_TOKEN` | PNR + API auth |
| `LICK_HMAC_KEY` | Evidence sealing |
| `KORENET_API_BEARER_TOKEN` | `https://api.korenet.cloud` |
| `ETHEREUM_PRIVATE_KEY` | Treasury hot wallet (atomic swap leg) |
| `OVEX_JWT_TOKEN` | Liquidity-bridge USDT (API pod secret) |

### 1.4 Confirmation phrase

Operator types at execution time:
*(mandatory: AGENTS.md confirmation gate — money movement; role: authorized
operator; resume automation: never.)*

```
CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1
```

---

## 2. Lane A — Crypto liquidity delivery

Use when the obligation is **on-chain** (exchange wallet, DeFi corridor, or native ETH/USDT/USDC transfer).

### A.1 Preflight (read-only)

```bash
# On-chain treasury snapshot (cluster job or local with RPC)
kubectl -n korenet apply -f deploy/k8s/jobs/sweep-eth-usdc-treasury-job.yaml
kubectl -n korenet wait --for=condition=complete job/sweep-eth-usdc-treasury --timeout=300s
kubectl -n korenet logs job/sweep-eth-usdc-treasury
```

Confirm: native ETH ? swap gas (~0.002 ETH), USDC ? target notional if using atomic swap.

### A.2 Path A — USDC ? native ETH (treasury hot wallet ? destination)

**When:** Treasury holds **real mainnet USDC** (not kKUSD).

1. Deposit USDC to treasury `0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524` if bridge did not credit USDC.
2. Execute production withdrawal runbook:

```bash
# Via runbook executor / cluster job
export KORENET_RUNBOOK_PARAMETERS='{"amount_eth":100,"to_address":"0x189e68461cde198755291c35933a2191ac7915d0"}'
python runbooks/RB-ETH-PRODUCTION-WITHDRAWAL-20260612.py
```

Or combined draw script (gas fund + bridge poll + swap):

```bash
kubectl -n korenet apply -f deploy/k8s/jobs/eth-draw-combined-20260615-job.yaml
```

**Whitelist:** `0x189e68461cde198755291c35933a2191ac7915d0`, `0xe905f24afb6cba5d507570adbfd77aaceca29473`.

**API surface:** `POST /api/blockchain/atomic-swap` — **USDC?ETH only** from `ETHEREUM_PRIVATE_KEY` wallet.

### A.3 Path B — KoreChain KUSD lock ? mainnet USDC (bridge leg)

**When:** KoreChain holds KUSD/KUSDv2; need mainnet USDC before swap.

| Contract | Address |
|----------|---------|
| KUSDv2 (KoreChain) | `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` |
| LockMint bridge | `0x35da1d1b55C358104EEdCA9D656B5E5c6BAd9044` |
| Live EscrowVault | `0x742489F22807ebB4C36ca6cD95c3e1C044B7B6c8` |
| kKUSD (mainnet) | `0x144319b2c2c150DC1702086ec591c171Bcd487bB` |

```bash
# Phase A+B runbook (bridge + swap)
python runbooks/RB-ETH-PRODUCTION-WITHDRAWAL-20260612.py
```

**Known failure modes:**

- KoreBridge returns `success: true` but escrow `PENDING_CALLER_LOCK` ? USDC **not** credited; relay lock against **live** vault.
- `parsed_lock None` ? wrong vault address in job ConfigMap; fix to `0x742489…`.
- **kKUSD ? USDC** — 387,600 kKUSD on treasury cannot be swapped via API.

### A.4 Path C — Liquidity-bridge ERC20 USDT (OVEX)

**When:** Large USDT to ERC20 address; OVEX withdrawal rail live.

See `docs/runbooks/liquidity-bridge-erc20-usdt.md`.

```bash
bash docs/runbooks/execute-liquidity-bridge-via-k8s.sh docs/requests/liquidity-bridge-erc20-usdt.json
```

Endpoint: `POST /api/transfer/liquidity-bridge-crypto-transfer`  
Requires: `approvedExecution: true`, signers `["bryan-maiden","general-benjii"]`, `OVEX_JWT_TOKEN` on API pods.

### A.5 Path D — KoreChain native ETH ? mainnet gas

**When:** Treasury lacks gas for swap/transfer.

```bash
python Scripts/fund_mainnet_gas_from_korechain.py
# or cluster ConfigMap job: fund-mainnet-gas-bundle
```

### A.6 Path E — kETH corridor (wrapped, not native ETH)

Lock-mint delivers **kETH** (`0xeEc6f8E8E653993880b80A530aBCB66F39B613ea`) on mainnet.  
**1,000 kETH** already at Binance dest from lock #15 — this is **not** a Binance-native ETH deposit.

`burnForUnlock` releases on **KoreChain**, not mainnet fiat/SWIFT.

---

## 3. Lane B — SWIFT / nostro liquidity delivery

Use for **bank beneficiaries**, payroll funding nostro, correspondent payments, GPI tracking.

### B.1 Preflight

```bash
# Nostro / spendable probe (API)
curl -sS "${KORENET_API_BASE:-https://api.korenet.cloud}/api/v1/nostro/accounts" \
  -H "Authorization: Bearer ${KORENET_API_BEARER_TOKEN}"

# Corridor-specific (Wells Fargo RMA example)
# config/runbooks/rb-swift-rma-wells-fargo-us-bank-001.yaml
```

Confirm: `AVAILABLE_SPENDABLE` or cleared nostro balance ? payment amount **per funding bank confirmation** (MT950 / bank portal — not PoF PDF alone).

### B.2 SWIFT MT103 / ISO 20022 pacs.008

| Rail | Module / endpoint |
|------|-------------------|
| International SWIFT | `korenet_infrastructure.banking_rails.international_connector` |
| API Swift | `KoreNet.API` ? `SwiftController` |
| Wells Fargo RMA | `runbooks/RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001.py` |
| ZAR PayShap | `KoreNet.API/Services/PayShapService.cs` |

**Operator sequence:**

1. Reserve treasury / nostro balance for instruction amount + charges.
2. Build payment instruction (beneficiary BIC/IBAN, value date T+0, purpose code).
3. Submit via governed API or runbook executor with lane-specific confirmation phrase.
4. Record UETR / `bankAck` in evidence pack.
5. Refresh GPI recon: `Scripts/refresh_emergency_payroll_swift_gpi_recon.py` (pattern applies to any SWIFT leg).

### B.3 Nostro funding deposit (when nostro is short)

If liquidity pools are armed but nostro is empty:

1. Execute **real** funding transfer from activated treasury account (bank-confirmed).
2. Post GL: `POST /api/ledger/post`, `POST /api/posting/apply`.
3. Promote customer-visible M1 only **after** settlement confirms (see payroll runbook).

**Do not** substitute KMIRROR or bridge token mint for nostro credit.

---

## 4. Recommended T+0 execution order (urgent SWIFT + optional crypto)

```mermaid
flowchart TD
  P0[Phase 0: PNR Armed + SPENDABLE gates] --> DEC{Obligation type?}
  DEC -->|Bank / SWIFT| B[Lane B: Nostro check ? MT103/pacs.008]
  DEC -->|Exchange / on-chain| A[Lane A: USDC path or liquidity-bridge USDT]
  B --> V[Verify bankAck / MT910 / GPI]
  A --> V2[Verify on-chain receipt + tx hash]
  V --> E[Seal LICK evidence + Teams alert]
  V2 --> E
```

| Step | Action | Owner |
|------|--------|-------|
| 1 | PNR + spendable_gates green | Operator |
| 2 | Confirm nostro spendable for SWIFT amount | Treasurer |
| 3 | If SWIFT: submit payment runbook / API | Operator |
| 4 | If crypto needed in parallel: fund USDC ? atomic swap **or** OVEX USDT bridge | Operator |
| 5 | Record evidence under `evidence/sovereign-liquidity/` + `deployments/sovereign_evidence/` | Scribe |
| 6 | Post Teams ops alert with `correlationId` | Operator — automation-gap: governed-executor Teams routing already emits the alert when this run is dispatched via `runbooks_execute`; the manual post is retained for the operator-script lane — blocked on executor registration of this consolidated runbook |

---

## 5. Cluster execution (AKS `akskoreneet` / `korenet`)

```bash
az aks get-credentials -g <rg> -n akskoreneet
kubectl config set-context --current --namespace=korenet

# Example: ETH draw pipeline
kubectl apply -f deploy/k8s/jobs/eth-draw-combined-20260615-job.yaml
kubectl logs -f job/eth-draw-combined-20260615

# Example: USDC sweep / balance probe
kubectl apply -f deploy/k8s/jobs/sweep-eth-usdc-treasury-job.yaml
```

Ensure job ConfigMaps use:

- `KORECHAIN_ESCROW_VAULT=0x742489F22807ebB4C36ca6cD95c3e1C044B7B6c8`
- `PNR_PREFLIGHT_URL=http://koreops-pnr.korenet.svc.cluster.local`
- `SENTINEL_BEARER` or `PNR_PREFLIGHT_TOKEN` from secret ref

---

## 6. MCP / runbook executor

```text
runbooks.execute({
  runbookId: "RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1",
  confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1",
  correlationId: "SOV-LIQUIDITY-CRYPTO-SWIFT-TODAY-V1",
  parameters: {
    lane: "SWIFT" | "CRYPTO" | "BOTH",
    swiftRunbookId: "RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001",
    cryptoRunbookId: "RB-ETH-PRODUCTION-WITHDRAWAL-20260612",
    amount: "<decimal>",
    currency: "USD",
    toAddress: "0x...",
    beneficiaryRef: "<SWIFT beneficiary id>"
  }
})
```

PNR preflight runs before confirmation phrase acceptance (fail-closed per `AGENTS.md`).

---

## 7. Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| PNR 401 on cluster job | Missing bearer on preflight GET | Mount `SENTINEL_BEARER` / `PNR_PREFLIGHT_TOKEN` |
| 0 USDC after bridge poll | Escrow not completed / wrong vault | Relay lock on `0x742489…`; verify KoreBridge escrow state |
| Swap API 400 | No USDC in treasury wallet | Deposit real USDC or complete bridge to USDC |
| kKUSD on treasury | Minted wrapper, no Uniswap pool | Bridge KUSD?USDC leg first |
| SWIFT rejected | Nostro not funded / RMA not armed | Fund nostro; run Wells RMA runbook prerequisites |
| Binance shows no ETH | kETH is ERC-20 wrapper | Off-ramp or swap kETH — not a native deposit |

---

## 8. Related runbooks

| ID | Purpose |
|----|---------|
| `RB-ETH-PRODUCTION-WITHDRAWAL-20260612` | KUSD bridge + USDC?ETH swap |
| `sovereign-liquidity-production-deploy-v1` | Corridor/pool arming + SPENDABLE gates |
| `RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001` | Wells Fargo SWIFT RMA corridor |
| `docs/runbooks/liquidity-bridge-erc20-usdt.md` | OVEX USDT liquidity bridge |
| `RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001` | IOLTA sovereign payout (fiat) |

---

## 9. Evidence outputs

| Path | Content |
|------|---------|
| `evidence/sovereign-liquidity/` | SPENDABLE gate reports, LICK seals |
| `deployments/sovereign_evidence/` | Per-run corridor packs |
| `bofa_mlg_iolta_*/` | IOLTA journal evidence (if fiat leg used) |

**Audit:** Every execution publishes structured JSON with `correlationId` to `korenet-infrastructure-errors` on failure.
