# LICK Sovereign Onboarding Kit

## Overview

The LICK Sovereign Onboarding Kit is a comprehensive enterprise-grade system for onboarding sovereign entities with full JWT zero-trust enforcement, certificate automation, SLA tracking, and Postman automation.

**Owner**: General Benjii Command Center  
**Version**: 7777.7.7  
**Repository**: Kore-Collective-Pty-Ltd/KoreNet

## Features

### 1. JWT Zero-Trust Enforcement
- **RS256 Algorithm**: Industry-standard asymmetric encryption
- **JWKS URL Mandatory**: Public key distribution via JWKS endpoint
- **Issuer Format**: `https://<sovereign-domain>/auth`
- **Audience**: `LICK-SYSTEM-A1`
- **Revocation Checking**: CRL, OCSP, and JWT-blacklist support

### 2. Certificate Policy Automation
- **mTLS Required**: Mutual TLS for all sovereign communications
- **Allowed Algorithms**: RSA2048, ECDSA_P256
- **OCSP Must Staple**: Real-time certificate validation
- **Auto-Renewal**: 30 days before expiry
- **Push to Nodes**: Automatic certificate distribution

### 3. SLA Tracking & Monitoring
- **Response Time Thresholds**:
  - Critical: 3000ms
  - Warning: 5000ms
  - Fail: 8000ms
- **Uptime Target**: 99.95%
- **Auto-Ticketing**: Automatic incident creation
- **Immutable Logging**: 25-year retention

### 4. Document Validation
Required documents for sovereign onboarding:
- Articles of Incorporation
- Sovereign ID Registry
- Banking Assurance Letter
- Crypto Wallet Proof
- Sanctions Clearance
- KYC Primary
- KYC Ultimate Beneficial Owner
- AML Attestation

### 5. Postman Automation
- **Collection Generation**: Automatic API collection creation
- **Environment Generation**: Pre-configured environment variables
- **Automated Tests**: Built-in test scripts for all endpoints

## Architecture

### Components

```
LICKSovereign.Module/
├── Controllers/
│   ├── SovereignController.cs       # Sovereign registration & management
│   ├── CertificateController.cs     # Certificate operations
│   ├── HealthController.cs          # Health checks & heartbeat
│   ├── SettlementController.cs      # Settlement testing
│   └── JwtRevocationController.cs   # JWT revocation checking
├── Services/
│   ├── SovereignOnboardingService.cs      # Main orchestration
│   ├── CertificateAutomationService.cs    # Certificate management
│   ├── SLATrackingService.cs              # SLA monitoring
│   ├── JwtRevocationService.cs            # JWT validation
│   ├── DocumentValidationService.cs       # Document verification
│   └── PostmanGeneratorService.cs         # Postman automation
├── Models/
│   └── SovereignOnboardingModels.cs       # DTOs and models
├── Abstractions/
│   └── ISovereignOnboardingService.cs     # Service interfaces
└── Postman/
    ├── LICK_Sovereign_Collection.json     # Postman collection
    └── LICK_Sovereign_Environment.json    # Postman environment
```

### Technology Stack

- **.NET 9.0**: Latest .NET framework
- **ASP.NET Core**: Web API framework
- **Azure Key Vault**: Certificate and secret management
- **OpenTelemetry**: Distributed tracing
- **gRPC**: High-performance RPC
- **Kubernetes**: Container orchestration

## API Endpoints

### Sovereign Management

#### Register Sovereign
```http
POST /api/sovereign/register
Authorization: Bearer {jwt_token}
Content-Type: application/json

{
  "sovereignName": "Example Nation",
  "sovereignDomain": "example-sovereign.com",
  "jwksUrl": "https://example-sovereign.com/.well-known/jwks.json",
  "issuer": "https://example-sovereign.com/auth",
  "audience": "LICK-SYSTEM-A1",
  "certificateConfig": {
    "mtlsRequired": true,
    "algorithm": "RSA2048",
    "ocspMustStaple": true,
    "autoRenewDaysBeforeExpiry": 30
  },
  "slaConfig": {
    "criticalResponseTimeMs": 3000,
    "warningResponseTimeMs": 5000,
    "failResponseTimeMs": 8000,
    "uptimeTarget": "99.95%"
  }
}
```

#### Get SLA Metrics
```http
GET /api/sovereign/{sovereignId}/sla/metrics?startDate=2025-01-01&endDate=2025-12-31
Authorization: Bearer {jwt_token}
```

### Certificate Management

#### Get Certificate Health
```http
GET /api/certificate/status
Authorization: Bearer {jwt_token}
```

#### Renew Certificate
```http
POST /api/certificate/{sovereignId}/renew
Authorization: Bearer {jwt_token}
```

### Health & Monitoring

#### Health Check
```http
GET /api/health
```

#### Heartbeat
```http
GET /api/health/heartbeat
```

### Settlement Testing

#### Process Settlement Test
```http
POST /api/settlement/test
Authorization: Bearer {jwt_token}
Content-Type: application/json

{
  "amount": 100,
  "currency": "USD",
  "sovereignId": "sovereign-id"
}
```

### JWT Revocation

#### Check JWT Revocation
```http
POST /api/jwt/check-revocation
Authorization: Bearer {jwt_token}
Content-Type: application/json

{
  "token": "jwt-token-to-check",
  "checkMethods": ["CRL", "OCSP", "JWT-blacklist"]
}
```

### Postman Automation

#### Generate Postman Collection
```http
POST /api/sovereign/postman/collection
Authorization: Bearer {jwt_token}
Content-Type: application/json

{
  "sovereignDomain": "example-sovereign.com"
}
```

