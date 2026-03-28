# KoreVault Full-Scale Deployment Guide

This guide explains how to deploy KoreVault using the `deploy_korevault_full_scale.sh` script, which integrates with the existing KoreNet infrastructure.

## Overview

The KoreVault deployment script provides a comprehensive, production-ready deployment solution that includes:

- **Database backup and migration management**
- **Secret management for JWT/HMAC signing**
- **Kubernetes manifest generation and application**
- **E2E testing with payment flow validation**
- **L2 bridge integration via KoreBridge module**
- **Monitoring and health checks**
- **Idempotent operations with dry-run support**

## Prerequisites

### Required Tools
- `kubectl` - Kubernetes CLI
- `helm` - Helm package manager
- `jq` - JSON processor
- `curl` - HTTP client
- `openssl` - Cryptographic toolkit
- `tar` - Archive utility

### Kubernetes Access
- Valid kubectl context pointing to target cluster
- Appropriate RBAC permissions for namespace creation and resource management
- Access to Azure Container Registry (korenetsacr.azurecr.io)

### Environment Variables

The script requires the following environment variables:

```bash
# Database Configuration
export KV_DB_DSN="postgresql://user:pass@host:5432/korevault"

# Container Images
export KV_API_IMAGE="korenetsacr.azurecr.io/korevault:77777.7.7-api:77777.7.7"
export KV_WORKER_IMAGE="korenetsacr.azurecr.io/korevault:77777.7.7-worker:77777.7.7"
export KV_MIGRATION_IMAGE="korenetsacr.azurecr.io/korevault:77777.7.7-migrate:77777.7.7"

# Security (Base64 encoded)
export KV_JWT_SECRET_B64="<base64-encoded-jwt-secret>"
export KV_HMAC_KEY_B64="<base64-encoded-hmac-key>"
```

## Deployment Process

### 1. Basic Deployment

```bash
# Make script executable
chmod +x deploy_korevault_full_scale.sh

# Run deployment with default settings
./deploy_korevault_full_scale.sh
```

### 2. Custom Configuration

```bash
# Use custom environment file and namespace
./deploy_korevault_full_scale.sh /path/to/custom/.env custom-namespace
```

### 3. Dry Run Mode

```bash
# Test deployment without making changes
DRY_RUN=true ./deploy_korevault_full_scale.sh
```

## Deployment Phases

The script executes 12 main phases:

### Phase 0: Sanity & Context
- Validates kubectl context
- Checks required tools
- Logs deployment parameters

### Phase 1: Namespace Management
- Creates target namespace if it doesn't exist
- Follows KoreNet namespace patterns

### Phase 2: Backup Operations
- **Database Backup**: Creates logical backup via PostgreSQL job
- **Configuration Backup**: Saves ConfigMaps and secrets metadata

### Phase 3: Secret Reconciliation
- Creates/updates `korevault-signing` secret
- Manages JWT and HMAC keys securely

### Phase 4: Manifest Application
- Generates KoreVault Kubernetes manifests if needed
- Applies deployments, services, and ingress configurations
- Integrates with existing L2 bridge manifests

### Phase 5: Database Migrations
- Runs schema migrations via dedicated job
- Uses `KV_MIGRATION_IMAGE` for migration execution

### Phase 6: Deployment Readiness
- Waits for API and worker deployments to be ready
- Validates pod health and availability

### Phase 7: Vault Synchronization
- Executes ledger reconciliation
- Performs settlement operations
- Pushes audit data to processor

### Phase 8: Card Token Refresh
- Updates payment processor card tokens
- Refreshes BIN mapping data

### Phase 9: Webhook Configuration
- Configures processor webhooks
- Sets up event subscriptions for payment flows

### Phase 10: L2 Bridge Integration
- Applies L2 bridge manifests if present
- Integrates with KoreNet's KoreBridge module

### Phase 11: E2E Testing
- Creates payment intent
- Tests authorization flow
- Validates capture and refund operations

