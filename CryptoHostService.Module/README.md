# CryptoHost Service

**SSH CRYPTOHOST v1.0** - Advanced file processing, escrow, and compliance service for KoreNet infrastructure.

## Overview

The CryptoHost Service provides secure file processing capabilities for financial documents (.cef, .fin, .dll), smart contract escrow functionality, and comprehensive compliance reporting. This service is patented by Livinci Codex • General Benjii • KoreID.

## Features

- **File Processing**: Upload and decrypt .cef, .fin, .dll financial documents
- **RSA Decryption**: Advanced RSA-2048 encryption/decryption capabilities
- **KoreSafe Integration**: Quantum-protected transaction processing
- **Smart Contract Escrow**: Automated escrow contract creation and management
- **Compliance Reporting**: Multi-framework compliance (ISO 27001, SOC 2, PCI DSS, GDPR, CCPA, Basel III)
- **Authentication**: Bearer token and password-based superadmin authentication
- **Monitoring**: Comprehensive metrics and health checking

## Authentication

### Bearer Token Authentication
```bash
curl -H "Authorization: Bearer test_superadmin_token_bryan_korenet_cloud" \
     https://cryptohost.korenet.cloud/api/v1/cryptohost/auth-status
```

### Password Authentication
```bash
curl -X POST https://cryptohost.korenet.cloud/api/v1/cryptohost/login \
     -H "Content-Type: application/json" \
     -d '{"email": "bryan@korenet.cloud", "password": "<redacted:rotate>"}'
```

### Valid Bearer Tokens
- `test_superadmin_token_bryan_korenet_cloud`
- `controlcenter_admin_token_2025`
- `bryan_korenet_superadmin_access`

## API Endpoints

### Authentication Endpoints
- `GET /api/v1/cryptohost/auth-status` - Check authentication status
- `GET /api/v1/cryptohost/superadmin` - Superadmin access verification
- `GET /api/v1/cryptohost/system-status` - System status with authentication
- `POST /api/v1/cryptohost/admin-action` - Execute admin actions
- `POST /api/v1/cryptohost/login` - Password-based login

### KoreHost Endpoints
- `POST /api/korehost/upload` - Upload .cef, .fin, .dll files
- `POST /api/korehost/decrypt` - Decrypt uploaded files
- `POST /api/korehost/escrow` - Create smart contract escrow
- `POST /api/korehost/compliance` - Submit compliance reports
- `GET /api/korehost/status` - Service status and capabilities

### System Endpoints
- `GET /health` - Health check
- `GET /metrics` - Service metrics
- `GET /` - Service information

## Environment Variables

```bash
NODE_ENV=production
PORT=8080
LOG_LEVEL=info
CRYPTOHOST_SUPERADMIN_PASSWORD_HASH=<generated_hash>
RSA_PRIVATE_KEY=<rsa_private_key>
ALLOWED_ORIGINS=https://cryptohost.korenet.cloud,https://korenet.cloud
```

## Development

### Setup
```bash
npm install
npm run dev
```

### Testing
```bash
npm test
npm run lint
```

### Production Setup
```bash
npm run production-setup
npm run build
npm start
```

## Docker Deployment

```bash
docker build -t cryptohost-service .
docker run -p 8080:8080 -e NODE_ENV=production cryptohost-service
```

## File Processing

### Supported Formats
- `.cef` - Corporate Exchange Format
- `.fin` - Financial Instrument Notation
- `.dll` - Dynamic Link Library

### Upload Example
```bash
curl -X POST https://cryptohost.korenet.cloud/api/korehost/upload \
     -F "files=@document.cef" \
     -F "files=@report.fin"
```

### Decryption Example
```bash
curl -X POST https://cryptohost.korenet.cloud/api/korehost/decrypt \
     -H "Content-Type: application/json" \
     -d '{
       "session_id": "session_123",
       "encrypted_files": [
         {
           "filename": "document.cef",
           "content": "base64_encoded_content",
           "type": ".cef"
         }
       ]
     }'
```

## Escrow Contracts

### Create Escrow
```bash
curl -X POST https://cryptohost.korenet.cloud/api/korehost/escrow \
     -H "Content-Type: application/json" \
     -d '{
       "party_a": "0x1234...abcd",
       "party_b": "0x5678...efgh",
       "asset_type": "USDT",
       "amount": 1000
     }'
```

## Compliance Reporting

### Submit Report
```bash
curl -X POST https://cryptohost.korenet.cloud/api/korehost/compliance \
     -H "Content-Type: application/json" \
     -d '{
       "compliance_notes": "Monthly compliance review completed",
       "timestamp": "2025-08-24T07:50:24Z"
     }'
```

## Security Features

- **PBKDF2 Password Hashing**: 100,000 iterations with SHA-256
- **Rate Limiting**: 100 requests per 15 minutes per IP
- **Helmet Security**: Comprehensive security headers
- **CORS Protection**: Configurable origin restrictions
- **Input Validation**: Joi schema validation
- **Error Handling**: Secure error responses
- **Audit Logging**: Comprehensive operation logging

## Monitoring

### Health Check
```bash
curl https://cryptohost.korenet.cloud/health
```

### Metrics
```bash
curl https://cryptohost.korenet.cloud/metrics
```

## Production Deployment

The service is deployed as part of the KoreNet umbrella chart at `cryptohost.korenet.cloud` with:
- SSL/TLS termination
- Horizontal pod autoscaling
- Network policies
- Service mesh integration
- Comprehensive monitoring

## Support

For technical support and documentation, contact the KoreNet development team.

**Patented Technology**: Livinci Codex • General Benjii • KoreID
