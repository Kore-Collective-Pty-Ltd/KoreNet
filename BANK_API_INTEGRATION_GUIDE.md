# Bank API Integration Quick Reference

## Wells Fargo ACH API Integration

### Authentication
```python
headers = {
    "Gateway-API-Key": "<your-api-key>",
    "X-Request-ID": str(uuid.uuid4()),
    "Accept": "application/json",
    "Content-Type": "application/json"
}
```

### Submit ACH Direct Debit
```python
payload = {
    "transferInformation": {
        "transferType": "DIRECT_DEBIT",
        "amount": {
            "value": "50000.00",
            "currency": "USD"
        },
        "settlementSpeed": "SAME_DAY",
        "transferDate": "2026-03-23"
    },
    "debitAccount": {
        "accountNumber": "SOURCE_ACCOUNT",
        "routingNumber": "121000248"
    },
    "creditAccount": {
        "accountNumber": "898156729463",
        "routingNumber": "026009593",
        "accountHolderName": "Delta Energis LLC"
    },
    "paymentDetails": {
        "remittanceInformation": "Payment to Delta Energis",
        "endToEndIdentification": "<uetr>",
        "paymentReference": "WF-BOFA-20260323-001"
    }
}

response = requests.post(
    "https://api.wellsfargo.com/ach/v2/payments/direct-debits",
    json=payload,
    headers=headers
)
```

### Retrieve Proof of Payment
```python
response = requests.get(
    f"https://api.wellsfargo.com/ach/v2/payments/direct-debits/{payment_id}/confirmation",
    headers=headers
)

# Response contains:
{
    "confirmationId": "WF-POP-A1B2C3D4",
    "documentBase64": "<base64-encoded-pdf>",
    "documentUrl": "https://api.wellsfargo.com/documents/...",
    "issuedAt": "2026-03-23T15:30:45Z"
}
```

### Retrieve ACH File
```python
response = requests.get(
    f"https://api.wellsfargo.com/ach/v2/payments/direct-debits/{payment_id}/ach-file",
    headers=headers
)

# Response contains NACHA format ACH file:
{
    "batchId": "WF-BATCH-20260323-001",
    "nachaBatchContent": "101 121000248 ...",
    "fileControlTotals": {
        "batchCount": 1,
        "entryCount": 1,
        "totalDebit": "50000.00"
    }
}
```

### Retrieve Payment Slip
```python
response = requests.get(
    f"https://api.wellsfargo.com/ach/v2/payments/direct-debits/{payment_id}/slip",
    headers=headers
)

# Response contains:
{
    "slipId": "WF-SLIP-A1B2C3D4",
    "slipBase64": "<base64-encoded-pdf>",
    "slipUrl": "https://api.wellsfargo.com/slips/..."
}
```

---

## Bank of America CashPro API Integration

### Authentication (OAuth2)
```python
# Step 1: Get OAuth2 token
token_response = requests.post(
    "https://oauth.bankofamerica.com/token",
    data={
        "grant_type": "client_credentials",
        "client_id": "<client-id>",
        "client_secret": "<client-secret>",
        "scope": "cashpro.payments.read cashpro.payments.write"
    }
)
access_token = token_response.json()["access_token"]

# Step 2: Use token in API calls
headers = {
    "Authorization": f"Bearer {access_token}",
    "X-Correlation-ID": str(uuid.uuid4()),
    "Accept": "application/json",
    "Content-Type": "application/json"
}
```

### Retrieve Credit Confirmation
```python
response = requests.get(
    f"https://api.bankofamerica.com/cashpro/v1/payments/{payment_id}/confirmation",
    headers=headers
)

# Response contains:
{
    "confirmationNumber": "BOFA-CONF-A1B2C3D4",
    "creditedAccount": "898156729463",
    "creditedAmount": {
        "value": "50000.00",
        "currency": "USD"
    },
    "creditedAt": "2026-03-23T15:35:00Z",
    "status": "COMPLETED",
    "originatingBank": {
        "name": "Wells Fargo Bank",
        "routing": "121000248"
    }
}
```

