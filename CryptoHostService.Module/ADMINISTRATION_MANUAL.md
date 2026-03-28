# CryptoHost Service Administration Manual

## Overview

The CryptoHost Service is an advanced file processing, escrow, and compliance service for the KoreNet infrastructure. This service provides secure file processing capabilities for financial documents, smart contract escrow functionality, and comprehensive compliance reporting.

**Service Version**: 77777.7.7  
**Patented Technology**: Livinci Codex, General Benjii, KoreID  
**Production URL**: https://cryptohost.korenet.cloud

## Architecture

### Service Components

The CryptoHost Service is built on Node.js with Express and consists of the following components:

**Core Server** (`src/server.js`): Main Express application handling HTTP requests, middleware configuration, and route registration. The server runs on port 8080 by default and includes comprehensive security middleware (Helmet, CORS, rate limiting).

**Authentication Module** (`src/routes/authRoutes.js`): Handles bearer token and password-based authentication for superadmin access.

**KoreHost Module** (`src/routes/korehostRoutes.js`): Manages file upload, decryption, escrow contracts, and compliance reporting.

**Dashboard Module** (`src/routes/dashboardRoutes.js`): Provides dashboard API endpoints for monitoring and management.

**Admin Module** (`src/routes/adminRoutes.js`): Administrative operations and system management.

### Deployment Architecture

The service is deployed as part of the KoreNet umbrella Helm chart on Azure Kubernetes Service (AKS):

- **Cluster**: akskoreneet (korenetprod resource group)
- **Namespace**: korenet
- **Container Registry**: korenetsacr.azurecr.io
- **Image**: korenetsacr.azurecr.io/cryptohost-service:77777.7.7
- **Ingress**: cryptohost.korenet.cloud with TLS termination

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `NODE_ENV` | Environment mode | production |
| `PORT` | Server port | 8080 |
| `LOG_LEVEL` | Logging level | info |
| `CRYPTOHOST_SUPERADMIN_PASSWORD_HASH` | Hashed superadmin password | Required |
| `RSA_PRIVATE_KEY` | RSA private key for decryption | Required |
| `ALLOWED_ORIGINS` | CORS allowed origins | https://cryptohost.korenet.cloud |

### Helm Chart Configuration

The CryptoHost service is configured in the korenet-umbrella chart at:
`Infrastructure/helm/korenet-umbrella/charts/cryptohost/values.yaml`

Key configuration options:

```yaml
replicaCount: 2
image:
  repository: korenetsacr.azurecr.io/cryptohost-service
  tag: "77777.7.7"
  pullPolicy: Always
service:
  type: ClusterIP
  port: 8080
  targetPort: 8080
ingress:
  enabled: true
  className: nginx
  hosts:
    - host: cryptohost.korenet.cloud
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: korenetcloud
      hosts:
        - cryptohost.korenet.cloud
```

## API Endpoints

### Health and Monitoring

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check endpoint |
| `/healthz` | GET | Kubernetes liveness probe |
| `/metrics` | GET | Service metrics |
| `/` | GET | Service information |
| `/api` | GET | API documentation |

### Authentication Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/cryptohost/auth-status` | GET | Check authentication status |
| `/api/v1/cryptohost/superadmin` | GET | Superadmin access verification |
| `/api/v1/cryptohost/system-status` | GET | System status with authentication |
| `/api/v1/cryptohost/admin-action` | POST | Execute admin actions |
| `/api/v1/cryptohost/login` | POST | Password-based login |

### KoreHost Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/korehost/upload` | POST | Upload .cef, .fin, .dll files |
| `/api/korehost/decrypt` | POST | Decrypt uploaded files |
| `/api/korehost/escrow` | POST | Create smart contract escrow |
| `/api/korehost/compliance` | POST | Submit compliance reports |
| `/api/korehost/status` | GET | Service status and capabilities |

### Dashboard Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/dashboard/*` | Various | Dashboard API operations |
| `/dashboard` | GET | Static dashboard UI |

## Security

### Authentication Methods

**Bearer Token Authentication**: Use the `Authorization` header with a valid bearer token.

```bash
curl -H "Authorization: Bearer <token>" https://cryptohost.korenet.cloud/api/v1/cryptohost/auth-status
```

**Password Authentication**: Use the login endpoint with email and password.

```bash
curl -X POST https://cryptohost.korenet.cloud/api/v1/cryptohost/login \
     -H "Content-Type: application/json" \
     -d '{"email": "admin@korenet.cloud", "password": "<password>"}'
```

### Security Features

- **PBKDF2 Password Hashing**: 100,000 iterations with SHA-256
- **Rate Limiting**: 100 requests per 15 minutes per IP (configurable)
- **Helmet Security**: Comprehensive security headers including CSP
- **CORS Protection**: Configurable origin restrictions
- **Input Validation**: Joi schema validation on all inputs
- **TLS/SSL**: All traffic encrypted via ingress TLS termination

### Rate Limiting

The service implements rate limiting to prevent abuse:
- Window: 15 minutes
- Max requests: 100 per IP
- Excluded paths: /health, /healthz, /metrics, kube-probe requests

