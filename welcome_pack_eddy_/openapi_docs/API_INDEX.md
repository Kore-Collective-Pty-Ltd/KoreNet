# KoreNet API Documentation Index

**Kore Collective (Pty) Ltd - Registration Number: 2020/118214/07**

This directory contains comprehensive OpenAPI/Swagger documentation for all KoreNet APIs.

---

## 📚 API Documentation Files

### Core APIs

#### 1. KoreNet-API-v1-swagger.json (576KB)
**Main KoreNet API Gateway**
- Complete API specification for the KoreNet platform
- Includes all endpoints for vault operations, transfers, and settlements
- Production URL: `https://api.korenet.cloud`

#### 2. KoreNet-OpenBanking-API-v1-swagger.json (332KB)
**Open Banking API**
- Open Banking standard compliance
- Account information services
- Payment initiation services
- Production URL: `https://openbanking.korenet.cloud`

#### 3. korenet-api.yaml (28KB)
**Core KoreNet API Specification**
- RESTful API endpoints
- Authentication and authorization
- Error handling and response codes

---

### Payment APIs

#### 4. korepay-api.yaml (45KB)
**Payment Processing API**
- Payment initiation and execution
- Multi-currency support
- Payment status tracking
- Refund and reversal operations

#### 5. korepayx-api.yaml (58KB)
**Advanced Payment Features**
- Cross-border payments
- Instant payments
- Scheduled payments
- Batch payment processing

---

### Vault & Escrow APIs

#### 6. paylockx-api.yaml (31KB)
**Vault and Escrow Operations**
- Vault creation and management
- Multi-signature operations
- Escrow smart contracts
- Balance inquiries

#### 7. vaults-api.yaml (23KB)
**Vault Management**
- Vault lifecycle management
- Access control
- Audit trails
- Compliance reporting

---

### Financial Operations APIs

#### 8. treasury-api.yaml (38KB)
**Treasury Management**
- Liquidity management
- Fund allocation
- Treasury reporting
- Risk management

#### 9. ledger-api.yaml (30KB)
**Ledger Operations**
- Double-entry bookkeeping
- Transaction posting
- Balance reconciliation
- Ledger queries

#### 10. settlement-api.yaml (34KB)
**Settlement Processing**
- Real-time settlement
- Batch settlement
- Settlement reconciliation
- Settlement reporting

---

### Monitoring & Security APIs

#### 11. sentinel-api.yaml (28KB)
**Security and Monitoring**
- Real-time monitoring
- Fraud detection
- Security alerts
- Compliance monitoring

#### 12. trace-api.yaml (28KB)
**Transaction Tracing**
- End-to-end transaction tracking
- Audit trail generation
- Forensic analysis
- Compliance reporting

---

### Regulatory & Reporting APIs

#### 13. rrr-api.yaml (58KB)
**Regulatory Reporting**
- SARB reporting
- Basel III compliance
- AML/KYC reporting
- Regulatory submissions

---

### Regional & Specialized APIs

#### 14. sahara-sands-api.yaml (52KB)
**Regional Operations (Africa)**
- Regional payment rails
- Local currency support
- Regional compliance
- Cross-border corridors

#### 15. korenow-api.yaml (12KB)
**Instant Payment API**
- Real-time payments
- Push notifications
- Instant settlement
- QR code payments

---

## 🔑 Authentication

All APIs use JWT Bearer token authentication:

```bash
Authorization: Bearer <your-jwt-token>
```

For enhanced security, client certificates (mTLS) are supported:

```bash
curl --cert certificates/eddy-korenet-client.pem \
     --key certificates/eddy-korenet-client.key \
     -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     https://api.korenet.cloud/api/endpoint
```

---

## 🌐 Base URLs

| Environment | URL |
|------------|-----|
| Production | `https://api.korenet.cloud` |
| Vault API | `https://vault.korenet.cloud` |
| Open Banking | `https://openbanking.korenet.cloud` |
| Sandbox | `https://sandbox-api.korenet.cloud` |

---

## 📖 How to Use These Files

### Option 1: Swagger UI

1. Visit https://editor.swagger.io
2. Upload any of the `.json` or `.yaml` files
3. Explore the API interactively

### Option 2: Postman

1. Open Postman
2. Import → Upload Files
3. Select the OpenAPI files
4. Configure authentication with your JWT token

### Option 3: Code Generation

Generate client libraries using OpenAPI Generator:

```bash
# Install OpenAPI Generator
npm install -g @openapitools/openapi-generator-cli

# Generate Python client
openapi-generator-cli generate \
  -i KoreNet-API-v1-swagger.json \
  -g python \
  -o ./python-client

# Generate Ruby client
openapi-generator-cli generate \
  -i KoreNet-API-v1-swagger.json \
  -g ruby \
  -o ./ruby-client

# Generate TypeScript client
openapi-generator-cli generate \
  -i KoreNet-API-v1-swagger.json \
  -g typescript-axios \
  -o ./typescript-client
```

---

## 🔍 API Categories

### By Functionality

**Financial Operations:**
- korepay-api.yaml
- korepayx-api.yaml
- treasury-api.yaml
- settlement-api.yaml

**Vault & Security:**
- paylockx-api.yaml
- vaults-api.yaml
- sentinel-api.yaml

**Ledger & Accounting:**
- ledger-api.yaml
- trace-api.yaml

**Compliance & Reporting:**
- rrr-api.yaml
- KoreNet-OpenBanking-API-v1-swagger.json

**Regional Services:**
- sahara-sands-api.yaml
- korenow-api.yaml

---

## 📊 API Comparison

| API | Endpoints | Authentication | Rate Limit |
|-----|-----------|----------------|------------|
| KoreNet API | 200+ | JWT + mTLS | 1000/min |
| KorePay | 50+ | JWT | 500/min |
| PayLockX | 30+ | JWT + mTLS | 200/min |
| Treasury | 40+ | JWT + mTLS | 300/min |
| Sentinel | 25+ | JWT | 1000/min |

---

## 🛠️ Common Operations

### Get Vault Balance

**API:** paylockx-api.yaml  
**Endpoint:** `GET /api/vault/balance`  
**Authentication:** JWT Bearer token

### Execute Transfer

**API:** korepay-api.yaml  
**Endpoint:** `POST /api/transfer/vault-to-vault`  
**Authentication:** JWT Bearer token + mTLS (recommended)

### Get Transaction History

**API:** trace-api.yaml  
**Endpoint:** `GET /api/transactions/history`  
**Authentication:** JWT Bearer token

### Generate Compliance Report

**API:** rrr-api.yaml  
**Endpoint:** `POST /api/compliance/generate-report`  
**Authentication:** JWT Bearer token + mTLS

---

## 📞 Support

For API documentation questions:
- **Email:** api-docs@korenet.cloud
- **Technical Support:** dev-support@korenet.cloud
- **Documentation Portal:** https://docs.korenet.cloud

---

## 📝 Version Information

- **API Version:** v1
- **OpenAPI Specification:** 3.0.0
- **Last Updated:** November 7, 2025
- **Documentation Format:** OpenAPI 3.0 (JSON & YAML)

---

**Kore Collective (Pty) Ltd**  
**Registration Number:** 2020/118214/07  
**Generated:** November 7, 2025
