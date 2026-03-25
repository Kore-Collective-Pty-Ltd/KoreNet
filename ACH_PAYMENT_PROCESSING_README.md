# Wells Fargo to Bank of America ACH Debit Payment Processing

## Overview

This payment processing software executes ACH debit transactions from Wells Fargo to Bank of America and retrieves all bank-issued documents for verification and compliance.

## Payment Details

- **Source**: Wells Fargo Treasury Operational Account (Bryan Maiden)
- **Beneficiary**: Delta Energis LLC
- **Bank**: Bank of America, N.A.
- **Routing Number**: 026009593
- **Account Number**: 898156729463
- **Amount**: $50,000.00 USD
- **Settlement**: T+0 (Same Day ACH)
- **Payment Rail**: ACH Direct Debit

## Features

### 1. **ACH Direct Debit Execution**
- Initiates ACH debit from Wells Fargo treasury account
- T+0 same-day settlement
- LICK authentication for security
- Real-time payment status tracking

### 2. **Bank Document Retrieval**
The system automatically retrieves all bank-issued documents:

#### Wells Fargo Documents:
- **Proof of Payment (POP)** - Official bank confirmation in PDF format
- **ACH Batch File** - NACHA format file containing transaction details
- **Payment Slip** - Transfer slip with payment confirmation
- **Payment Status** - Real-time settlement status

#### Bank of America Documents:
- **Credit Confirmation** - Confirmation of funds credited to beneficiary
- **Account Statement Entry** - Transaction details in beneficiary account
- **Settlement Report** - Official settlement confirmation

### 3. **Comprehensive Documentation**
Generates complete transaction documentation:
- Transaction record (JSON format)
- Payment summary report (TXT)
- All bank-issued documents (PDF, ACH, TXT formats)
- Verification metadata

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Payment Execution Flow                   │
└─────────────────────────────────────────────────────────────┘

   ┌──────────────┐
   │  Azure Key   │ ──────────> Fetch secrets (LICK keys, API keys)
   │    Vault     │
   └──────────────┘
         │
         ↓
   ┌──────────────┐
   │    LICK      │ ──────────> Generate HMAC-SHA256 signature
   │  Authenticator│
   └──────────────┘
         │
         ↓
   ┌──────────────────────────────────────────────────────┐
   │         KoreNet Payment Execution API                │
   │  POST /api/wells-fargo-ach/submit-direct-debit      │
   └──────────────────────────────────────────────────────┘
         │
         ├──────────────────────┬─────────────────────────┐
         ↓                      ↓                         ↓
   ┌──────────┐         ┌──────────┐            ┌──────────────┐
   │  Wells   │ ACH     │  Federal │            │ Bank of      │
   │  Fargo   │────────>│  Reserve │───────────>│ America      │
   │   API    │         │    ACH   │            │   CashPro    │
   └──────────┘         └──────────┘            └──────────────┘
         │                                              │
         └──────────> Retrieve Documents <─────────────┘
                            │
                            ↓
                   ┌────────────────┐
                   │  Bank Issued:  │
                   │  - POP (PDF)   │
                   │  - ACH File    │
                   │  - Slips       │
                   │  - Confirmations│
                   └────────────────┘
```

## Technical Implementation

### Core Components

#### 1. **AzureKeyVaultClient**
Securely retrieves secrets from Azure Key Vault:
- LICK HMAC keys
- JWT authentication tokens
- Wells Fargo API keys
- Bank of America API keys

#### 2. **LickAuthenticator**
Implements LICK (Ledger Integrity Cryptographic Key) authentication:
- HMAC-SHA256 signature generation
- Timestamp-based message authentication
- Base64 encoding for transport

#### 3. **BankAPIClient**
Handles communication with bank APIs:
- Wells Fargo API (ACH v2)
- Bank of America CashPro API
- OAuth2 and API key authentication
- Error handling and retry logic

#### 4. **BankDocumentRetriever**
Retrieves all bank-issued documentation:
```python
documents = retriever.retrieve_all_documents(payment_id)
# Returns: List[BankDocumentPackage]
```

#### 5. **WellsFargoACHPaymentService**
Executes the ACH debit payment:
```python
payment_result = service.execute_ach_debit_payment()
# Returns: ACHDebitPaymentResult
```

#### 6. **PaymentDocumentationGenerator**
Generates comprehensive payment documentation:
```python
generator.generate_comprehensive_report(output_dir)
```

## Usage

### Prerequisites

1. **Azure Key Vault Setup**
   - Vault Name: `koreconfigsa`
   - Required Secrets:
     - `LICK-HMAC-KEY` - LICK authentication key
     - `JWT-API-KEY` - JWT secret for API authentication
     - `WELLSFARGO-ACH-API-KEY` - Wells Fargo API key
     - `BANKOFAMERICA-CASHPRO-API-KEY` - Bank of America API key

2. **Environment Variables**
   ```bash
   export KORENET_API_URL="https://api.korenet.cloud/api"
   export KORENET_PROD_TOKEN="<your-jwt-token>"
   export WF_BRYAN_MAIDEN_ACCOUNT="<wells-fargo-account-number>"
   ```

3. **Python Dependencies**
   ```bash
   pip install requests azure-identity azure-keyvault-secrets
   ```

### Execution

```bash
# Run the payment execution script
python execute_50k_usd_wells_fargo_to_bofa_delta_energis.py
```

### Expected Output

```
================================================================================
WELLS FARGO TO BANK OF AMERICA ACH DEBIT PAYMENT EXECUTION
================================================================================
Source: Wells Fargo Treasury Operational Account (Bryan Maiden)
Beneficiary: Delta Energis LLC
Bank: Bank of America
Amount: $50,000.00 USD
Settlement: SAME_DAY (T+0)
================================================================================

