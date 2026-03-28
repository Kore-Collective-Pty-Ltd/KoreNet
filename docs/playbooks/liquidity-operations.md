# Liquidity Operations Playbook

## Kore Asset Lifecycle Platform — Version 77777.7.7

### Overview

This playbook defines all liquidity operations for assets managed by the Kore Asset Lifecycle Platform. All operations must be signed, policy-checked, logged, and reversible where safe.

---

### 1. Liquidity States

```
PRE_LIQUID → SEEDING → LIMITED_LIQUID → FULL_LIQUID → RESTRICTED → DRAINING → DISSOLVED
```

| State | Description |
|-------|-------------|
| PRE_LIQUID | Liquidity profile initialized, no liquidity available |
| SEEDING | Initial liquidity being injected |
| LIMITED_LIQUID | Partial liquidity available, restrictions may apply |
| FULL_LIQUID | Full liquidity available for all operations |
| RESTRICTED | Liquidity restricted due to risk, compliance, or policy |
| DRAINING | Liquidity being withdrawn, dissolution in progress |
| DISSOLVED | All liquidity removed, asset dissolved |

---

### 2. Liquidity Sources

| Source | Description |
|--------|-------------|
| TREASURY_SEED | Initial seed from treasury |
| COLLATERAL_MINT | Minted against collateral |
| MARKET_MAKING | Generated through market making activities |
| SOVEREIGN_ALLOCATION | Allocated by sovereign entity |
| CLEARING_USAGE | Generated through clearing operations |
| SETTLEMENT_FLOW | Inflows from settlement rails |
| LIQUIDITY_POOLS | From managed liquidity pools |
| AUTOMATED_ROUTING | Auto-routed from other sources |
| MONETISATION | Generated through monetisation activities |

---

### 3. Operations

#### 3.1 MINT
- **Description:** Create new supply and add to available liquidity
- **Required Approvers:** Issuer + Compliance
- **Reversible:** No (use BURN to reverse)
- **Rate Limited:** Yes
- **Audit:** Full evidence hash, immutable log

#### 3.2 BURN
- **Description:** Destroy supply and remove from available liquidity
- **Required Approvers:** Issuer + Compliance + Risk
- **Reversible:** No (irreversible)
- **Validation:** Available liquidity must be sufficient
- **Audit:** Full evidence hash, immutable log

#### 3.3 TRANSFER
- **Description:** Move liquidity between pools or entities
- **Required Approvers:** TreasuryOps
- **Reversible:** Yes
- **Validation:** Available liquidity must be sufficient

#### 3.4 FREEZE
- **Description:** Lock liquidity, making it unavailable for operations
- **Required Approvers:** Compliance + Risk + Security
- **Reversible:** Yes (via UNLOCK)
- **Effect:** Moves amount from available to frozen

#### 3.5 THROTTLE
- **Description:** Restrict liquidity throughput
- **Required Approvers:** Risk + TreasuryOps
- **Reversible:** Yes (via UNLOCK)
- **Effect:** Moves amount from available to throttled

#### 3.6 UNLOCK
- **Description:** Release frozen or throttled liquidity
- **Required Approvers:** Compliance + Risk
- **Reversible:** N/A
- **Effect:** Moves amount from frozen/throttled back to available

#### 3.7 REBALANCE
- **Description:** Recalculate available liquidity based on total, frozen, and throttled
- **Required Approvers:** TreasuryOps
- **Reversible:** N/A
- **Effect:** Sets available = total - frozen - throttled

---

### 4. Throttle Policy

Default throttle configuration:
- Max mint per hour: 1,000,000
- Max burn per hour: 500,000
- Cooldown between operations: 15 minutes

Policies are configurable per asset and stored in the liquidity profile.

---

### 5. Rebalance Policy

Default rebalance configuration:
- Auto-rebalance: Enabled
- Rebalance threshold: 10% deviation
- Rebalance frequency: Hourly

---

### 6. Risk-Driven Automatic Controls

| Risk Tier | Automatic Action |
|-----------|-----------------|
| High (31-50) | Throttle liquidity |
| Critical (0-30) | Freeze asset |
| Critical sustained (3+ in 24h) | Force dissolution review |

---

### 7. Monitoring

Continuous monitoring tracks:
- Supply drift (threshold: 1%)
- Transfer spikes (threshold: 100 ops/hour)
- Redemption pressure (threshold: 30% frozen)
- Liquidity imbalance (threshold: 20% available)
- Settlement failures
- Ledger divergence

Auto-actions: pause transfers, suspend minting, alert ops, escalate incident, restrict asset tier.

---

### 8. Reporting

Available report types:
- **SUPPLY** — Total supply, circulating, frozen, mint/burn activity
- **LIQUIDITY** — Liquidity state, available/frozen/throttled, operation breakdown
- **SETTLEMENT_VOLUME** — Transfer count and volume
- **CIRCULATION** — Supply distribution and circulation ratio
- **COMPLIANCE_EXPORT** — Audit entries, state transitions, risk evaluations
- **AUDIT_TRAIL** — Complete immutable audit log

Subscription types: SCHEDULED, THRESHOLD_ALERT, API_FEED.

---

### 9. API Endpoints

```
POST /api/AssetLifecycle/{assetId}/liquidity/initialize
POST /api/AssetLifecycle/{assetId}/liquidity/operate
POST /api/AssetLifecycle/{assetId}/liquidity/transition
```

#### Operate Request Body
```json
{
  "operation": "MINT|BURN|TRANSFER|FREEZE|THROTTLE|UNLOCK|REBALANCE",
  "amount": 1000000,
  "source": "TREASURY_SEED",
  "actorRole": "Issuer",
  "signatureHash": "<hmac-sha256-signature>"
}
```

All operations require a valid `signatureHash`. Operations without signatures are rejected.