### Phase 12: Post-Deploy Validation
- Checks pod status and health
- Validates monitoring integration
- Provides access information

## Integration with KoreNet

### Domain Structure
KoreVault integrates with KoreNet's domain architecture:
- **API Access**: `https://vault.korenet.cloud`
- **Health Monitoring**: `https://health.korevault.com/api/v3`
- **Compliance**: `https://compliance.korevault.com/active-checks`

### Service Integration
- **KoreVault.Master**: Provides master vault controller endpoints
- **KoreBridge.Module**: Handles L2 bridge functionality
- **KoreNet API**: Main ecosystem API at `https://api.korenet.cloud`

### Monitoring Integration
- Compatible with KoreNet's Prometheus monitoring
- Integrates with existing observability stack
- Provides custom metrics for vault operations

## Configuration Files

### Environment Configuration
The script can use environment files for configuration:

```bash
# config/.env.korevault
export KV_DB_DSN="postgresql://korevault:password@postgresql:5432/korevault"
export KV_API_IMAGE="korenetsacr.azurecr.io/korevault:77777.7.7-api:v1.2.0"
# ... additional configuration
```

### Generated Manifests
If manifests don't exist, the script generates:
- **API Deployment**: KoreVault API service with health checks
- **Worker Deployment**: Background processing service
- **Ingress Configuration**: External access via vault.korenet.cloud

## Troubleshooting

### Common Issues

1. **Missing Environment Variables**
   ```bash
   ERROR: KV_JWT_SECRET_B64 is required
   ```
   Solution: Ensure all required environment variables are set

2. **Kubectl Context Issues**
   ```bash
   ERROR: No kubectl context found; authenticate first
   ```
   Solution: Configure kubectl with valid cluster credentials

3. **Image Pull Errors**
   ```bash
   ERROR: Failed to pull image korenetsacr.azurecr.io/korevault:77777.7.7-api:77777.7.7
   ```
   Solution: Verify ACR access and image availability

4. **Database Connection Issues**
   ```bash
   ERROR: Migrations job failed
   ```
   Solution: Verify KV_DB_DSN connectivity and credentials

### Validation Commands

```bash
# Check deployment status
kubectl get pods -n korevault

# View deployment logs
kubectl logs -n korevault deployment/korevault-api

# Test API connectivity
curl -f https://vault.korenet.cloud/health

# Check KoreNet integration
curl -f https://api.korenet.cloud/api/korevaultmaster/system-status
```

## Security Considerations

### Secret Management
- JWT and HMAC keys are base64 encoded
- Secrets are managed via Kubernetes secrets
- No plaintext credentials in logs

### Network Security
- All external traffic uses HTTPS
- Internal communication via cluster DNS
- Ingress configured with TLS termination

### Backup Security
- Database backups exclude sensitive data
- Secret metadata only (no actual secret values)
- Backup retention follows organizational policies

## Production Recommendations

### Resource Allocation
- **API Pods**: 2 replicas minimum for high availability
- **Worker Pods**: 1 replica, scale based on workload
- **Database**: Dedicated PostgreSQL instance with backup strategy

### Monitoring Setup
- Configure Prometheus metrics collection
- Set up alerting for critical failures
- Monitor payment flow success rates

### Backup Strategy
- Automated daily database backups
- Configuration backup before each deployment
- Test backup restoration procedures regularly

## Support and Maintenance

### Log Locations
- Deployment logs: `./out/deploy_korevault_TIMESTAMP.log`
- Application logs: Available via `kubectl logs`
- Backup files: `./backups/` directory

### Health Endpoints
- **API Health**: `https://vault.korenet.cloud/health`
- **System Status**: `https://api.korenet.cloud/api/korevaultmaster/system-status`
- **Omniversal Manifest**: `https://api.korenet.cloud/api/korevaultmaster/omniversal-manifest`

For additional support, refer to the KoreNet documentation or contact the infrastructure team.