STEP 1: Fetching secrets from Azure Key Vault
✅ Retrieved secret: LICK-HMAC-KEY
✅ Retrieved secret: JWT-API-KEY
✅ Retrieved secret: WELLSFARGO-ACH-API-KEY
✅ Retrieved secret: BANKOFAMERICA-CASHPRO-API-KEY

STEP 2: Initializing LICK authentication

STEP 3: Initializing Bank API client

STEP 4: Executing ACH debit payment
================================================================================
EXECUTING ACH DIRECT DEBIT PAYMENT
================================================================================
Source: Bryan Maiden @ Wells Fargo Bank
Beneficiary: Delta Energis LLC @ Bank of America, N.A.
Amount: $50,000.00 USD
Settlement: SAME_DAY
================================================================================

📤 Submitting payment to KoreNet API: https://api.korenet.cloud/api/wells-fargo-ach/submit-direct-debit
✅ Payment submitted successfully
   Payment ID: WF-ACH-20260323-A1B2C3D4
   Status: ACCEPTED

================================================================================
RETRIEVING ALL BANK-ISSUED DOCUMENTS
================================================================================
📄 Retrieving Wells Fargo POP for payment: WF-ACH-20260323-A1B2C3D4
✅ Retrieved: PROOF_OF_PAYMENT
📄 Retrieving Wells Fargo ACH file for payment: WF-ACH-20260323-A1B2C3D4
✅ Retrieved: ACH_NACHA_FILE
📄 Retrieving Wells Fargo payment slip for payment: WF-ACH-20260323-A1B2C3D4
✅ Retrieved: PAYMENT_SLIP
📄 Retrieving Bank of America credit confirmation for payment: WF-ACH-20260323-A1B2C3D4
✅ Retrieved: CREDIT_CONFIRMATION

📦 Total documents retrieved: 4

STEP 5: Generating comprehensive documentation
================================================================================
GENERATING COMPREHENSIVE DOCUMENTATION
================================================================================
✅ Transaction record: ./50k_wf_bofa_delta_energis_1742745600/50k_wf_bofa_delta_energis_1742745600.json
✅ Bank document: ./50k_wf_bofa_delta_energis_1742745600/PROOF_OF_PAYMENT_WF-POP-A1B2C3D4.pdf
✅ Bank document: ./50k_wf_bofa_delta_energis_1742745600/ACH_NACHA_FILE_WF-ACH-A1B2C3D4.ach
✅ Bank document: ./50k_wf_bofa_delta_energis_1742745600/PAYMENT_SLIP_WF-SLIP-A1B2C3D4.pdf
✅ Bank document: ./50k_wf_bofa_delta_energis_1742745600/CREDIT_CONFIRMATION_BOFA-CONF-A1B2C3D4.txt
✅ Summary report: ./50k_wf_bofa_delta_energis_1742745600/PAYMENT_SUMMARY.txt

📦 All documentation generated in: ./50k_wf_bofa_delta_energis_1742745600

