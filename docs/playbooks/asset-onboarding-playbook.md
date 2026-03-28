# Asset Onboarding Playbook

## Kore Asset Lifecycle Platform — Version 77777.7.7

### Overview

This playbook defines the complete process for onboarding a new asset into the Kore Asset Lifecycle Platform. Every asset must pass through the full lifecycle pipeline before becoming ACTIVE.

---

### 1. Asset Lifecycle States

```
DRAFT → SUBMITTED → VALIDATING → UNDER_REVIEW → NEGOTIATING → APPROVED →
ISSUANCE_READY → INTEGRATING → VERIFYING → ACTIVE → RESTRICTED → DRAINING →
DISSOLVED → ARCHIVED
```

**Failure States:** REJECTED, ON_HOLD, ROLLED_BACK, SUSPENDED

All transitions are policy-validated and audit-logged with SHA-256 evidence hashes and 2555-day (7-year) retention.

---

### 2. Supported Asset Types

| Type | Class Options |
|------|--------------|
| FIAT | REGULATED, STANDARD |
| TOKENIZED_DEPOSIT | REGULATED |
| STABLECOIN | REGULATED, RESTRICTED |
| SECURITY_TOKEN | REGULATED |
| COMMODITY_TOKEN | REGULATED, RESTRICTED |
| REAL_WORLD_ASSET | REGULATED, RESTRICTED |
| NFT | STANDARD, EXPERIMENTAL |
| DERIVATIVE | REGULATED |
| INTERNAL_CREDIT | STANDARD |
| REWARD_POINT | STANDARD, EXPERIMENTAL |

**Asset Classes:** REGULATED, RESTRICTED, STANDARD, EXPERIMENTAL

---

### 3. Onboarding Submission Requirements

All fields are mandatory unless noted:

- **Asset name + symbol**
- **Asset type + class**
- **Issuer entity ID** (KoreID format)
- **Jurisdiction(s)** (at least one)
- **Custody model** (self-custody, third-party, hybrid)
- **Issuance model** (fixed, elastic, programmatic)
- **Redemption model** (on-demand, scheduled, conditional)
- **Supply policy** (capped, uncapped, algorithmic)
- **Transfer rules** (permissioned, open, restricted)
- **Risk declaration**
- **Legal documentation**
- **Reserve proof** (required for backed assets: STABLECOIN, TOKENIZED_DEPOSIT, COMMODITY_TOKEN, REAL_WORLD_ASSET, SECURITY_TOKEN)
- **Compliance disclosures**
- **Requested capabilities** (at least one)
- **Target platforms** (KoreNet / KoreNation)

**Incomplete submissions are automatically rejected.**

---

### 4. Validation Process

After submission, the system validates:

1. Asset type is in the supported list
2. Asset class is valid
3. Issuer entity ID exists and is active
4. At least one jurisdiction is specified
5. Custody model is defined
6. Issuance model is defined
7. Supply policy is defined
8. Legal documentation is provided
9. Compliance disclosures are provided
10. Reserve proof is provided (for backed asset types)

Validation results are stored and the application transitions to VALIDATED or VALIDATION_FAILED.

---

### 5. Capability Negotiation (Mandatory)

Before provisioning, every asset must negotiate capabilities:

**Negotiated Items:**
- Settlement rails required (Blockchain 5s, Fedwire 5min, SWIFT 1hr, SEPA 10min)
- Ledger requirements (reconciliation frequency, audit retention)
- Reporting obligations (supply, liquidity, settlement, compliance)
- Compliance controls (KYC, AML, FATF, Basel III, sanctions screening)
- Monitoring controls (supply drift, transfer spikes, redemption pressure)
- Liquidity features (mint, burn, transfer, freeze, throttle, rebalance, unlock)
- Monetisation permissions (collateralisation, repo, leasing, financing, derivatives, yield)
- Transfer permissions (vault-to-vault, cross-platform, cross-jurisdiction, P2P)

