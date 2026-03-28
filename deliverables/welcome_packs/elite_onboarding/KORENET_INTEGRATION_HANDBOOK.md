# KoreNet Integration Handbook

## External Development & Rail Integration Guide

**Version:** 77777.7.7 | **For:** Elite (elite@korenet.vip) | **Subdomain:** elite.korenet.cloud

---

## Table of Contents

1. [Getting Started](#1-getting-started)
2. [Authentication Setup](#2-authentication-setup)
3. [Setting Up Cards](#3-setting-up-cards)
4. [Payment Rails Configuration](#4-payment-rails-configuration)
5. [Vault Management](#5-vault-management)
6. [API Reference](#6-api-reference)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. Getting Started

### Prerequisites

- OpenSSL installed (for certificate management)
- cURL or any HTTP client (Postman, Insomnia, etc.)
- Your mTLS client certificate (`elite-mtls-client.pfx`, password: `K0re`)
- Your JWT token (`elite-jwt-token.txt`)

### Environment Setup

Create a `.env` file with the following configuration:

```env
KORENET_BASE_URL=https://elite.korenet.cloud
KORENET_API_URL=https://elite.korenet.cloud/api
KORENET_USERNAME=elite@korenet.vip
KORENET_VAULT_ID=ELITE-HSBC-UK-VAULT
KORENET_CERT_PATH=./elite-mtls-client.pfx
KORENET_CERT_PASSWORD=<SEE_WELCOME_PACK>
```

### Quick Test

Verify your connection:

```bash
curl --cert-type P12 \
     --cert ./elite-mtls-client.pfx:<CERT_PASSWORD> \
     -H "Authorization: Bearer <YOUR_JWT_TOKEN>" \
     -H "X-API-Key: <YOUR_API_KEY>" \
     https://elite.korenet.cloud/api/vault/balance
```

---

## 2. Authentication Setup

KoreNet uses a multi-layered authentication model:

### Layer 1: mTLS (Mutual TLS)

All requests to `elite.korenet.cloud` require your client certificate.

**Using cURL:**
```bash
curl --cert-type P12 --cert ./elite-mtls-client.pfx:<CERT_PASSWORD> \
     https://elite.korenet.cloud/api/health
```

**Using PEM files:**
```bash
curl --cert ./elite-mtls.cert.pem --key ./elite-mtls.key.pem \
     https://elite.korenet.cloud/api/health
```

**In code (Python):**
```python
import requests

session = requests.Session()
session.cert = ('elite-mtls.cert.pem', 'elite-mtls.key.pem')
response = session.get('https://elite.korenet.cloud/api/health')
```

**In code (Node.js):**
```javascript
const https = require('https');
const fs = require('fs');

const agent = new https.Agent({
  cert: fs.readFileSync('elite-mtls.cert.pem'),
  key: fs.readFileSync('elite-mtls.key.pem')
});

fetch('https://elite.korenet.cloud/api/health', { agent });
```

### Layer 2: JWT Bearer Token

Include your JWT token in the `Authorization` header:

```
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

**Login to obtain a fresh token:**
```bash
curl -X POST https://elite.korenet.cloud/api/onboarding/login \
     --cert-type P12 --cert ./elite-mtls-client.pfx:<CERT_PASSWORD> \
     -H "Content-Type: application/json" \
     -d '{"email": "elite@korenet.vip", "password": "<YOUR_PASSWORD>"}'
```

Tokens expire after 24 hours. Refresh by calling login again.

### Layer 3: API Key

Include your API key in the `X-API-Key` header:

```
X-API-Key: <YOUR_ELITE_API_KEY>
```

### Layer 4: LICK Signature (Optional, for high-value operations)

For transfers above USD 10,000,000:

```
x-lick-sig: <HMAC-SHA256 signature>
x-lick-ts: <unix timestamp>
x-lick-variant: universal
```

---

## 3. Setting Up Cards

### Issue a Virtual Card

```bash
curl -X POST https://elite.korenet.cloud/api/vault/{vaultId}/issue-card \
     --cert-type P12 --cert ./elite-mtls-client.pfx:<CERT_PASSWORD> \
     -H "Authorization: Bearer <JWT_TOKEN>" \
     -H "X-API-Key: <API_KEY>" \
     -H "Content-Type: application/json" \
     -d '{
       "cardType": "virtual",
       "currency": "USD",
       "spendLimit": 10000000,
       "cardholderName": "ELITE"
     }'
```

### Card Types Available

| Type | Description | Limit |
|------|-------------|-------|
| `virtual` | Virtual card for online transactions | USD 10,000,000 |
| `physical` | Physical card (mailed to address on file) | USD 50,000,000 |
| `corporate` | Corporate card with enhanced limits | USD 500,000,000 |

### Manage Card Settings

**Get card details:**
```bash
GET /api/vault/{vaultId}/cards
```

**Update spend limit:**
```bash
PUT /api/vault/{vaultId}/cards/{cardId}/limit
Content-Type: application/json
{"spendLimit": 25000000, "currency": "USD"}
```

**Freeze/unfreeze card:**
```bash
POST /api/vault/{vaultId}/cards/{cardId}/freeze
POST /api/vault/{vaultId}/cards/{cardId}/unfreeze
```

### Pair a Card to Your Vault

```bash
POST /api/vault/{vaultId}/pair-card
Content-Type: application/json
{
  "cardId": "<CARD_ID>",
  "fundingSource": "vault_balance",
  "autoReload": true,
  "autoReloadThreshold": 1000000,
  "autoReloadAmount": 5000000
}
```

---

## 4. Payment Rails Configuration

### Available Rails

Your HSBC UK vault has access to the following payment rails:

#### SWIFT (International Wire Transfers)

```bash
POST /api/transfer/wire
Content-Type: application/json
{
  "sourceVaultId": "<VAULT_ID>",
  "beneficiaryName": "Recipient Name",
  "beneficiaryAccount": "GB82WEST12345698765432",
  "beneficiaryBIC": "WESTGB2L",
  "amount": 1000000,
  "currency": "USD",
  "reference": "PAYMENT-REF-001",
  "chargeBearer": "SHA"
}
```

#### CHAPS (UK High-Value Same-Day)

```bash
POST /api/transfer/chaps
Content-Type: application/json
{
  "sourceVaultId": "<VAULT_ID>",
  "beneficiarySortCode": "40-47-84",
  "beneficiaryAccountNo": "70872490",
  "beneficiaryName": "Recipient Name",
  "amount": 50000000,
  "currency": "GBP",
  "reference": "CHAPS-001"
}
```

#### FPS (UK Faster Payments)

```bash
POST /api/transfer/fps
Content-Type: application/json
{
  "sourceVaultId": "<VAULT_ID>",
  "beneficiarySortCode": "40-47-84",
  "beneficiaryAccountNo": "70872490",
  "beneficiaryName": "Recipient Name",
  "amount": 250000,
  "currency": "GBP",
  "reference": "FPS-001"
}
```

### Check Transfer Status

```bash
GET /api/transfer/status/{transferId}
```

### Download MT103 Confirmation

```bash
GET /api/transfer/nostro/{transferId}/mt103-pdf
```

### Crypto Transfers

```bash
POST /api/transfer/crypto-transfer
Content-Type: application/json
{
  "sourceVaultId": "<VAULT_ID>",
  "destinationAddress": "0x...",
  "amount": 100,
  "currency": "ETH",
  "network": "ethereum"
}
```

Supported networks: `ethereum`, `bitcoin`, `tron`, `polygon`, `bsc`, `arbitrum`, `avalanche`

---

## 5. Vault Management

### Check Balance

```bash
GET /api/vault/{vaultId}/balance
```

Response:
```json
{
  "vaultId": "ELITE-HSBC-UK-VAULT",
  "vaultName": "Elite",
  "custodian": "HSBC UK Bank plc",
  "balance": 100000000000.00,
  "currency": "USD",
  "apoState": "SPENDABLE",
  "status": "ACTIVE"
}
```

### Vault-to-Vault Transfer

```bash
POST /api/transfer/vault-to-vault
Content-Type: application/json
{
  "sourceVaultId": "<SOURCE_VAULT>",
  "destinationVaultId": "<DEST_VAULT>",
  "amount": 1000000,
  "currency": "USD",
  "reference": "V2V-001"
}
```

### Pair a Bank Account

```bash
POST /api/vault/{vaultId}/pair-bank-account
Content-Type: application/json
{
  "bankName": "HSBC UK Bank plc",
  "accountNumber": "12345678",
  "sortCode": "40-05-15",
  "currency": "GBP",
  "accountType": "current"
}
```

### Pair a Crypto Wallet

```bash
POST /api/vault/{vaultId}/pair-wallet
Content-Type: application/json
{
  "walletAddress": "0x...",
  "network": "ethereum",
  "label": "Primary ETH Wallet"
}
```

### List All Vaults

```bash
GET /api/vault/all
```

---

## 6. API Reference

### Base URL

```
https://elite.korenet.cloud/api
```

### Headers (Required for all requests)

| Header | Value | Description |
|--------|-------|-------------|
| `Authorization` | `Bearer <JWT>` | JWT authentication token |
| `X-API-Key` | `<API_KEY>` | API key for subdomain access |
| `Content-Type` | `application/json` | Request body format |
| `x-lick-sig` | `<signature>` | LICK HMAC signature (high-value ops) |
| `x-lick-ts` | `<timestamp>` | LICK timestamp |

### Endpoints Summary

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/vault/{id}/balance` | Check vault balance |
| `POST` | `/vault/{id}/update` | Update vault state |
| `POST` | `/vault/{id}/issue-card` | Issue a virtual card |
| `POST` | `/vault/{id}/pair-wallet` | Pair crypto wallet |
| `POST` | `/vault/{id}/pair-bank-account` | Pair bank account |
| `GET` | `/vault/all` | List all vaults |
| `POST` | `/transfer/vault-to-vault` | Internal vault transfer |
| `POST` | `/transfer/wire` | SWIFT wire transfer |
| `POST` | `/transfer/crypto-transfer` | Blockchain transfer |
| `GET` | `/transfer/status/{id}` | Transfer status |
| `GET` | `/transfer/nostro/{id}/mt103-pdf` | MT103 confirmation |
| `POST` | `/onboarding/login` | Obtain JWT token |
| `POST` | `/onboarding/generate-api-key` | Generate new API key |

### Rate Limits

| Endpoint Type | Rate Limit |
|---------------|-----------|
| Read operations | 1000 req/min |
| Write operations | 100 req/min |
| Transfer operations | 50 req/min |
| Card operations | 20 req/min |

### Error Codes

| Code | Description |
|------|-------------|
| 401 | Missing or invalid authentication |
| 403 | Insufficient permissions |
| 404 | Resource not found |
| 429 | Rate limit exceeded |
| 500 | Internal server error |

---

## 7. Troubleshooting

### Certificate Issues

**Error: SSL certificate problem**
- Ensure you are using the correct PFX file (`elite-mtls-client.pfx`)
- Verify the password is `K0re`
- Check certificate expiry: `openssl pkcs12 -in elite-mtls-client.pfx -nokeys -info`

**Error: Certificate chain incomplete**
- The self-signed certificate is for immediate testing
- For production, submit `elite-mtls.csr.pem` to your CA
- Import the CA-signed certificate using the instructions in `INSTRUCTIONS.txt`

### JWT Token Expired

- Tokens expire after 24 hours
- Call `POST /api/onboarding/login` to obtain a fresh token
- Store tokens securely; do not hard-code them

### Transfer Failures

- Verify vault balance: `GET /api/vault/{id}/balance`
- Check APO state is `SPENDABLE`
- For high-value transfers (>USD 10M), ensure LICK signature headers are included
- Check compliance status has not flagged the transaction

### Health Check

```bash
curl https://elite.korenet.cloud/api/health
```

Expected response:
```json
{
  "status": "healthy",
  "version": "77777.7.7",
  "edition": "Omega Ultra Sovereign"
}
```

---

**Kore Collective Pty Ltd** | Registration No: 2020/118214/07
KoreNet Omega Ultra Sovereign Edition v77777.7.7