### Download Confirmation PDF
```python
response = requests.get(
    f"https://api.bankofamerica.com/cashpro/v1/payments/{payment_id}/confirmation/pdf",
    headers=headers
)

# Save PDF
with open("confirmation.pdf", "wb") as f:
    f.write(response.content)
```

### Check ACH Debit Status
```python
response = requests.get(
    f"https://api.bankofamerica.com/cashpro/v1/ach/direct-debits/{payment_id}/status",
    headers=headers
)

# Response contains:
{
    "paymentId": "WF-ACH-20260323-A1B2C3D4",
    "status": "SETTLED",
    "settlementDate": "2026-03-23",
    "traceNumber": "121000248202603231A2B3C4D",
    "returnCode": null,
    "returnReason": null
}
```

---

## KoreNet API Integration

### LICK Authentication
```python
import hashlib
import hmac
import base64
from datetime import datetime, timezone

def generate_lick_signature(payload: str, hmac_key: bytes) -> tuple:
    """Generate LICK HMAC-SHA256 signature"""
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    message = f"{payload}{timestamp}"
    
    signature = hmac.new(
        hmac_key,
        message.encode('utf-8'),
        hashlib.sha256
    ).digest()
    
    signature_b64 = base64.b64encode(signature).decode('utf-8')
    
    return signature_b64, timestamp
```

### Submit ACH Payment
```python
import json

payload = {
    "sourceAccountNumber": "WELLS-FARGO-TREASURY-OPS",
    "sourceRoutingNumber": "121000248",
    "beneficiaryName": "Delta Energis LLC",
    "beneficiaryAccountNumber": "898156729463",
    "beneficiaryRoutingNumber": "026009593",
    "amount": 50000.00,
    "currency": "USD",
    "reference": "WF-BOFA-DELTA-ENERGIS-20260323",
    "settlementSpeed": "SAME_DAY"
}

# Generate LICK signature
payload_str = json.dumps(payload, sort_keys=True)
lick_signature, lick_timestamp = generate_lick_signature(payload_str, lick_hmac_key)

headers = {
    "Authorization": f"Bearer {jwt_token}",
    "Content-Type": "application/json",
    "X-LICK-Signature": lick_signature,
    "X-LICK-Timestamp": lick_timestamp,
    "X-LICK-Version": "LICK-v2",
    "X-Request-ID": str(uuid.uuid4())
}

response = requests.post(
    "https://api.korenet.cloud/api/wells-fargo-ach/submit-direct-debit",
    json=payload,
    headers=headers
)
```

### Response Structure
```json
{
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
    "achBatchId": "WF-BATCH-20260323-001",
    "lickSignature": "...",
    "ullBroadcastId": "ULL-...",
    "status": "ACCEPTED",
    "executedAt": "2026-03-23T15:30:45.123456Z"
}
```

---

## Complete Example: End-to-End Payment

```python
#!/usr/bin/env python3
import requests
import json
from datetime import datetime, timezone

# Configuration
KORENET_API = "https://api.korenet.cloud/api"
JWT_TOKEN = "<your-jwt-token>"
LICK_HMAC_KEY = b"<your-lick-key>"

def execute_payment():
    # 1. Prepare payment request
    payment_request = {
        "sourceAccountNumber": "WELLS-FARGO-TREASURY-OPS",
        "sourceRoutingNumber": "121000248",
        "beneficiaryName": "Delta Energis LLC",
        "beneficiaryAccountNumber": "898156729463",
        "beneficiaryRoutingNumber": "026009593",
        "amount": 50000.00,
        "currency": "USD",
        "reference": f"PAYMENT-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
        "settlementSpeed": "SAME_DAY"
    }
    
    # 2. Generate LICK authentication
    payload_str = json.dumps(payment_request, sort_keys=True)
    lick_sig, lick_ts = generate_lick_signature(payload_str, LICK_HMAC_KEY)
    
    # 3. Submit payment
    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}",
        "Content-Type": "application/json",
        "X-LICK-Signature": lick_sig,
        "X-LICK-Timestamp": lick_ts,
        "X-LICK-Version": "LICK-v2"
    }
    
    response = requests.post(
        f"{KORENET_API}/wells-fargo-ach/submit-direct-debit",
        json=payment_request,
        headers=headers
    )
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Payment submitted: {result['paymentId']}")
        print(f"   Status: {result['status']}")
        return result
    else:
        print(f"❌ Payment failed: {response.status_code}")
        print(f"   Error: {response.text}")
        return None

if __name__ == "__main__":
    execute_payment()
```