## Operations

### Deployment

Deploy or upgrade the CryptoHost service using the korenet-umbrella Helm chart:

```bash
# Deploy using umbrella chart
helm upgrade --install korenet ./Infrastructure/helm/korenet-umbrella \
  -f ./Infrastructure/helm/prod-values-akskoreneet.yaml \
  --namespace korenet \
  --atomic --timeout 20m
```

### Health Checks

**Liveness Probe**: The service exposes `/healthz` for Kubernetes liveness checks.

**Readiness Probe**: The service exposes `/health` for readiness checks.

```bash
# Check service health
curl https://cryptohost.korenet.cloud/health

# Expected response:
{
  "status": "healthy",
  "timestamp": "2025-12-25T19:00:00.000Z",
  "uptime": 86400,
  "version": "1.0.0",
  "service": "cryptohost-service"
}
```

### Monitoring

**Metrics Endpoint**: Access service metrics at `/metrics`.

```bash
curl https://cryptohost.korenet.cloud/metrics
```

**Logging**: The service uses structured logging via Winston with configurable log levels.

### Scaling

The service supports horizontal pod autoscaling:

```yaml
autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilizationPercentage: 80
```

## File Processing

### Supported File Formats

| Extension | Description |
|-----------|-------------|
| `.cef` | Corporate Exchange Format |
| `.fin` | Financial Instrument Notation |
| `.dll` | Dynamic Link Library |

### Upload Process

1. Files are uploaded via multipart form data to `/api/korehost/upload`
2. Files are validated for supported extensions
3. Files are stored temporarily for processing
4. A session ID is returned for subsequent operations

```bash
curl -X POST https://cryptohost.korenet.cloud/api/korehost/upload \
     -F "files=@document.cef" \
     -F "files=@report.fin"
```

### Decryption Process

1. Provide session ID and encrypted file content
2. RSA-2048 decryption is applied
3. Decrypted content is returned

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

### Creating Escrow

Create smart contract escrow for secure transactions:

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

### Escrow Features

- Multi-party escrow support
- Multiple asset types (USDT, ETH, BTC, etc.)
- Automated release conditions
- Dispute resolution mechanisms

## Compliance Reporting

### Supported Frameworks

- ISO 27001 (Information Security)
- SOC 2 (Service Organization Controls)
- PCI DSS (Payment Card Industry)
- GDPR (General Data Protection)
- CCPA (California Consumer Privacy)
- Basel III (Banking Regulations)

### Submitting Reports

```bash
curl -X POST https://cryptohost.korenet.cloud/api/korehost/compliance \
     -H "Content-Type: application/json" \
     -d '{
       "compliance_notes": "Monthly compliance review completed",
       "timestamp": "2025-12-25T07:50:24Z"
     }'
```

## Troubleshooting

### Common Issues

**Service Unavailable (503)**
- Check pod status: `kubectl get pods -n korenet -l app=cryptohost`
- Check pod logs: `kubectl logs -n korenet -l app=cryptohost`
- Verify ingress configuration: `kubectl get ingress -n korenet`

**Authentication Failures**
- Verify bearer token is valid and not expired
- Check CRYPTOHOST_SUPERADMIN_PASSWORD_HASH environment variable
- Ensure CORS origins are correctly configured

**File Upload Failures**
- Check file size limits (default 10MB)
- Verify file extension is supported (.cef, .fin, .dll)
- Check rate limiting status

**TLS/SSL Issues**
- Verify korenetcloud TLS secret exists: `kubectl get secret korenetcloud -n korenet`
- Check certificate expiration
- Verify ingress TLS configuration

### Log Analysis

Access service logs:

```bash
# Get pod logs
kubectl logs -n korenet -l app=cryptohost --tail=100

# Stream logs
kubectl logs -n korenet -l app=cryptohost -f
```

### Performance Tuning

- Adjust replica count based on load
- Configure rate limiting thresholds
- Optimize file processing batch sizes
- Monitor memory usage for large file operations

## Maintenance

### Backup Procedures

- Configuration is stored in Helm values (version controlled)
- Secrets are stored in Azure Key Vault (korenet-kv)
- No persistent data storage in the service itself

### Upgrade Procedures

1. Update image tag in values.yaml
2. Run Helm upgrade with atomic flag
3. Monitor rollout status
4. Verify health endpoints

```bash
# Upgrade with rollback on failure
helm upgrade korenet ./Infrastructure/helm/korenet-umbrella \
  -f ./Infrastructure/helm/prod-values-akskoreneet.yaml \
  --namespace korenet \
  --atomic --timeout 20m
```

### Rollback Procedures

```bash
# List release history
helm history korenet -n korenet

# Rollback to previous release
helm rollback korenet -n korenet
```

## Support

For technical support and additional documentation, contact the KoreNet development team.

**Documentation**: https://docs.korenet.cloud  
**Support Email**: support@korenet.cloud  
**GitHub**: https://github.com/Kore-Collective-Pty-Ltd/KoreNet
