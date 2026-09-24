# KoreOps Integration: Comprehensive Documentation

## Overview
This document covers the full implementation, deployment, automation, observability, security, and migration/rollback for the Kore.ai Ops integration with KoreVault and KoreNet.

---

## 1. Architecture & Components
- **Node.js Service**: Implements OAuth2, API Key, Biometric authentication, queue endpoints, security/compliance hooks, webhook verification, idempotency, audit logging, metrics, and tracing.
- **Kubernetes Manifests**: Deployment, Service, HPA, Secret, ConfigMap.
- **Helm Values**: For Helm-based deployment and configuration.
- **CI/CD**: GitHub Actions workflow for build, test, Docker image, and Helm deployment.

---

## 2. Setup & Deployment
### Prerequisites
- Kubernetes cluster (with Helm)
- Docker registry access
- GitHub repository with workflow permissions
- Vault or secret management for production

### Steps
1. **Node.js Integration**
   - File: `koreops-integration.js`
   - Implements all endpoints and middleware as per manifest.
2. **Kubernetes Manifests**
   - Apply in order:
     - `koreops-configmap.yaml`
     - `koreops-secrets.yaml` (sample base64 values provided)
     - `koreops-deployment.yaml`
     - `koreops-service.yaml`
     - `koreops-hpa.yaml`
   - Command:
     ```pwsh
     kubectl apply -f koreops-configmap.yaml
     kubectl apply -f koreops-secrets.yaml
     kubectl apply -f koreops-deployment.yaml
     kubectl apply -f koreops-service.yaml
     kubectl apply -f koreops-hpa.yaml
     ```
3. **Helm Deployment**
   - Use `koreops-helm-values.yaml` for custom values.
   - Command:
     ```pwsh
     helm upgrade --install koreops ./helm-chart --values koreops-helm-values.yaml
     ```
4. **CI/CD Workflow**
   - File: `.github/workflows/koreops-ci-cd.yml`
   - Triggers on push or manual dispatch.
   - Requires Docker registry credentials in GitHub secrets.
   - Authenticate with GitHub CLI if running manually:
     ```pwsh
     gh auth login
     gh workflow run koreops-ci-cd.yml
     ```

---

## 3. Automation & Observability
- **CronJobs**: For queue processing and health checks (see manifest for schedule and payload).
- **Alerts**: PagerDuty and Teams integration via secrets.
- **Metrics**: Prometheus scrape endpoint `/metrics`.
- **Tracing**: Jaeger endpoint and trace header (`kore-trace-id`).
- **Logging**: Structured JSON logs to stdout.

---

## 4. Security & Compliance
- **RBAC**: Roles for admin and benjii user, permissions for queue, webhook, traces, audit.
- **Network**: mTLS enabled via Istio ingress gateway.
- **Secrets**: Vault integration for all sensitive values.
- **Compliance**: KoreSecurity (signed webhooks, schema validation, mTLS, rate limiting, audit logging) and LivinciCodex (asset backing, compliance signature, non-repudiation proof).

---

## 5. Migration & Rollback
### Pre-Deploy Checks
- Verify JWKS endpoint and LivinciCodex service reachability
- Check Vault secrets paths
- Dry-run deploy to sandbox namespace

### Post-Deploy Checks
- Smoke test `/healthz` and `/api/v1/koreops/status`
- Enqueue test event and verify queue position
- Trigger process job and verify metrics
- Verify audit logs

### Rollback Plan
- Scale down new deployment replicas to 0
- Rollback Helm release to previous revision
- Purge in-memory queue only after persisting to durable store
- Notify on-call and post-mortem channel

---

## 6. Example API Usage
- **OAuth2 Sync Event**:
  ```bash
  curl -X POST https://koreops.internal/api/v1/koreops/sync \
    -H "Authorization: Bearer <koreid_jwt>" \
    -H "Content-Type: application/json" \
    -d '{"id":"evt-123","type":"transfer","payload":{"assetId":"A-1","backing":true},"timestamp":"2025-10-11T12:00:00Z"}'
  ```
- **API Key Sync**:
  ```bash
  curl -X POST https://koreops.internal/api/v1/koreops/sync \
    -H "x-api-key: svc-key-123" \
    -H "x-api-secret: super-secret-string" \
    -H "Content-Type: application/json" \
    -d '{"id":"evt-456","type":"transfer","payload":{"assetId":"A-2","backing":true}}'
  ```
- **Biometric Release**:
  - Base64-encode payload, sign with private key, send `x-biometric-payload` and `x-biometric-sign` headers to `/api/v1/koreops/queue/release`.

---

## 7. Notes & Recommendations
- For production, replace in-memory queue with Redis/Kafka/SQS.
- Use robust JOSE/JWKS libraries for token verification.
- Integrate hardware-backed biometric verification.
- Ensure all secrets are managed via Vault and not hardcoded.
- Monitor metrics, logs, and alerts for operational health.

---

## 8. File Reference
- `koreops-integration.js`: Node.js service implementation
- `koreops-deployment.yaml`: Kubernetes Deployment
- `koreops-service.yaml`: Kubernetes Service
- `koreops-hpa.yaml`: Kubernetes HPA
- `koreops-secrets.yaml`: Kubernetes Secret (populated)
- `koreops-configmap.yaml`: Kubernetes ConfigMap
- `koreops-helm-values.yaml`: Helm values
- `.github/workflows/koreops-ci-cd.yml`: CI/CD workflow

---

## 9. Support & Troubleshooting
- Check pod logs: `kubectl logs deployment/koreops-integration`
- Check service status: `kubectl get svc koreops-svc`
- Check HPA: `kubectl get hpa koreops-hpa`
- For CI/CD issues, review workflow runs in GitHub Actions tab.

---

## 10. Contact
For further support, contact KoreOps admin or refer to the manifest for integration details.
