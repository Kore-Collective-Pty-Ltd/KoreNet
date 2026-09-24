# NCDs In Devin and in KoreNet

## Playbook for NCD Issuance, Delivery, and Documentation

This playbook documents the complete process for issuing, delivering, and documenting Negotiable Certificates of Deposit (NCDs) using Devin and KoreNet infrastructure.

---

## 1. Prerequisites

Before issuing NCDs, ensure the following are in place:

- Access to KoreNet repository (`Kore-Collective-Pty-Ltd/KoreNet`)
- Azure credentials for Key Vault access (koreconfigsa)
- LICK HMAC key for authentication
- Valid ISINs from the KoreNet ISIN registry
- Beneficiary banking details (account numbers, SWIFT codes, branch codes)

---

## 2. NCD Certificate Types

### 2.1 Immediately Callable NCDs (Zero Coupon)
- Interest Rate: 0%
- Holder can demand immediate repayment at any time
- Governing Law: England and Wales (or Republic of South Africa for ZAR)
- Template: `templates/ncd-immediately-callable.json`

### 2.2 Coupon-Bearing NCDs
- Interest Rate: As specified (e.g., 5% per annum)
- Fixed term with interest payments
- Template: `templates/ncd-coupon-bearing.json`

### 2.3 Zero-Coupon NCDs (Non-Callable)
- Interest Rate: 0%
- Bullet payment at maturity
- Template: `templates/ncd-zero-coupon.json`

---

## 3. Tranche Standard

**All NCDs must be issued in tranches of EUR/USD/ZAR 500,000,000 (500 Million) face value.**

If the total issuance amount exceeds 500M:
- Break into multiple 500M tranches
- Each tranche gets its own certificate number and ISIN
- Register each tranche separately on Clearstream

Example:
- 1.5B EUR issuance = 3 x 500M EUR tranches
- 2B USD issuance = 4 x 500M USD tranches

---

## 4. ISIN Assignment

ISINs must be sourced from the KoreNet ISIN registry. Never use placeholder ISINs.

Location: `NCD_Issuance_Orchestrator_Pack/examples/ncd_certificates/`

ISIN Format:
- Country Code (2 chars) + NSIN (9 chars) + Check Digit (1 char)
- Example: `PH3CC2620DA1` (Philippines), `ZA7246B88306` (South Africa)

---

## 5. Delivery Methods

### 5.1 Primary: Clearstream MT542
All NCDs must be registered with Clearstream and delivered via SWIFT MT542 (Deliver Free).

```
Clearstream Banking S.A.
42 Avenue JF Kennedy
L-1855 Luxembourg
SWIFT: CABLZAJJ
```

### 5.2 Fallback: Intrabank Book Entry
If Clearstream delivery fails, use intrabank book entry through the issuing bank's treasury.

### 5.3 Secondary Fallback: SWIFT MT540
If intrabank fails, use SWIFT MT540 (Receive Free) through correspondent banking.

### 5.4 KoreNet Intrabank Delivery
If Logic App fails, deliver intrabank through KoreNet in Devin:
1. Execute via KoreNet API endpoint
2. Use LICK authentication with all tiers
3. Capture delivery confirmation and transaction ID

---

## 6. LICK Authentication Tiers

All NCD operations must use ALL LICK authentication tiers:

| Level | Tier Name | Description |
|-------|-----------|-------------|
| 1 | standard | Standard LICK with HMAC-SHA256 |
| 2 | uv | Universal Visibility LICK with real-time tracking |
| 3 | omniView | OmniView LICK with cross-layer visibility |
| 4 | omegaCelestial | Omega-Celestial sovereign-level LICK |
| 5 | omegaUltraPrimeInfinity | Enhanced sovereign tier with military-grade security |
| 6 | sovereign | Zero-trust LICK with primeval audit |
| 7 | liquidity | Liquidity bridge LICK for crypto movement |
| 8 | settlement | Universal settlement LICK with T+0 support |
| 9 | celestialSovereignQuantum | Celestial Sovereign Quantum Authentication |
| 10 | totality | Totality LICK - Complete system coverage |
| 11 | imax | IMAX LICK - Maximum visibility integration |
| 12 | omniVision | OmniVision GodMode LICK - Full omniversal visibility |

---

## 7. NCD Issuance Process

### Step 1: Create NCD Certificate JSON
```bash
# Location
/home/ubuntu/repos/KoreNet/NCD_Issuance_Orchestrator_Pack/examples/ncd_certificates/

# Required fields
- ISSUING_BANK_LEGAL_NAME (e.g., "HSBC Bank plc")
- ISSUING_BANK_ADDRESS (full address)
- ISSUING_BANK_SWIFT_BIC
- DELIVERY_BANK_LEGAL_NAME (if different from issuer)
- DELIVERY_BANK_ADDRESS
- DELIVERY_BANK_SWIFT_BIC
- DELIVERY_METHOD: "CLEARSTREAM_MT542"
- PRIMARY_BENEFICIARY_NAME
- PRIMARY_BENEFICIARY_ACCOUNT_OR_CUSTODY
- COMMON_ISIN (from ISIN registry)
- PRINCIPAL_AMOUNT
- CERTIFICATE_TYPE: "IMMEDIATELY_CALLABLE"
```

### Step 2: Execute NCD Delivery via Logic App
```bash
# Logic App endpoint
https://prod-90.eastus.logic.azure.com/workflows/...

# If Logic App fails (401/SAS expired), use KoreNet intrabank delivery
```

