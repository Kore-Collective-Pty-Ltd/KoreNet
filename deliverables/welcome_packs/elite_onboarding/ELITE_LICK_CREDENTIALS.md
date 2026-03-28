# Elite LICK Key & Signature Credentials

---

**KORE COLLECTIVE PTY LTD**
Registration No: 2020/118214/07
KoreNet Omega Ultra Sovereign Edition v77777.7.7

---

## LICK Key

| Field | Value |
|-------|-------|
| **Signer ID** | `elite` |
| **LICK HMAC Key (Base64)** | `ut8jCdmXzxhHEqOdo1vlH5jBJgOkde77ZKLJNtvXQYw=` |
| **Algorithm** | HMAC-SHA256 |
| **Key Size** | 256-bit |
| **Key Vault Secret Name** | `LICK-KEY-ELITE` |
| **Key Vault** | `koreconfigsa` |
| **Issued** | 2026-02-14 07:34:13 UTC |

## Signature Formats

KoreNet supports two LICK signature formats. Both are accepted by the API.

### Format 1: Canonical (Primary)

```
signatureInput = canonicalJSON + "\n" + timestamp
signature = hex( HMAC-SHA256( key, UTF8(signatureInput) ) )
```

- `canonicalJSON` = compact JSON, camelCase keys, no whitespace
- `timestamp` = Unix epoch in seconds
- Output = lowercase hex string

### Format 2: Universal (Legacy)

```
signatureInput = canonicalJSON + "|" + timestamp + "|" + nonce + "|" + signerId
signature = base64( HMAC-SHA256( base64Decode(key), UTF8(signatureInput) ) )
```

- Includes nonce (UUID v4) and signerId for replay protection
- Output = base64-encoded string

## LICK Headers for Treasury Transfers

### Required Headers

```http
POST /api/transfer/treasury HTTP/1.1
Host: api.korenet.cloud
Content-Type: application/json
Authorization: Bearer <elite-jwt-token>
x-lick-ts: <unix-timestamp-seconds>
x-lick-sig: <hmac-sha256-signature>
x-lick-nonce: <uuid-v4>
x-lick-signer: elite
x-sentinel-trace: <uuid-v4>
Idempotency-Key: <uuid-v4>
```

### Header Reference

| Header | Required | Description |
|--------|----------|-------------|
| `Authorization` | Yes | `Bearer <JWT token>` (1-year expiry) |
| `Content-Type` | Yes | `application/json` |
| `x-lick-ts` | Yes | Unix timestamp in seconds as string |
| `x-lick-sig` | Yes | HMAC-SHA256 signature (hex or base64) |
| `x-lick-nonce` | Yes | UUID v4 nonce (unique per request) |
| `x-lick-signer` | Yes | `elite` |
| `x-sentinel-trace` | Yes | UUID v4 for Sentinel audit trail |
| `x-krpt-route` | Optional | Settlement route (`swift`, `chaps`, `bacs`, `fps`, `sepa`) |
| `Idempotency-Key` | Recommended | UUID v4 to prevent duplicate transactions |

## Treasury Transfer Endpoints

| Endpoint | Description |
|----------|-------------|
| `POST /api/transfer/treasury` | Treasury-to-treasury transfer |
| `POST /api/transfer/vault-to-vault` | Vault-to-vault transfer |
| `POST /api/transfer/nostro` | Nostro bank transfer |
| `POST /api/payments/treasury-transfer` | Payment via treasury |
| `POST /api/settlement/execute` | Settlement execution |
| `POST /api/escrow/settlement/initiate` | Escrow settlement (Universal LICK) |

## Sample cURL Request

```bash
TIMESTAMP=$(date +%s)
NONCE=$(uuidgen)
SIGNER="elite"
LICK_KEY="ut8jCdmXzxhHEqOdo1vlH5jBJgOkde77ZKLJNtvXQYw="

PAYLOAD='{"fromVaultId":"ELITE-HSBC-UK-VAULT","toVaultId":"TARGET-VAULT","amount":1000000.00,"currency":"USD","reference":"Treasury Transfer","signers":["elite"],"transferType":"TREASURY_TRANSFER"}'

# Canonical signature (hex)
SIG=$(printf "%s\n%s" "$PAYLOAD" "$TIMESTAMP" | openssl dgst -sha256 -mac HMAC -macopt hexkey:$(echo -n "$LICK_KEY" | base64 -d | xxd -p -c 256) | awk '{print $2}')

curl -X POST https://api.korenet.cloud/api/transfer/treasury \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <elite-jwt-token>" \
  -H "x-lick-ts: $TIMESTAMP" \
  -H "x-lick-sig: $SIG" \
  -H "x-lick-nonce: $NONCE" \
  -H "x-lick-signer: $SIGNER" \
  -H "x-sentinel-trace: $(uuidgen)" \
  -H "Idempotency-Key: $(uuidgen)" \
  -d "$PAYLOAD"
```