**Output (must be signed):**
- `capability_contract.json`
- `upgrade_roadmap.json`
- `risk_report.json`

---

### 6. Approval Workflow

| Action | Required Approvers |
|--------|-------------------|
| Mint | Issuer + Compliance |
| Burn | Issuer + Compliance + Risk |
| Transfer Liquidity | TreasuryOps |
| Enable Monetisation | Risk + Compliance |
| Dissolve | Compliance + Security |

---

### 7. Integration Provisioning

All assets must integrate with:
- Universal Ledger
- Settlement Rails
- Reporting Engine
- Monitoring
- Reconciliation Engine
- Anomaly Detection

All integrations support: replay, idempotency, tracing, failover.

---

### 8. Go-Live Gate

Asset may only become ACTIVE if ALL checks pass:

- [ ] Capability contract signed
- [ ] Liquidity validated
- [ ] Monitoring active
- [ ] Reporting working
- [ ] Integrations verified
- [ ] Policies satisfied
- [ ] Rollback tested

---

### 9. Risk Engine

Continuous risk scoring (0-100) based on 8 factors:
- Volatility, Liquidity Depth, Settlement Reliability, Redemption Pressure
- Anomaly Signals, Jurisdiction Risk, Compliance Flags, Issuer Health

| Score | Tier | Action |
|-------|------|--------|
| 0-30 | Critical | Freeze asset |
| 31-50 | High | Throttle liquidity |
| 51-70 | Moderate | Close monitoring |
| 71-85 | Stable | Standard monitoring |
| 86-100 | Prime | Minimal monitoring |

Sustained critical scores trigger forced dissolution review.

---

### 10. Dissolution Procedures

Three modes:

1. **LICK Dissolution** — 16 forced operations (GFO protocol), threshold signatures required, irreversible. Final three tail-operations: FORCED_INDEX_RESET (op 14), FORCED_NODE_RECALIBRATE (op 15), FORCED_FINALIZE (op 16).
2. **Transfer Dissolution** — Migrate balances to target asset, swap/replace asset.
3. **Scheduled Dissolution** — Expiry-driven lifecycle end.

---

### 11. Emergency Controls

- Pause transfers (auto-triggered by transfer spikes)
- Suspend minting (auto-triggered by supply drift)
- Freeze asset (auto-triggered by critical risk score)
- Escalate incident (auto-triggered by emergency severity)
- Restrict asset tier (auto-triggered by monitoring alerts)
- Force dissolution review (auto-triggered by sustained critical risk)

---

### 12. Security Requirements

- mTLS for all APIs
- Signed payloads for all operations
- JWT validity policies
- HSM/KMS signing for regulated assets
- IP allowlists
- Rate limits for mint/burn operations
- Immutable audit logs with 7-year retention (2555 days)

---

### 13. API Endpoints

All endpoints require JWT Bearer authentication.

```
POST /api/AssetLifecycle/onboard
POST /api/AssetLifecycle/onboard/{applicationId}/validate
POST /api/AssetLifecycle/onboard/{applicationId}/review
POST /api/AssetLifecycle/{assetId}/negotiate-capabilities
POST /api/AssetLifecycle/capability-contracts/{contractId}/sign
POST /api/AssetLifecycle/{assetId}/liquidity/initialize
POST /api/AssetLifecycle/{assetId}/liquidity/operate
POST /api/AssetLifecycle/{assetId}/dissolve
POST /api/AssetLifecycle/{assetId}/tokenise
POST /api/AssetLifecycle/{assetId}/monetise
POST /api/AssetLifecycle/{assetId}/risk/evaluate
POST /api/AssetLifecycle/{assetId}/integrations/provision
POST /api/AssetLifecycle/{assetId}/go-live/evaluate
POST /api/AssetLifecycle/{assetId}/go-live/activate
POST /api/AssetLifecycle/{assetId}/reports/generate
POST /api/AssetLifecycle/{assetId}/monitor/evaluate
```