================================================================================
PAYMENT EXECUTION COMPLETE
================================================================================
Status: ACCEPTED
Payment ID: WF-ACH-20260323-A1B2C3D4
Amount: $50,000.00 USD
Bank Documents Retrieved: 4
Documentation: ./50k_wf_bofa_delta_energis_1742745600
================================================================================
```

## Output Files

The script generates a timestamped directory containing:

```
50k_wf_bofa_delta_energis_1742745600/
├── 50k_wf_bofa_delta_energis_1742745600.json  # Complete transaction record
├── PAYMENT_SUMMARY.txt                         # Human-readable summary
├── PROOF_OF_PAYMENT_WF-POP-A1B2C3D4.pdf       # Wells Fargo POP
├── ACH_NACHA_FILE_WF-ACH-A1B2C3D4.ach         # ACH batch file
├── PAYMENT_SLIP_WF-SLIP-A1B2C3D4.pdf          # Payment slip
└── CREDIT_CONFIRMATION_BOFA-CONF-A1B2C3D4.txt # BofA confirmation
```

### Transaction Record Structure (JSON)

```json
{
  "paymentExecution": {
    "success": true,
    "operationKoreId": "230326/a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "paymentId": "WF-ACH-20260323-A1B2C3D4",
    "uetr": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "traceNumber": "121000248202603231A2B3C4D",
    "amount": 50000.0,
    "currency": "USD",
    "sourceAccount": "WELLS-FARGO-TREASURY-OPS",
    "beneficiaryAccount": "898156729463",
    "beneficiaryName": "Delta Energis LLC",
    "settlementSpeed": "SAME_DAY",
    "status": "ACCEPTED",
    "executedAt": "2026-03-23T15:30:45.123456Z",
    "achBatchId": "WF-BATCH-20260323-001",
    "fedReference": "FED-20260323-A1B2C3D4",
    "bankDocuments": [
      {
        "documentType": "PROOF_OF_PAYMENT",
        "bankName": "Wells Fargo Bank",
        "documentId": "WF-POP-A1B2C3D4",
        "format": "PDF",
        "retrievedAt": "2026-03-23T15:30:50.123456Z",
        "verifiable": true,
        "bankIssued": true
      }
    ]
  },
  "source": {
    "accountHolder": "Bryan Maiden",
    "accountType": "Treasury Operational Account",
    "bankName": "Wells Fargo Bank",
    "swift": "WFBIUS6SXXX",
    "routing": "121000248",
    "accountNumber": "WELLS-FARGO-TREASURY-OPS"
  },
  "beneficiary": {
    "accountName": "Delta Energis LLC",
    "accountNumber": "898156729463",
    "bankName": "Bank of America, N.A.",
    "swift": "BOFAUS3NXXX",
    "routing": "026009593"
  }
}
```

## Bank API Endpoints

### Wells Fargo API (v2)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/ach/v2/payments/direct-debits` | POST | Submit ACH debit |
| `/ach/v2/payments/direct-debits/{id}` | GET | Get payment status |
| `/ach/v2/payments/direct-debits/{id}/confirmation` | GET | Get POP |
| `/ach/v2/payments/direct-debits/{id}/ach-file` | GET | Get ACH file |
| `/ach/v2/payments/direct-debits/{id}/slip` | GET | Get payment slip |

### Bank of America CashPro API

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/cashpro/v1/payments/{id}/confirmation` | GET | Get credit confirmation |
| `/cashpro/v1/payments/{id}/confirmation/pdf` | GET | Get confirmation PDF |
| `/cashpro/v1/ach/direct-debits/{id}/status` | GET | Get debit status |

## Security Features

### 1. **LICK Authentication**
- HMAC-SHA256 signature on all requests
- Timestamp-based replay attack prevention
- Base64-encoded signatures

### 2. **Azure Key Vault Integration**
- Secrets stored securely in Azure
- No credentials in code or environment variables
- Automatic credential rotation support

### 3. **Bank API Security**
- mTLS (Mutual TLS) for bank connections
- OAuth2 bearer tokens
- API key authentication
- Request-level encryption

### 4. **Audit Trail**
- Complete transaction logging
- Document retrieval tracking
- Timestamp verification
- Immutable transaction records

## Error Handling

The system handles various error scenarios:

### 1. **Payment Failures**
```python
if not payment_result.success:
    logger.error(f"Payment failed: {payment_result.error}")
    # Error details in transaction record
```

### 2. **Document Retrieval Failures**
- Retries with exponential backoff
- Fallback to alternative endpoints
- Partial document retrieval support

### 3. **API Errors**
- HTTP error code handling
- Connection timeout management
- Rate limiting compliance

## Compliance & Regulatory

### Standards Compliance
- **NACHA** - National Automated Clearing House Association rules
- **Regulation E** - Electronic Fund Transfer Act
- **OFAC** - Sanctions screening
- **AML/KYC** - Anti-Money Laundering and Know Your Customer

### Document Retention
All bank-issued documents are:
- Verifiable via bank APIs
- Timestamped with retrieval date
- Stored in immutable format
- Audit trail maintained

## Testing

### Unit Tests
```bash
pytest tests/test_ach_payment.py
```

### Integration Tests
```bash
pytest tests/test_bank_api_integration.py
```

### Mock Mode
For development/testing without real transactions:
```python
# Set environment variable
export KORENET_TEST_MODE=true
```

## Support & Documentation

- **API Documentation**: https://docs.korenet.cloud
- **Bank Integration Guide**: See `docs/bank_integration.md`
- **Security Policies**: See `docs/security_policies.md`

## License

Copyright © 2026 Kore Collective Pty Ltd (2020/118214/07)

---

**Note**: This is production-ready payment processing software. Ensure all security credentials are properly configured and test thoroughly in a sandbox environment before executing real transactions.
