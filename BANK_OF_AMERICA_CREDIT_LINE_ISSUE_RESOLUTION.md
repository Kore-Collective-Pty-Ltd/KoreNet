# Bank of America Credit Line Issue Resolution Package

## Document Information

| Field | Value |
|-------|-------|
| Document ID | BOFA-CL-ISSUE-2025-001 |
| Created | November 28, 2025 |
| Status | Active Resolution |
| Classification | Mapping/Entitlement/Onboarding Issue |
| Priority | High |

---

## Executive Summary

This document provides a comprehensive diagnosis and resolution plan for the Bank of America credit line visibility issue. The credit line is fully active within KoreNet and has been successfully broadcast to the Bank of America ULL target. However, the customer's BofA online banking portal does not display the credit facility, and the Direct Bank Registration API returns 401 Unauthorized.

**Root Issue Classification**: This is a Mapping/Entitlement/Onboarding issue, NOT a funding issue.

---

## Section 1: Diagnosis

### 1.1 Current System Status

| Component | Status | Details |
|-----------|--------|---------|
| KoreNet Credit Line | Active | Credit line is fully active and operational in KoreNet |
| ULL Broadcast | Delivered | Successfully delivered to BankOfAmerica ULL target |
| BofA Portal Visibility | Unconfirmed | Credit facility not visible in customer's online banking |
| API Response | 401 Unauthorized | Direct Bank Registration API returns authentication error |

### 1.2 Issue Classification

The 401 Unauthorized response indicates that the credit line has been broadcast but not yet attached or entitled to the customer's Bank of America account profile. This is a standard onboarding/entitlement issue that requires bank-side configuration.

### 1.3 ULL Broadcast Confirmation

The Universal Liquidity Ledger (ULL) broadcast was successfully delivered to the following targets:
- KoreNetwork
- KorePulse
- KoreGuard
- KoreRouter
- KoreSettlement
- MasterVault
- **BankOfAmerica** (Target Bank)

Reference: `Common.Fabric/Services/UniversalSettlementService.cs` - BroadcastToULLAsync method

---

## Section 2: Root Cause Analysis

### 2.1 401 Unauthorized - Possible Causes

The 401 Unauthorized response from Bank of America's Direct Bank Registration API can be attributed to one or more of the following:

1. **Bank Authentication Not Completed**
   - Bank has not authenticated the integration environment
   - OAuth/API credentials not properly configured on bank side

2. **Partner API Key Not Whitelisted**
   - KoreNet API credentials not added to Bank of America's approved partner list
   - Client ID/Secret not registered in bank's API gateway

3. **Customer Account Not Mapped to ULL Line**
   - Credit line received by bank but not linked to customer's retail/commercial account
   - Account-entry mapping not completed in bank's core banking system

4. **ULL in 'Pending Attach' State**
   - ULL received but sitting in bank's pending queue
   - Requires manual approval or automated attachment process

### 2.2 Technical Flow Analysis

```
KoreNet Credit Line Activation
         |
         v
    ULL Broadcast
         |
         v
  Bank of America ULL Target (RECEIVED)
         |
         v
  [BLOCKED] Account Attachment Required
         |
         v
  [BLOCKED] API Authorization Required
         |
         v
  Customer Portal Visibility (NOT ACHIEVED)
```

---

## Section 3: Required Fix Sequence

### Step 1: ULL Receipt Verification

**Objective**: Confirm Bank of America has received the ULL broadcast and identify current attach state.

**Required Information**:
| Field | Description |
|-------|-------------|
| ULL ID | Unique identifier for the credit line broadcast |
| Credit Line Amount | Total credit facility amount |
| Customer Full Legal Name | As registered in KoreNet |
| Receiving BofA Account Number | Customer's Bank of America account |
| BofA Attach Status | Current state: Unassigned / Pending Attach / Attached |

**Bank Action Required**: Confirm receipt of ULL and provide current attach status.

### Step 2: Account Attachment

**Objective**: Attach the credit line to the customer's Bank of America retail/commercial account.

**Bank Actions Required**:
1. Attach credit line to customer's BofA retail/commercial account
2. Assign entitlement: **DRAW-DOWN PERMISSIONS ENABLED**
3. Update account profile with credit facility details
4. Enable credit line visibility in online banking portal

### Step 3: API Authorization Fix

**Objective**: Whitelist KoreNet API credentials for credit line verification.

**Bank Actions Required**:
1. Whitelist KoreNet Client ID
2. Whitelist KoreNet Client Secret
3. Enable product-level entitlements for credit line verification
4. Authorize domain/redirect URIs for API callbacks

**KoreNet API Credentials to Whitelist**:
- Client ID: (To be provided by KoreNet operations)
- Client Secret: (To be provided securely via encrypted channel)
- Authorized Domains: `*.korenet.cloud`
- Callback URIs: `https://api.korenet.cloud/api/callbacks/bofa/*`

### Step 4: Consent Framework (If Required)

**Objective**: Re-issue customer consent token if OpenBanking/GDPR-based consent is required.

**Bank Actions Required** (if applicable):
1. Re-issue customer consent token
2. Link consent ID to credit line product
3. Validate consent scope includes credit facility access
4. Confirm consent expiration date is valid

### Step 5: Verification Test

**Objective**: Confirm successful resolution of all issues.

**Expected Results**:
| Test | Expected Result |
|------|-----------------|
| API Status | 200 OK |
| Customer Portal Status | Credit line visible and callable |
| Draw-down Test | Successful test draw-down execution |
| Balance Query | Accurate credit line balance returned |

---

