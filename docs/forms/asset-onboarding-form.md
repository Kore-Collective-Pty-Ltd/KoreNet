# Asset Onboarding Application Form

## Kore Asset Lifecycle Platform — Version 77777.7.7

### Instructions

Complete all fields below. Incomplete applications will be automatically rejected. Fields marked with * are required for all asset types. Fields marked with ** are required only for backed asset types.

---

### Section 1: Asset Information

| Field | Value | Required |
|-------|-------|----------|
| Asset Name* | | Yes |
| Symbol* | | Yes |
| Asset Type* | FIAT / TOKENIZED_DEPOSIT / STABLECOIN / SECURITY_TOKEN / COMMODITY_TOKEN / REAL_WORLD_ASSET / NFT / DERIVATIVE / INTERNAL_CREDIT / REWARD_POINT | Yes |
| Asset Class* | REGULATED / RESTRICTED / STANDARD / EXPERIMENTAL | Yes |

---

### Section 2: Issuer Information

| Field | Value | Required |
|-------|-------|----------|
| Issuer Entity ID* | (KoreID format: KORE-ENT-XXXXXXXX-XXXX) | Yes |
| Jurisdiction(s)* | (comma-separated list, at least one) | Yes |

---

### Section 3: Operational Models

| Field | Value | Required |
|-------|-------|----------|
| Custody Model* | self-custody / third-party / hybrid | Yes |
| Issuance Model* | fixed / elastic / programmatic | Yes |
| Redemption Model* | on-demand / scheduled / conditional | Yes |
| Supply Policy* | capped / uncapped / algorithmic | Yes |
| Transfer Rules* | permissioned / open / restricted | Yes |

---

### Section 4: Risk & Compliance

| Field | Value | Required |
|-------|-------|----------|
| Risk Declaration* | | Yes |
| Legal Documentation* | (URL or document reference) | Yes |
| Reserve Proof** | (URL or document reference) | For backed assets |
| Compliance Disclosures* | | Yes |

**Backed asset types requiring reserve proof:** STABLECOIN, TOKENIZED_DEPOSIT, COMMODITY_TOKEN, REAL_WORLD_ASSET, SECURITY_TOKEN

---

### Section 5: Capabilities & Platforms

| Field | Value | Required |
|-------|-------|----------|
| Requested Capabilities* | (select all that apply) | Yes |
| Target Platforms* | KoreNet / KoreNation / Both | Yes |

**Available Capabilities:**
- [ ] Settlement (Blockchain, Fedwire, SWIFT, SEPA)
- [ ] Minting
- [ ] Burning
- [ ] Transfers (vault-to-vault, cross-platform, cross-jurisdiction)
- [ ] Monetisation (collateralisation, repo, leasing, financing, derivatives, yield)
- [ ] Reporting (supply, liquidity, settlement, compliance)
- [ ] Monitoring (supply drift, transfer spikes, anomaly detection)

---

### Section 6: API Submission

Submit this form via the Asset Lifecycle API:

```
POST /api/AssetLifecycle/onboard
Authorization: Bearer <jwt-token>
Content-Type: application/json

{
  "assetName": "Example Token",
  "symbol": "EXT",
  "assetType": "SECURITY_TOKEN",
  "assetClass": "REGULATED",
  "issuerEntityId": "KORE-ENT-12345678-ABCD",
  "jurisdictions": ["US", "UK", "ZA"],
  "custodyModel": "third-party",
  "issuanceModel": "fixed",
  "redemptionModel": "on-demand",
  "supplyPolicy": "capped",
  "transferRules": "permissioned",
  "riskDeclaration": "Low volatility regulated security token backed by real assets",
  "legalDocumentation": "https://docs.example.com/legal/ext-prospectus.pdf",
  "reserveProof": "https://docs.example.com/reserve/ext-attestation.pdf",
  "complianceDisclosures": "SEC registered, FATF compliant, Basel III aligned",
  "requestedCapabilities": ["settlement", "minting", "burning", "transfers", "reporting", "monitoring"],
  "targetPlatforms": ["KoreNet"]
}
```

---

### Post-Submission Workflow

1. **Submission** → Application validated, asset created in DRAFT state
2. **Validation** → System validates all required fields and references
3. **Review** → Compliance officer reviews and approves/rejects
4. **Capability Negotiation** → System generates capability contract, upgrade roadmap, risk report
5. **Contract Signing** → Authorized signer signs the capability contract
6. **Liquidity Initialization** → Liquidity profile created in PRE_LIQUID state
7. **Integration Provisioning** → All 6 integrations provisioned and verified
8. **Risk Evaluation** → Initial risk score calculated
9. **Go-Live Gate** → All 7 checks must pass
10. **Activation** → Asset transitions to ACTIVE state

---

### Contact

For questions about asset onboarding, contact the Asset Lifecycle team or submit a support request via the KoreNet portal.
