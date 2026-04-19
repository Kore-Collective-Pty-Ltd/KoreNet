# KoreNet Stripe Webhook Auto-Injection Pipeline

## Overview

The Stripe Webhook Auto-Injection Pipeline is a production-ready system that automatically registers and manages Stripe webhook endpoints across multiple environments (Sandbox, Staging, Production) with integrated Blue/Green and Canary deployment strategies.

## Features

### Core Capabilities

- **Multi-Environment Support**: Automatic webhook registration across sandbox, staging, and production environments
- **Azure Key Vault Integration**: Secure secret management using Azure Key Vault (koreconfigsa)
- **Deployment Strategies**: 
  - Rolling deployment for sandbox
  - Blue/Green deployment for staging
  - Canary deployment with gradual rollout for production
- **KoreNow Analytics Integration**: Real-time monitoring and analytics integration
- **Automated Rollback**: Automatic rollback on deployment failures
- **Production Mode**: All bridges and webhook endpoints are live with no simulation

### Security

- Non-root container execution
- Read-only root filesystem
- Azure Key Vault for secret management
- Service Principal authentication
- Rate limiting and request throttling

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Stripe Webhook Injector                      │
│                                                                 │
│  ┌──────────────┐     ┌─────────────┐     ┌────────────────┐  │
│  │   Sandbox    │     │   Staging   │     │   Production   │  │
│  │   (Rolling)  │────▶│(Blue/Green) │────▶│   (Canary)     │  │
│  └──────────────┘     └─────────────┘     └────────────────┘  │
│         │                     │                     │          │
│         │                     │                     │          │
│         ▼                     ▼                     ▼          │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Azure Key Vault (koreconfigsa)              │  │
│  │  ┌────────────────────────────────────────────────────┐  │  │
│  │  │  • STRIPE-API-KEY-SANDBOX                           │  │  │
│  │  │  • STRIPE-API-KEY-STAGING                           │  │  │
│  │  │  • STRIPE-SECRET-KEY (Production)                   │  │  │
│  │  │  • STRIPE-WEBHOOK-SECRET-*                          │  │  │
│  │  └────────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────────┘  │
│                              │                                  │
│                              ▼                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                     Stripe API                            │  │
│  │  • Webhook Endpoint Registration                          │  │
│  │  • Event Subscription Management                          │  │
│  │  • Webhook Secret Generation                              │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites

1. Azure Service Principal credentials with Key Vault access
2. Stripe API keys stored in Azure Key Vault
3. Kubernetes cluster (AKS) access
4. Helm 3.x installed

### Installation

#### 1. Deploy with Helm

```bash
# Add to umbrella chart (already configured)
helm upgrade --install korenet ./Infrastructure/helm/korenet-umbrella \
  --namespace default \
  --set stripe-webhook-injector.enabled=true \
  --wait
```

#### 2. Manual Deployment

```bash
# Deploy standalone
helm install stripe-webhook-injector \
  ./Infrastructure/helm/korenet-umbrella/charts/stripe-webhook-injector \
  --namespace default \
  --set image.tag=7.7.7
```

#### 3. GitHub Actions Workflow

Automatic deployment is configured via `.github/workflows/stripe-webhook-injector-deploy.yml`:

```bash
# Trigger manual deployment
gh workflow run stripe-webhook-injector-deploy.yml \
  --ref main \
  -f environments="sandbox,staging,production" \
  -f version="7.7.7"
```

### Local Execution

```bash
# Set up environment
export AZURE_CLIENT_ID="<your-client-id>"
export AZURE_CLIENT_SECRET="<your-client-secret>"
export AZURE_TENANT_ID="<your-tenant-id>"
export AZURE_SUBSCRIPTION_ID="<your-subscription-id>"

# Run the injector
python3 scripts/stripe_webhook_injector_production.py \
  --config stripe_korevault_integration.json \
  --vault koreconfigsa \
  --environments sandbox staging production
```

## Configuration

### Environment Configuration

The pipeline is configured via `stripe_korevault_integration.json`:

```json
{
  "stripe_korevault_integration": {
    "version": "7.7.7",
    "environments": {
      "sandbox": {
        "name": "sandbox",
        "enabled": true,
        "stripe_api_key_secret": "STRIPE-API-KEY-SANDBOX",
        "endpoint": "https://sandbox-hooks.korenet.cloud/api/v1/webhooks/stripe-vault",
        "deployment_strategy": "rolling",
        "webhook_events": [...]
      },
      "staging": {
        "name": "staging",
        "enabled": true,
        "stripe_api_key_secret": "STRIPE-API-KEY-STAGING",
        "endpoint": "https://staging-hooks.korenet.cloud/api/v1/webhooks/stripe-vault",
        "deployment_strategy": "blue_green",
        "canary_percentage": 20
      },
      "production": {
        "name": "production",
        "enabled": true,
        "stripe_api_key_secret": "STRIPE-SECRET-KEY",
        "endpoint": "https://hooks.korenet.cloud/api/v1/webhooks/stripe-vault",
        "deployment_strategy": "canary",
        "canary_percentage": 10,
        "monitoring": {
          "enabled": true,
          "error_threshold_percent": 5,
          "latency_threshold_ms": 2000
        }
      }
    }
  }
}
```

### Azure Key Vault Secrets

Required secrets in `koreconfigsa` Key Vault:

| Secret Name | Environment | Description |
|-------------|-------------|-------------|
| `STRIPE-API-KEY-SANDBOX` | Sandbox | Stripe API key for sandbox |
| `STRIPE-WEBHOOK-SECRET-SANDBOX` | Sandbox | Webhook signing secret for sandbox |
| `STRIPE-API-KEY-STAGING` | Staging | Stripe API key for staging |
| `STRIPE-WEBHOOK-SECRET-STAGING` | Staging | Webhook signing secret for staging |
| `STRIPE-SECRET-KEY` | Production | Stripe API key for production |
| `STRIPE-WEBHOOK-SECRET` | Production | Webhook signing secret for production |

### Webhook Events

The pipeline subscribes to the following Stripe events:

**Sandbox (9 events):**
- `payment_intent.succeeded`, `payment_intent.payment_failed`
- `charge.succeeded`, `charge.failed`
- `customer.subscription.*` (created, updated, deleted)
- `invoice.payment_succeeded`, `invoice.payment_failed`

**Staging (11 events):**
- All sandbox events +
- `checkout.session.completed`, `checkout.session.expired`

**Production (22 events):**
- All staging events +
- `payment_intent.canceled`, `charge.refunded`
- `customer.*` (created, updated, deleted)
- `invoice.*` (created, updated)
- `payout.*` (paid, failed)
- `transfer.*` (created, updated)

## Deployment Strategies

### Rolling Deployment (Sandbox)

Simple incremental update:
1. Register webhook endpoint
2. Verify registration
3. Complete deployment

### Blue/Green Deployment (Staging)

Zero-downtime deployment with instant switch:
1. Deploy to GREEN environment (0% traffic)
2. Health check GREEN environment
3. Gradual traffic shift (20% to GREEN)
4. Full cutover (100% to GREEN)
5. Rollback to BLUE if health checks fail

### Canary Deployment (Production)

Gradual rollout with monitoring:
1. Deploy canary with 10% traffic
2. Monitor error rates and latency
3. Increment traffic by 10% every 10 minutes
4. Automatic rollback if thresholds exceeded:
   - Error rate > 5%
   - P95 latency > 2000ms
5. Full rollout at 100% traffic

## Monitoring and Observability

### KoreNow Analytics Integration

The pipeline integrates with KoreNow for real-time analytics:
- **Analytics Endpoint**: `https://api.korenow.korenet.cloud/v1/analytics/stripe`
- **Settlement Endpoint**: `https://api.korenow.korenet.cloud/v1/settlement/instant`

### Teams Notifications

Deployment status notifications sent to:
```
https://hooks.teams.com/triggers/T09BN1H6D37/9401233304756/5e1b67c692b1b445f2cbfc3ba1036977
```

### Metrics

Prometheus metrics exposed on `/metrics`:
- Webhook registration success/failure rate
- Deployment duration
- Rollback events
- Azure Key Vault access latency

### Logs

Structured logging to stdout with:
- Environment-specific context
- Deployment strategy details
- Error traces
- Azure Key Vault access patterns

## CronJob Schedule

Automated webhook validation runs every 6 hours:
```yaml
schedule: "0 */6 * * *"
```

This ensures webhooks remain registered and functional.

## Troubleshooting

### Common Issues

#### 1. Azure Key Vault Access Denied

**Symptoms**: `403 Forbidden` errors when retrieving secrets

**Solution**:
```bash
# Verify service principal has Key Vault access
az keyvault set-policy --name koreconfigsa \
  --spn <CLIENT_ID> \
  --secret-permissions get list

# Test access
az keyvault secret show --name STRIPE-SECRET-KEY --vault-name koreconfigsa
```

#### 2. Stripe API Authentication Failed

**Symptoms**: `401 Unauthorized` from Stripe API