## Python Implementation

```python
import base64, hashlib, hmac, json, time, uuid, requests

ELITE_LICK_KEY = "ut8jCdmXzxhHEqOdo1vlH5jBJgOkde77ZKLJNtvXQYw="
ELITE_JWT_TOKEN = "<your-elite-jwt-token>"
API_URL = "https://api.korenet.cloud/api"

def generate_lick_signature(payload_json: str, timestamp: int) -> str:
    """Canonical LICK signature (hex format)"""
    key_bytes = base64.b64decode(ELITE_LICK_KEY)
    sig_input = payload_json + "\n" + str(timestamp)
    return hmac.new(key_bytes, sig_input.encode('utf-8'), hashlib.sha256).hexdigest()

def treasury_transfer(from_vault, to_vault, amount, currency, reference):
    payload = json.dumps({
        "fromVaultId": from_vault,
        "toVaultId": to_vault,
        "amount": amount,
        "currency": currency,
        "reference": reference,
        "signers": ["elite"],
        "transferType": "TREASURY_TRANSFER"
    }, separators=(',', ':'))

    ts = int(time.time())
    nonce = str(uuid.uuid4())
    sig = generate_lick_signature(payload, ts)

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {ELITE_JWT_TOKEN}",
        "x-lick-ts": str(ts),
        "x-lick-sig": sig,
        "x-lick-nonce": nonce,
        "x-lick-signer": "elite",
        "x-sentinel-trace": str(uuid.uuid4()),
        "Idempotency-Key": str(uuid.uuid4()),
    }

    response = requests.post(
        f"{API_URL}/transfer/treasury",
        data=payload,
        headers=headers,
        timeout=120
    )
    return response.json()

# Example usage
result = treasury_transfer(
    from_vault="ELITE-HSBC-UK-VAULT",
    to_vault="TARGET-VAULT",
    amount=1000000.00,
    currency="USD",
    reference="Treasury Transfer"
)
print(result)
```

## Payment Rails

| Rail | `x-krpt-route` | Use Case |
|------|----------------|----------|
| SWIFT | `swift` | International wire transfers |
| CHAPS | `chaps` | UK same-day high-value payments |
| BACS | `bacs` | UK batch payments (up to GBP 250,000) |
| FPS | `fps` | UK Faster Payments (up to GBP 1,000,000) |
| SEPA | `sepa` | European payments |

## Sample Signature Verification

For this sample payload at timestamp `1771054453`:

```json
{"fromVaultId":"ELITE-HSBC-UK-VAULT","toVaultId":"TARGET-VAULT","amount":1000000.0,"currency":"USD","reference":"Treasury Transfer","signers":["elite"],"transferType":"TREASURY_TRANSFER"}
```

| Format | Signature |
|--------|-----------|
| Canonical (hex) | `1e24a50f3516c0395bcf25b864bb4b7646ede9d6e6bafd30a5e4e66ccd67c876` |
| Universal (base64) | `gIQx+ztIt5SECnfks9vzRDstX5a6j6TSHmS5cesl0cI=` |
| Nonce | `015cca12-6dfc-4715-80f3-21d605f585f8` |

## Security Notes

- Store the LICK key in Azure Key Vault as `LICK-KEY-ELITE` in `koreconfigsa`
- Each request MUST have a unique nonce to prevent replay attacks
- Timestamps are validated within a 5-minute server-time window
- Use server time sync from `/api/health` for timestamp alignment
- All treasury transfers are logged to immutable Sentinel audit trail
- Combine with mTLS certificate (`elite-mtls-client.pfx`) for maximum security

---

*Digitally signed by: BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, General Benjii*
*KoreNet Omega Ultra Sovereign Edition v77777.7.7*