#### Generate Postman Environment
```http
POST /api/sovereign/postman/environment
Authorization: Bearer {jwt_token}
Content-Type: application/json

{
  "sovereignDomain": "example-sovereign.com",
  "jwtToken": "your-jwt-token",
  "jwksUrl": "https://example-sovereign.com/.well-known/jwks.json"
}
```

## Deployment

### Prerequisites

- Kubernetes cluster (akskoreneet)
- Azure Container Registry (korenetsacr.azurecr.io)
- Azure Key Vault (korenet-kv)
- Helm 3.x
- kubectl configured

### Build Container Image

```bash
# Build the container image
docker build -t korenetsacr.azurecr.io/licksovereign:7777.7.7 -f LICKSovereign.Module/Dockerfile .

# Push to Azure Container Registry
az acr login --name korenetsacr
docker push korenetsacr.azurecr.io/licksovereign:7777.7.7
```

### Deploy with Helm

```bash
# Deploy to Kubernetes
helm upgrade --install licksovereign \
  ./Infrastructure/helm/korenet-umbrella/charts/licksovereign \
  --namespace default \
  --create-namespace \
  --set image.tag=7777.7.7

# Verify deployment
kubectl get pods -l app.kubernetes.io/name=licksovereign
kubectl get ingress licksovereign
```

### Configuration

#### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `JWT_SECRET_KEY` | JWT signing secret | From korenet-secrets |
| `JWT__Issuer` | JWT issuer | korenet.cloud |
| `JWT__Audience` | JWT audience | api.korenet.cloud |
| `Azure__KeyVault__Uri` | Azure Key Vault URI | https://korenet-kv.vault.azure.net |
| `SLA__CriticalResponseTimeMs` | Critical SLA threshold | 3000 |
| `SLA__WarningResponseTimeMs` | Warning SLA threshold | 5000 |
| `SLA__FailResponseTimeMs` | Fail SLA threshold | 8000 |

#### Kubernetes Secrets

```bash
# Create JWT secret
kubectl create secret generic korenet-secrets \
  --from-literal=jwt-secret-key="your-jwt-secret" \
  --namespace default
```

## Usage

### 1. Import Postman Collection

1. Open Postman
2. Click "Import"
3. Select `LICKSovereign.Module/Postman/LICK_Sovereign_Collection.json`
4. Import `LICKSovereign.Module/Postman/LICK_Sovereign_Environment.json`

### 2. Configure Environment

Update the following variables in the Postman environment:
- `base_url`: https://sovereign.korenet.cloud
- `jwt_token`: Your JWT token
- `jwks_url`: Your JWKS endpoint
- `sovereign_id`: Your sovereign ID (after registration)

### 3. Register Sovereign

Run the "1) Register Sovereign" request in Postman. This will:
- Validate all required documents
- Issue mTLS certificates
- Configure SLA monitoring
- Return sovereign ID and API key

### 4. Monitor SLA

Use the "6) Get SLA Metrics" request to monitor:
- Average response times
- Uptime percentage
- SLA violations
- Auto-generated tickets

### 5. Certificate Management

- Check certificate health: "2) Certificate Health"
- Auto-renewal happens 30 days before expiry
- Manual renewal available via API

## Security

### Authentication

All endpoints (except `/health/heartbeat`) require JWT Bearer authentication:

```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

### Certificate Validation

- mTLS required for all sovereign communications
- OCSP stapling for real-time validation
- Automatic certificate rotation
- Azure Key Vault integration

### Revocation Checking

Three-layer revocation validation:
1. **CRL (Certificate Revocation List)**: Traditional revocation checking
2. **OCSP (Online Certificate Status Protocol)**: Real-time validation
3. **JWT Blacklist**: Internal blacklist management

## Monitoring

### Health Checks

```bash
# Kubernetes liveness probe
curl https://sovereign.korenet.cloud/health

# Heartbeat endpoint
curl https://sovereign.korenet.cloud/api/health/heartbeat
```

### Metrics

- Prometheus metrics exposed on `/metrics`
- OpenTelemetry tracing to Jaeger
- SLA metrics stored for 25 years

### Logging

- Structured logging with correlation IDs
- Immutable audit trail
- 25-year retention policy

## Troubleshooting

### Common Issues

#### 1. JWT Authentication Failed

```bash
# Check JWT secret
kubectl get secret korenet-secrets -o jsonpath='{.data.jwt-secret-key}' | base64 -d

# Verify JWT token
curl -H "Authorization: Bearer YOUR_TOKEN" https://sovereign.korenet.cloud/api/health
```

#### 2. Certificate Issues

```bash
# Check certificate health
curl -H "Authorization: Bearer YOUR_TOKEN" https://sovereign.korenet.cloud/api/certificate/status

# Manually renew certificate
curl -X POST -H "Authorization: Bearer YOUR_TOKEN" \
  https://sovereign.korenet.cloud/api/certificate/{sovereignId}/renew
```

#### 3. SLA Violations

```bash
# Get SLA metrics
curl -H "Authorization: Bearer YOUR_TOKEN" \
  "https://sovereign.korenet.cloud/api/sovereign/{sovereignId}/sla/metrics?startDate=2025-01-01&endDate=2025-12-31"
```

## Development

### Local Development

```bash
# Run locally
cd LICKSovereign.Module
dotnet run

# Access Swagger UI
open https://localhost:5001/swagger
```

### Testing

```bash
# Run unit tests
dotnet test

# Run integration tests
dotnet test --filter Category=Integration
```

## Support

For issues, questions, or feature requests:
- **Email**: bryan@korechain.cloud
- **Repository**: Kore-Collective-Pty-Ltd/KoreNet
- **Documentation**: https://docs.korenet.cloud

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.