### Step 3: Execute Immediate Call (for Immediately Callable NCDs)
```bash
# Run with all LICK tiers
python3 scripts/execute_ncd_call_with_lick.py --ncd-file <path> --all-tiers
```

### Step 4: Run GFO Visibility
```bash
# Global Financial Operations visibility sweep
# Monitors: KoreNet Core, Sentinel Monitor, OmniVision GodMode, Treasury Operations, Compliance Engine
```

### Step 5: Orchestrate Ledger Sync
```bash
# Sync across all ledgers:
# KoreLedger, CoreLedger, ULL, UAL, UBL, KoreChain, MasterVault, OmniVision, gBCC
```

### Step 6: Generate Documentation Pack
```bash
python3 scripts/generate_comprehensive_ncd_pack.py
```

---

## 8. Documentation Pack Standard (6 Sections)

Every NCD must have a comprehensive documentation pack containing:

### Section A: Term Sheet
- Issuer details and address
- Instrument type (Senior, unsecured, unsubordinated)
- Issue size and currency
- Denominations (500M per tranche standard)
- ISIN
- Issue/Maturity dates
- Interest rate
- Delivery method
- Delivery bank (if different from issuer)
- Governing law

### Section B: NCD Certificate (Full Legal Verbiage)
All 8 sections with complete legal text:
1. Certificate Details
2. Holder's Immediate Call Right
3. Assignment, Transfer, and Drawing Rights (3.1, 3.2, 3.3)
4. Maturity
5. Governing Law
6. Notices
7. No Security Interest
8. Signature Page (two authorized signatories)

### Section C: SWIFT MT542 Message (Raw Copy)
- Message type: MT542 - Deliver Free
- Reference number
- Delivery method
- Full raw SWIFT message
- Clearstream registration details

### Section D: Transmission Receipt & Evidence
- Correlation ID
- MT542 Reference
- Transmission status
- Timestamp
- Sender/Receiver BIC
- Logic App execution evidence

### Section E: Tracking Instructions
- Reference numbers for tracking
- SWIFT Alliance tracking instructions
- Clearstream tracking instructions
- Euroclear tracking instructions

### Section F: External Registration Status
- ISIN registry verification
- Clearstream registration status
- Euroclear registration status (if applicable)

### Additional Sections (for Immediately Callable NCDs):
- LICK Authentication Results (all 12 tiers)
- GFO Visibility Results
- Ledger Sync Results (9 systems)
- Authorized Signatures (4 signatories)

---

## 9. Signatories

All NCD documentation must be signed by four authorized signatories:

1. **BW Maiden** - Governor
2. **Kore Society Sovereign DAO Cooperative** - Authorized Representative
3. **General Benjii** - Chief Operations Officer
4. **Notary Public** - Certified Notary

---

## 10. Error Handling

**One NCD error must not prohibit others from processing.**

Implementation:
- Process each NCD independently
- Capture per-item success/failure
- Continue processing remaining NCDs on error
- Generate documentation for successful NCDs
- Report errors separately with clear error messages

---

## 11. Prohibited Practices

The following are strictly prohibited:

- Simulations or mock data
- Placeholder values (e.g., "XX0000000000", "CUSTODY-ACCOUNT")
- Stub implementations
- Scaffolding code
- Made-up numbers or identifiers
- Abbreviated legal verbiage
- Fake evidence or screenshots
- Claiming "delivered" without actual execution evidence

---

## 12. Clearstream Registration

**Every NCD certificate must be registered with Clearstream, regardless of type.**

Registration process:
1. Submit ISIN and certificate details to Clearstream
2. Receive Clearstream registration confirmation
3. Include registration details in Section C of documentation
4. Include registration status in Section F

If Clearstream registration is pending:
- Mark as "PENDING" in documentation
- Do not claim "REGISTERED" without confirmation

---

## 13. Issuer vs Delivery Bank

Important distinction:
- **Issuer**: The bank that issues the NCD (e.g., HSBC Bank plc, London)
- **Delivery Bank**: The bank where the NCD is delivered/settled (e.g., HSBC Manila)

The issuer address and signatories must be from the issuing bank (e.g., HSBC London), not the delivery bank.

---

## 14. Quick Reference Commands

```bash
# Generate NCD documentation pack
python3 /home/ubuntu/generate_ncd_packs.py

# Copy updated script to repo
cp /home/ubuntu/generate_ncd_packs.py /home/ubuntu/repos/KoreNet/NCD_Issuance_Orchestrator_Pack/scripts/generate_comprehensive_ncd_pack.py

# Commit and push changes
cd /home/ubuntu/repos/KoreNet
git add NCD_Issuance_Orchestrator_Pack/
git commit -m "feat: Update NCD documentation"
git push origin <branch>
```

---

## 15. File Locations

| File | Location |
|------|----------|
| NCD Certificates | `NCD_Issuance_Orchestrator_Pack/examples/ncd_certificates/` |
| Templates | `NCD_Issuance_Orchestrator_Pack/templates/` |
| Scripts | `NCD_Issuance_Orchestrator_Pack/scripts/` |
| Policy | `NCD_Issuance_Orchestrator_Pack/policy/` |
| Output PDFs | `/home/ubuntu/ncd_documentation_packs/` |

---

## 16. Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2025-12-18 | Initial playbook creation |

---

## 17. Contact

For issues or questions:
- Repository: `Kore-Collective-Pty-Ltd/KoreNet`
- Registration: Kore Collective Pty Ltd (2020/118214/07)
