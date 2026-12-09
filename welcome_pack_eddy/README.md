# KoreNet Developer Welcome Pack
## User: eddy@korenet.vip

---

**Kore Collective (Pty) Ltd**  
Registration Number: 2020/118214/07  
Date: November 7, 2025

---

## Welcome to KoreNet!

This welcome pack contains everything you need to get started with the KoreNet Universal Payment Gateway and Settlement System as a developer.

## 📋 Table of Contents

1. [Account Credentials](#account-credentials)
2. [Client Certificate](#client-certificate)
3. [JWT Authentication](#jwt-authentication)
4. [API Documentation](#api-documentation)
5. [Quick Start Guide](#quick-start-guide)
6. [Rails Integration](#rails-integration)
7. [Support & Resources](#support--resources)

---

## 🔐 Account Credentials

**Username:** `eddy@korenet.vip`  
**Password:** `<redacted:rotate>`  
**Role:** Developer  
**Permissions:** transfers.read, transfers.write, korevault.read, korevault.write, pdf.view, developer.access, rails.access

**Password Hash (SHA256):**
```
30e8f53e96355d3292746c848e745114bf982d43708b9851a80a8888b5b1fb92
```

---

## 📜 Client Certificate

Your mTLS client certificate has been generated and is included in the `certificates/` directory.

### Certificate Details

- **Common Name (CN):** eddy@korenet.vip
- **Organization:** KoreNet
- **Organizational Unit:** Development
- **Country:** ZA (South Africa)
- **State:** Gauteng
- **Locality:** Johannesburg
- **Valid From:** November 7, 2025
- **Valid Until:** November 7, 2026 (365 days)
- **Key Size:** 4096-bit RSA
- **Certificate Password:** `<redacted:rotate>`

### Certificate Files

- `eddy-korenet-client.crt` - Certificate (public key)
- `eddy-korenet-client.key` - Private key
- `eddy-korenet-client.csr` - Certificate signing request
- `eddy-korenet-client.pfx` - PFX/PKCS12 bundle (includes certificate + private key, password protected)
- `eddy-korenet-client.pem` - PEM bundle (certificate + private key in one file)

### Certificate Fingerprint

**SHA1 Fingerprint:**
```
82:A3:DE:AA:66:90:84:37:82:D0:83:88:D3:C4:7B:92:40:D9:06:9F
```

---

## 🎫 JWT Authentication

Your JWT token has been pre-generated and is valid for 365 days.

### JWT Token

```
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3OTQwMjQ2MTYsImlhdCI6MTc2MjQ4ODYxNiwic3ViIjoiZWRkeUBrb3JlbmV0LnZpcCIsIm5hbWUiOiJFZGR5IERldmVsb3BlciIsInVzZXJuYW1lIjoiZWRkeUBrb3JlbmV0LnZpcCIsImVtYWlsIjoiZWRkeUBrb3JlbmV0LnZpcCIsInJvbGUiOiJkZXZlbG9wZXIiLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQucmVhZCxrb3JldmF1bHQud3JpdGUscGRmLnZpZXcsZGV2ZWxvcGVyLmFjY2VzcyxyYWlscy5hY2Nlc3MiLCJwZXJtaXNzaW9ucyI6InZhdWx0OnJlYWQsdmF1bHQ6dXBkYXRlLHRyYW5zZmVyOmV4ZWN1dGUsdHJhbnNmZXI6cmVhZCxibG9ja2NoYWluOmFjY2VzcyxkZXZlbG9wZXI6YWNjZXNzLHJhaWxzOmZ1bGxfYWNjZXNzLGFwaTpyZWFkLGFwaTp3cml0ZSIsInZhdWx0X2FjY2VzcyI6WyJyZWFkIiwid3JpdGUiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsInBhc3N3b3JkX2hhc2giOiIzMGU4ZjUzZTk2MzU1ZDMyOTI3NDZjODQ4ZTc0NTExNGJmOTgyZDQzNzA4Yjk4NTFhODBhODg4OGI1YjFmYjkyIiwiYXV0aF9tZXRob2QiOiJjbGllbnRfY2VydF9vcl9qd3QiLCJjbGllbnRfY2VydF9jbiI6ImVkZHlAa29yZW5ldC52aXAifQ.KVqiqOcRY3cluLUyncVWnzaaoBgVpiJdt3PNLzk_LXo
```

### JWT Token Details

- **Issuer:** korenet.cloud
- **Audience:** api.korenet.cloud
- **Subject:** eddy@korenet.vip
- **Issued At:** November 7, 2025
- **Expires:** November 7, 2026
- **Algorithm:** HS256 (HMAC-SHA256)

### Environment Variable Setup

```bash
export EDDY_JWT_TOKEN='eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3OTQwMjQ2MTYsImlhdCI6MTc2MjQ4ODYxNiwic3ViIjoiZWRkeUBrb3JlbmV0LnZpcCIsIm5hbWUiOiJFZGR5IERldmVsb3BlciIsInVzZXJuYW1lIjoiZWRkeUBrb3JlbmV0LnZpcCIsImVtYWlsIjoiZWRkeUBrb3JlbmV0LnZpcCIsInJvbGUiOiJkZXZlbG9wZXIiLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQucmVhZCxrb3JldmF1bHQud3JpdGUscGRmLnZpZXcsZGV2ZWxvcGVyLmFjY2VzcyxyYWlscy5hY2Nlc3MiLCJwZXJtaXNzaW9ucyI6InZhdWx0OnJlYWQsdmF1bHQ6dXBkYXRlLHRyYW5zZmVyOmV4ZWN1dGUsdHJhbnNmZXI6cmVhZCxibG9ja2NoYWluOmFjY2VzcyxkZXZlbG9wZXI6YWNjZXNzLHJhaWxzOmZ1bGxfYWNjZXNzLGFwaTpyZWFkLGFwaTp3cml0ZSIsInZhdWx0X2FjY2VzcyI6WyJyZWFkIiwid3JpdGUiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsInBhc3N3b3JkX2hhc2giOiIzMGU4ZjUzZTk2MzU1ZDMyOTI3NDZjODQ4ZTc0NTExNGJmOTgyZDQzNzA4Yjk4NTFhODBhODg4OGI1YjFmYjkyIiwiYXV0aF9tZXRob2QiOiJjbGllbnRfY2VydF9vcl9qd3QiLCJjbGllbnRfY2VydF9jbiI6ImVkZHlAa29yZW5ldC52aXAifQ.KVqiqOcRY3cluLUyncVWnzaaoBgVpiJdt3PNLzk_LXo'
```

---

## 📚 API Documentation

Comprehensive OpenAPI/Swagger documentation for all KoreNet APIs is included in the `openapi_docs/` directory.

### Available API Documentation

1. **KoreNet-API-v1-swagger.json** - Main KoreNet API (576KB)
2. **KoreNet-OpenBanking-API-v1-swagger.json** - Open Banking API (332KB)
3. **korenet-api.yaml** - Core KoreNet API specification
4. **korepay-api.yaml** - Payment processing API
5. **korepayx-api.yaml** - Advanced payment features
6. **paylockx-api.yaml** - Vault and escrow operations
7. **sentinel-api.yaml** - Security and monitoring
8. **treasury-api.yaml** - Treasury management
9. **ledger-api.yaml** - Ledger operations
10. **vaults-api.yaml** - Vault management
11. **settlement-api.yaml** - Settlement processing
12. **trace-api.yaml** - Transaction tracing
13. **rrr-api.yaml** - Regulatory reporting
14. **sahara-sands-api.yaml** - Regional operations

### API Base URLs

- **Production:** `https://api.korenet.cloud`
- **Vault API:** `https://vault.korenet.cloud`
- **Sandbox:** `https://sandbox-api.korenet.cloud`

---

## 🚀 Quick Start Guide

### 1. Test API Health Check

```bash
curl -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     https://api.korenet.cloud/api/health
```

### 2. Test with Client Certificate

```bash
curl --cert certificates/eddy-korenet-client.pem \
     --key certificates/eddy-korenet-client.key \
     -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     https://api.korenet.cloud/api/health
```

### 3. Test with PFX Certificate

```bash
curl --cert-type P12 \
     --cert certificates/eddy-korenet-client.pfx:<redacted:rotate> \
     -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     https://api.korenet.cloud/api/health
```

### 4. Get Vault Balance

```bash
curl -X GET \
     -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     https://api.korenet.cloud/api/vault/balance
```

### 5. Execute Vault Transfer

```bash
curl -X POST \
     -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "fromVaultId": "your-vault-id",
       "toVaultId": "recipient-vault-id",
       "amount": 1000,
       "currency": "USD",
       "signers": ["eddy@korenet.vip"]
     }' \
     https://api.korenet.cloud/api/transfer/vault-to-vault
```

---

## 🛠️ Rails Integration

A complete Rails integration module is provided in the repository at `tools/rails_config_eddy.rb`.

### Setup Instructions

1. Copy the Rails configuration to your Rails application:

```bash
cp tools/rails_config_eddy.rb config/initializers/korenet_auth.rb
```

2. Set environment variables in your Rails application:

```bash
export EDDY_EMAIL="eddy@korenet.vip"
export EDDY_PASSWORD="<redacted:rotate>"
export EDDY_CERT_PASSWORD="<redacted:rotate>"
export JWT_SECRET="KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
```

3. Copy certificates to your Rails application:

```bash
mkdir -p certs
cp certificates/* certs/
```

### Rails Usage Examples

```ruby
# Authenticate user
KoreNetAuth.authenticate_user('eddy@korenet.vip', '<redacted:rotate>')

# Generate JWT token
token = KoreNetAuth.generate_jwt_token('eddy@korenet.vip')

# Verify JWT token
payload = KoreNetAuth.verify_jwt_token(token)

# Make API request
result = KoreNetAuth.api_request('/api/health')

# Get vault balance
balance = KoreNetAuth.api_request('/api/vault/balance')

# Execute transfer with client certificate
result = KoreNetAuth.api_request(
  '/api/transfer/vault-to-vault',
  method: :post,
  body: {
    fromVaultId: 'vault-123',
    toVaultId: 'vault-456',
    amount: 1000,
    currency: 'USD',
    signers: ['eddy@korenet.vip']
  },
  use_cert: true
)
```

---

## 📖 Support & Resources

### Documentation

- **API Documentation:** See `openapi_docs/` directory
- **Developer Portal:** https://docs.korenet.cloud
- **API Reference:** https://api.korenet.cloud/swagger

### Support Channels

- **Email:** support@korenet.cloud
- **Technical Support:** dev-support@korenet.cloud
- **Emergency:** emergency@korenet.cloud

### Important Links

- **Production API:** https://api.korenet.cloud
- **Vault API:** https://vault.korenet.cloud
- **Admin Portal:** https://admin.korenet.cloud
- **Monitoring:** https://sentinel.korenet.cloud

### Security Best Practices

1. **Never commit certificates or private keys to version control**
2. **Store credentials in environment variables or secure vaults**
3. **Rotate JWT tokens before expiration (current token expires November 7, 2026)**
4. **Use mTLS (client certificates) for production environments**
5. **Monitor API usage through the Sentinel dashboard**
6. **Report security issues immediately to security@korenet.cloud**

### Rate Limits

- **Standard:** 1000 requests per minute
- **Burst:** 100 requests per second
- **Daily:** 100,000 requests per day

### Compliance

KoreNet is compliant with:
- SARB (South African Reserve Bank) regulations
- PCI DSS Level 1
- ISO 27001
- GDPR
- Basel III capital requirements

---

## 📝 Notes

- Your JWT token is valid for 365 days (expires November 7, 2026)
- Your client certificate is valid for 365 days (expires November 7, 2026)
- Both credentials should be rotated before expiration
- Contact support@korenet.cloud for credential rotation assistance

---

**Generated:** November 7, 2025  
**Kore Collective (Pty) Ltd**  
**Registration Number:** 2020/118214/07

---

## 🎉 Welcome to the KoreNet Developer Community!

We're excited to have you on board. If you have any questions or need assistance, don't hesitate to reach out to our support team.

Happy coding! 🚀