---

## Error Codes

### Wells Fargo API Error Codes
| Code | Description | Action |
|------|-------------|--------|
| 400 | Invalid request format | Validate payload structure |
| 401 | Authentication failed | Check API key |
| 403 | Insufficient permissions | Verify account authorization |
| 404 | Payment not found | Verify payment ID |
| 429 | Rate limit exceeded | Implement backoff |
| 500 | Internal server error | Retry after delay |

### Bank of America API Error Codes
| Code | Description | Action |
|------|-------------|--------|
| 400 | Bad request | Validate input |
| 401 | Invalid token | Refresh OAuth2 token |
| 403 | Access denied | Check account permissions |
| 404 | Resource not found | Verify payment reference |
| 500 | Server error | Retry with exponential backoff |

### KoreNet API Error Codes
| Code | Message | Action |
|------|---------|--------|
| VALIDATION_ERROR | Payload validation failed | Check required fields |
| LICK_AUTH_FAILED | LICK signature invalid | Regenerate signature |
| INSUFFICIENT_FUNDS | Source account balance too low | Verify vault balance |
| BANK_API_ERROR | Bank API returned error | Check bank API logs |
| COMPLIANCE_FAILED | Compliance checks failed | Review compliance rules |

---

## Best Practices

### 1. **Idempotency**
Always include idempotency keys to prevent duplicate payments:
```python
headers["X-Idempotency-Key"] = str(uuid.uuid4())
```

### 2. **Timeout Management**
Set appropriate timeouts for bank API calls:
```python
response = requests.post(url, json=payload, timeout=120)
```

### 3. **Retry Logic**
Implement exponential backoff for retries:
```python
import time

max_retries = 3
for attempt in range(max_retries):
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        break
    except requests.exceptions.RequestException as e:
        if attempt < max_retries - 1:
            wait_time = 2 ** attempt
            time.sleep(wait_time)
        else:
            raise
```

### 4. **Document Storage**
Store all bank-issued documents with verification metadata:
```python
document_metadata = {
    "document_id": doc.documentId,
    "bank_name": doc.bankName,
    "retrieved_at": doc.retrievedAt,
    "verification_hash": hashlib.sha256(doc.content.encode()).hexdigest(),
    "bank_issued": doc.bankIssued,
    "verifiable": doc.verifiable
}
```

### 5. **Logging**
Log all payment operations for audit trail:
```python
logger.info(f"Payment submitted: {payment_id}")
logger.info(f"  Amount: ${amount:,.2f}")
logger.info(f"  Beneficiary: {beneficiary_name}")
logger.info(f"  Status: {status}")
```

---

## Production Checklist

- [ ] Azure Key Vault secrets configured
- [ ] Wells Fargo API credentials validated
- [ ] Bank of America OAuth2 credentials validated
- [ ] LICK HMAC keys generated and stored
- [ ] JWT authentication tokens configured
- [ ] Network connectivity to bank APIs verified
- [ ] Error handling and retry logic implemented
- [ ] Document retrieval endpoints tested
- [ ] Logging and monitoring configured
- [ ] Compliance checks enabled
- [ ] Test transactions executed in sandbox
- [ ] Production credentials deployed
- [ ] Disaster recovery plan documented

---

**Last Updated**: March 23, 2026  
**Version**: 1.0.0  
**Support**: dev@korenet.cloud
