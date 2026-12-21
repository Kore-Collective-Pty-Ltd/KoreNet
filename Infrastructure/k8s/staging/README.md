# KoreNet Staging Environment

Fully-isolated staging for the KoreNet **FastAPI** service
(`korenet_infrastructure/api/app.py`). It never touches production: it runs in a
dedicated `korenet-staging` namespace, in **volatile in-memory data mode** (no
production PostgreSQL / Service Bus / Key Vault coupling), with secrets generated
at apply time (never committed).

## Contents

| File | Purpose |
|---|---|
| `namespace.yaml` | Isolated `korenet-staging` namespace (PSA `restricted`). |
| `configmap.yaml` | Non-sensitive config (in-memory mode, staging JWT issuer/audience, CORS). |
| `deployment.yaml` | FastAPI Deployment — non-root, drop ALL caps, read-only rootfs, resource limits. |
| `service.yaml` | ClusterIP on `:8000`. |
| `ingress.yaml` | `https://staging-api.korenet.cloud` (nginx + cert-manager `letsencrypt-prod`). |
| `kustomization.yaml` | Ties resources together; `images:` sets the deployed tag. |
| `secret.generate.ps1` | Generates `korenet-staging-secrets` from random values (no secrets in git). |
| `apply-staging.ps1` | Gated apply: namespace → secret → `kubectl apply -k` → rollout. |
| `teardown-staging.ps1` | Deletes the `korenet-staging` namespace. |
| `docker-compose.staging.yml` | Local staging (in-memory, dev-only secrets). |

## Deploy to the cluster

> Nothing here is applied automatically. Review, then run:

```powershell
cd Infrastructure/k8s/staging
./apply-staging.ps1                 # prompts to confirm the kube context
# or promote a specific build:
./apply-staging.ps1 -ImageTag 90.0.5 -Yes
```

Verify:

```powershell
kubectl get deploy,svc,ingress,pods -n korenet-staging
curl https://staging-api.korenet.cloud/api/v1/health   # once DNS + cert issued
```

Tear down:

```powershell
./teardown-staging.ps1
```

## Run locally (no cluster)

```powershell
docker compose -f Infrastructure/k8s/staging/docker-compose.staging.yml up --build
curl http://localhost:8000/api/v1/health
# login: POST http://localhost:8000/api/v1/auth/login  {"username":"admin","password":"admin"}
```

## Notes

- **Secrets**: `secret.generate.ps1` creates `korenet-staging-secrets`
  (admin password, JWT secret, signing key) from cryptographically-random values
  at apply time. Re-run it to rotate. Values are never printed or committed.
- **DNS**: point `staging-api.korenet.cloud` at the nginx ingress controller so
  cert-manager can complete the ACME challenge for the TLS cert.
- **Data**: in-memory only — every pod restart resets state. To attach a real
  isolated database later, add `KORENET_PG_CONNECTION_STRING` (from a Key Vault–
  backed staging Secret) and drop `KORENET_SKIP_PG_SCHEMA_ON_BOOT`.
