# KCSA Vault Signature Gathering Guide

## Overview
To execute a 1000 USDT transfer from KCSA vault, you need to collect valid multi-signatures from authorized signers.

## Required Signatures
- **Minimum**: 2 valid signatures (multi-sig threshold)
- **Authorized Signers**: KCSA vault directors and CFO
- **Signature Format**: ECDSA or post-quantum cryptographic signatures

## Signature Gathering Process

### Step 1: Generate Transfer Request
```json
{
  "fromVaultId": "12345678-1234-5678-9abc-123456789012",
  "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
  "amount": 1000.0,
  "currency": "USDT",
  "transferType": "crypto_withdrawal",
  "description": "Evening operations: 1000 USDT transfer from KCSA vault"
}
```

### Step 2: Create Signature Payload
The payload to be signed includes:
- Transfer request data (canonicalized JSON)
- Timestamp (ISO-8601 format)
- Vault ID and operation type
- Merkle root of transaction data

### Step 3: Collect Signatures from Authorized Signers

#### Required Signers:
1. **Bryan Maiden** (KCSA Director)
   - Role: `kcsa-director-bryan-maiden`
   - Authority: Primary vault signatory

2. **CFO Authorized Signatory**
   - Role: `kcsa-cfo-authorized-signatory`
   - Authority: Financial operations approval

#### Signature Collection Methods:

**Option A: Certificate-Based Signing**
```bash
# Generate short-lived certificate for signer
POST /api/certificates/generate
{
  "signerId": "kcsa-director-bryan-maiden",
  "validityMinutes": 15,
  "operations": ["crypto_withdrawal"]
}

# Sign with certificate
POST /api/signatures/sign
{
  "certificateId": "cert-12345",
  "payload": "base64-encoded-transfer-data",
  "algorithm": "ECDSA-SHA256"
}
```

**Option B: Hardware Security Module (HSM)**
```bash
# Use HSM for quantum-resistant signatures
POST /api/hsm/sign
{
  "keyId": "kcsa-vault-key-001",
  "signerId": "bryan-maiden",
  "payload": "transfer-hash",
  "algorithm": "post-quantum-ecdsa"
}
```

### Step 4: Validate Signatures
```bash
# Validate each signature before submission
POST /api/signatures/validate
{
  "signature": "0x1234567890abcdef...",
  "publicKey": "0x04a1b2c3d4e5f6...",
  "payload": "original-transfer-data",
  "signerId": "kcsa-director-bryan-maiden"
}
```

### Step 5: Submit Transfer with Signatures
```json
{
  "request": {
    "fromVaultId": "12345678-1234-5678-9abc-123456789012",
    "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
    "amount": 1000.0,
    "currency": "USDT",
    "signers": ["kcsa-director-bryan-maiden", "kcsa-cfo-authorized-signatory"],
    "signatures": [
      {
        "signer": "kcsa-director-bryan-maiden",
        "signature": "0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef12",
        "publicKey": "0x04a1b2c3d4e5f6789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890",
        "algorithm": "ECDSA-SHA256",
        "timestamp": "2025-07-02T01:11:58Z"
      },
      {
        "signer": "kcsa-cfo-authorized-signatory",
        "signature": "0xabcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890ab",
        "publicKey": "0x04b2c3d4e5f6789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890ab",
        "algorithm": "ECDSA-SHA256",
        "timestamp": "2025-07-02T01:11:58Z"
      }
    ]
  }
}
```

## Security Requirements

### Signature Validation Rules
1. **Threshold**: Minimum 2 valid signatures required
2. **Authorization**: Signers must be in authorized signers list
3. **Freshness**: Signatures must be recent (within 15 minutes)
4. **Integrity**: Payload hash must match original transfer data

### Cryptographic Standards
- **ECDSA**: secp256k1 curve for Ethereum compatibility
- **Hash Function**: SHA-256 for payload hashing
- **Post-Quantum**: Support for quantum-resistant algorithms
- **Key Length**: Minimum 256-bit keys

## Tools and Scripts

### Generate Signature Script
```python
#!/usr/bin/env python3
import hashlib
import json
from ecdsa import SigningKey, SECP256k1

def generate_signature(private_key_hex, transfer_data):
    # Canonicalize transfer data
    canonical_json = json.dumps(transfer_data, sort_keys=True, separators=(',', ':'))
    
    # Hash the payload for ECDSA signature (legitimate cryptographic operation)
    payload_hash = hashlib.sha256(canonical_json.encode()).digest()
    
    # Sign with ECDSA
    sk = SigningKey.from_string(bytes.fromhex(private_key_hex), curve=SECP256k1)
    signature = sk.sign(payload_hash)
    
    return signature.hex()
```

### Validate Signature Script
```python
#!/usr/bin/env python3
import hashlib
import json
from ecdsa import VerifyingKey, SECP256k1

def validate_signature(public_key_hex, signature_hex, transfer_data):
    # Recreate payload hash for ECDSA signature verification (legitimate cryptographic operation)
    canonical_json = json.dumps(transfer_data, sort_keys=True, separators=(',', ':'))
    payload_hash = hashlib.sha256(canonical_json.encode()).digest()
    
    # Verify signature
    vk = VerifyingKey.from_string(bytes.fromhex(public_key_hex), curve=SECP256k1)
    try:
        vk.verify(bytes.fromhex(signature_hex), payload_hash)
        return True
    except:
        return False
```

## Next Steps

1. **Contact Authorized Signers**: Reach out to Bryan Maiden and CFO signatory
2. **Generate Certificates**: Create short-lived signing certificates
3. **Collect Signatures**: Use secure signing process (HSM recommended)
4. **Validate Signatures**: Verify all signatures before submission
5. **Submit Transfer**: Execute transfer with valid multi-signatures
6. **Monitor Transaction**: Track blockchain transaction ID after successful submission

## Important Notes

- **Never share private keys** - Use secure signing ceremonies
- **Time-sensitive** - Signatures expire after 15 minutes
- **Audit Trail** - All signature operations are logged and audited
- **Backup Signers** - Have additional authorized signers available
- **Test First** - Use test endpoints to validate signature format

## Contact Information

- **Bryan Maiden**: bmaiden@gdcbs.org (Primary KCSA Director)
- **CFO Office**: For authorized signatory access
- **Technical Support**: For HSM and certificate issues
