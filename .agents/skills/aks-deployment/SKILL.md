# KoreNet AKS Deployment & Testing

## Overview
Deploy the KoreNet FastAPI gateway to Azure Kubernetes Service (AKS) and test pipeline endpoints.

## Prerequisites
- Azure CLI authenticated (`az login` already configured)
- kubectl context set to `akskoreneet` cluster
- ACR: `korenetsacr.azurecr.io`

## Build & Deploy

### 1. Build Docker Image
```bash
cd /home/ubuntu/repos/KoreNet/api/fastapi
docker build -t korenetsacr.azurecr.io/korenet-fastapi:<version> .
```

### 2. Push to ACR
```bash
docker push korenetsacr.azurecr.io/korenet-fastapi:<version>
```

### 3. Update AKS Deployment
```bash
kubectl set image deployment/korenet-fastapi korenet-fastapi=korenetsacr.azurecr.io/korenet-fastapi:<version>
kubectl rollout status deployment/korenet-fastapi
```

### 4. Verify Pods
```bash
kubectl get pods -l app=korenet-fastapi
```
Expect 2 replicas running in `default` namespace.

## Redis Configuration
- Azure Redis Cache: host from env `REDIS_HOST`, port `6380`, SSL enabled
- Password stored in AKS secret `azure-redis-secret`
- Set env vars on deployment:
```bash
kubectl set env deployment/korenet-fastapi \
  REDIS_HOST=<host> REDIS_PORT=6380 REDIS_SSL=true \
  REDIS_PASSWORD=<from-secret>
```

## Ingress
- Host: `api.korenet.cloud`
- Ingress controller IP ends in `241` (4.157.37.241)
- TLS configured via `korenet-tls` secret

## Testing

### Health Check
```bash
curl https://api.korenet.cloud/health
curl https://api.korenet.cloud/api/v1/ecosystem/health
```

### Swagger UI
Browse to `https://api.korenet.cloud/docs` to test all Pipeline endpoints interactively.

### Key Endpoints
- `POST /api/v1/visa-direct/push-funds` — Push funds to card
- `GET /api/v1/card/balance/{card_last4}` — Query card balance from Redis
- `GET /api/v1/card/status/{card_last4}` — Full card status with auth mode
- `GET /api/v1/ecosystem/health` — System health including Redis and omnivision

### Persistence Verification
1. Push funds → check balance
2. Delete pods: `kubectl delete pods -l app=korenet-fastapi`
3. Wait for new pods: `kubectl get pods -w -l app=korenet-fastapi`
4. Re-check balance — should be unchanged (Redis persistent)

## Auth
- No user login required for API endpoints (no basic auth on pipeline routes)
- Swagger UI at `/docs` is publicly accessible
- Internal auth uses quantum handshake + passport + LICK + UV + omnivision validators