## Section 4: Bank Escalation Template

### 4.1 Email Template

**Subject**: Request to Complete Credit Line Attachment & API Authorization - [Customer Name] - [ULL ID]

---

Dear Bank of America Partner Integration Team,

We confirm that the credit line is fully active in KoreNet and was successfully broadcast to Bank of America under the assigned ULL target.

**Current Status**:
- The Direct Bank Registration API returns **401 Unauthorized**
- The customer's BofA online banking portal does not display the credit facility

This indicates the credit line has not yet been attached to the customer's retail/commercial account profile.

**Required Actions**:

1. **Confirm ULL Receipt**: Please confirm receipt of the ULL broadcast and provide current attach status (Unassigned / Pending Attach / Attached).

2. **Complete Account Attachment**: Attach the credit line to the customer's BofA account and enable draw-down permissions.

3. **API Authorization**: Whitelist and authorize our API client credentials for credit line verification operations.

4. **Consent Token** (if required): Re-issue customer consent token and link to credit line product.

**Credit Line Details**:
- ULL ID: [INSERT ULL ID]
- Credit Line Amount: [INSERT AMOUNT]
- Currency: USD
- Customer Name: [INSERT CUSTOMER LEGAL NAME]
- BofA Account Number: [INSERT ACCOUNT NUMBER]

Once these steps are completed, the verification endpoint will return **200 OK** and the credit line will be callable within the customer's BofA online banking profile.

Please confirm attach status and API authorization so we may finalize activation.

Best regards,
KoreNet Operations Team
settlement.executor@korenet.vip

---

### 4.2 Escalation Contacts

| Level | Contact | Response Time |
|-------|---------|---------------|
| Level 1 | BofA Partner Integration Support | 24-48 hours |
| Level 2 | BofA API Operations Manager | 48-72 hours |
| Level 3 | BofA Institutional Banking Relationship Manager | 72-96 hours |

---

## Section 5: KoreNet Technical Reference

### 5.1 ULL Broadcast Implementation

The ULL broadcast is handled by the `UniversalSettlementService` in `Common.Fabric/Services/UniversalSettlementService.cs`:

```csharp
public async Task<ULLBroadcastResult> BroadcastToULLAsync(
    string settlementId, 
    CancellationToken ct = default)
{
    var targets = new[] 
    { 
        "KoreNetwork", 
        "KorePulse", 
        "KoreGuard", 
        "KoreRouter", 
        "KoreSettlement",
        "MasterVault"
    };
    // Broadcast to all targets including bank-specific targets
}
```

### 5.2 Credit Line Activation Flow

Reference: `activate_boc_mstar_hk_1b_usd_credit_line.py`

The credit line activation follows an 8-step workflow:
1. Register Credit Line
2. Apply Sovereign LICK Authentication
3. Apply Universal LICK Authentication
4. Register with Bank via Universal Settlement API
5. Merge with Account
6. Sync with Bank Systems
7. Broadcast to ULL
8. Generate Comprehensive Documentation

### 5.3 LICK Authentication

Credit line operations require LICK (Liquidity Infrastructure Cryptographic Keystore) authentication:
- HMAC-SHA256 signature generation
- Multi-signature validation
- Emergency override authorization (when applicable)

Reference: `Common.Fabric/Services/UniversalLickService.cs`

### 5.4 Compliance Broadcast

The ULL Compliance Broadcast Service (`Common.Fabric/ULL/ULLComplianceBroadcastService.cs`) broadcasts compliance status to:
- ULL-GLOBAL-NETWORK
- VALIDATOR-NETWORK
- COMPLIANCE-MONITORING
- REGULATORY-AUTHORITIES
- BANKING-PARTNERS
- CBDC-INTEGRATIONS

---

## Section 6: Verification Checklist

### Pre-Resolution Checklist

- [ ] ULL ID documented
- [ ] Credit line amount confirmed
- [ ] Customer legal name verified
- [ ] BofA account number confirmed
- [ ] KoreNet API credentials prepared for whitelisting

### Post-Resolution Checklist

- [ ] Bank confirms ULL receipt
- [ ] Account attachment completed
- [ ] Draw-down permissions enabled
- [ ] API credentials whitelisted
- [ ] Consent token issued (if required)
- [ ] API returns 200 OK
- [ ] Credit line visible in customer portal
- [ ] Test draw-down successful

---

## Section 7: Appendix

### A. Error Code Reference

| Error Code | Description | Resolution |
|------------|-------------|------------|
| 401 | Unauthorized - Authentication failed | Whitelist API credentials |
| 403 | Forbidden - Insufficient permissions | Enable product entitlements |
| 404 | Not Found - Credit line not attached | Complete account attachment |
| 500 | Server Error - Bank system issue | Escalate to bank operations |

### B. Related Documentation

- `Common.Fabric/ULL/UniversalLiquidityLedgerService.cs` - ULL System Implementation
- `Common.Fabric/ULL/ULLComplianceBroadcastService.cs` - Compliance Broadcast Service
- `Common.Fabric/Services/UniversalSettlementService.cs` - Settlement and ULL Broadcast
- `activate_boc_mstar_hk_1b_usd_credit_line.py` - Credit Line Activation Reference

### C. Contact Information

| Role | Contact |
|------|---------|
| KoreNet Operations | settlement.executor@korenet.vip |
| Technical Support | support@korenet.cloud |
| Authorized Signers | General Benjii, BW Maiden |

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | November 28, 2025 | KoreNet Operations | Initial documentation |

---

*This document is confidential and intended for internal use and authorized banking partners only.*