**Solution**:
- Verify API key is correct in Key Vault
- Check API key has not been rotated
- Ensure using correct key for environment (test vs. live)

#### 3. Webhook Already Exists

**Symptoms**: Webhook endpoint already registered

**Behavior**: Pipeline automatically updates existing webhook instead of creating duplicate

#### 4. Canary Deployment Rollback

**Symptoms**: Automatic rollback triggered

**Investigation**:
```bash
# Check KoreNow analytics for error rates
curl https://api.korenow.korenet.cloud/v1/analytics/stripe \
  -H "Authorization: Bearer <TOKEN>"

# View deployment logs
kubectl logs -l app.kubernetes.io/name=stripe-webhook-injector \
  --namespace default \
  --tail=200
```

### Debug Mode

Run with verbose output:
```bash
python3 scripts/stripe_webhook_injector_production.py \
  --config stripe_korevault_integration.json \
  --vault koreconfigsa \
  --environments production \
  --verbose
```

## Security Considerations

### Secret Management

- All API keys stored in Azure Key Vault
- No secrets in code or configuration files
- Service Principal authentication for CI/CD
- Key rotation supported without code changes

### Network Security

- TLS/SSL for all endpoints
- Ingress with nginx backend
- Rate limiting (100-500 req/min)
- IP whitelisting optional

### Container Security

- Non-root user execution (UID 1000)
- Read-only root filesystem
- No privileged escalation
- Minimal base image (python:3.11-slim)

## Integration with KoreVault

### Vault Funding

Webhook payments automatically fund the KCSA vault:
```json
{
  "vault_funding": {
    "enabled": true,
    "target_vault": "KORE-KCSA-EUR500B",
    "auto_reconciliation": true,
    "compliance_checks": ["AML", "KYC", "OFAC", "FATF"]
  }
}
```

### Settlement Processing

Instant settlement via KoreNow:
- Settlement time: ~150ms
- LICK authentication required
- Multi-signature validation
- Audit trail generation

## Maintenance

### Updating Webhook Events

1. Edit `stripe_korevault_integration.json`
2. Add/remove events in `webhook_events` array
3. Commit changes
4. Redeploy:
```bash
helm upgrade stripe-webhook-injector \
  ./Infrastructure/helm/korenet-umbrella/charts/stripe-webhook-injector \
  --reuse-values
```

### API Key Rotation

1. Generate new Stripe API key in Stripe Dashboard
2. Update secret in Azure Key Vault:
```bash
az keyvault secret set \
  --vault-name koreconfigsa \
  --name STRIPE-SECRET-KEY \
  --value "<new-api-key>"
```
3. Webhook injector will use new key on next run

### Version Upgrade

```bash
# Update image tag
helm upgrade stripe-webhook-injector \
  ./Infrastructure/helm/korenet-umbrella/charts/stripe-webhook-injector \
  --set image.tag=7.7.8 \
  --wait
```

## API Reference

### Stripe Webhook Endpoints

| Environment | Endpoint |
|-------------|----------|
| Sandbox | `https://sandbox-hooks.korenet.cloud/api/v1/webhooks/stripe-vault` |
| Staging | `https://staging-hooks.korenet.cloud/api/v1/webhooks/stripe-vault` |
| Production | `https://hooks.korenet.cloud/api/v1/webhooks/stripe-vault` |

### Health Check Endpoints

| Endpoint | Description |
|----------|-------------|
| `/health` | Overall health status |
| `/ready` | Readiness probe |
| `/live` | Liveness probe |
| `/metrics` | Prometheus metrics |

## Production Readiness

### Checklist

- [x] Azure Key Vault secrets configured
- [x] Service Principal with Key Vault access
- [x] Stripe API keys stored securely
- [x] SSL certificates configured (wildcardcloudcert)
- [x] Ingress rules created
- [x] CronJob schedule set
- [x] Monitoring configured
- [x] Teams notifications enabled
- [x] Resource limits defined
- [x] Security context applied
- [x] Health checks configured
- [x] Blue/Green deployment tested
- [x] Canary deployment tested
- [x] Rollback procedures verified

## Support

For issues or questions:
- **Email**: bryan@korenet.cloud
- **Teams**: KoreNet Teams workspace
- **GitHub Issues**: https://github.com/Kore-Collective-Pty-Ltd/KoreNet/issues

## Version History

### 7.7.7 (Current)
- Initial production release
- Multi-environment support
- Blue/Green and Canary deployment strategies
- Azure Key Vault integration
- KoreNow analytics integration
- Production mode (no simulation)

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.
