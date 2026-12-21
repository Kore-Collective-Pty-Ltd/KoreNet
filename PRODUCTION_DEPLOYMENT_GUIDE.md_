# Bitcoin Service Production Deployment Guide

## Prerequisites

### Azure Authentication
```bash
# Login to Azure CLI
az login

# Set subscription (if needed)
az account set --subscription "your-subscription-id"

# Login to Azure Container Registry
az acr login --name korenetsacr
```

### Kubernetes Access
```bash
# Get AKS credentials
az aks get-credentials --resource-group korenetprod --name akskoreneet --overwrite-existing

# Verify cluster access
kubectl get nodes
```

## Environment Variables

### Required Secrets
Set these environment variables before deployment:

```bash
# Bitcoin Node Credentials
export BITCOIN_RPC_USER="bitcoinrpc"
export BITCOIN_RPC_PASSWORD="your-secure-password"

# Database Connection
export DATABASE_URL="postgresql://korenet:password@postgresql:5432/korenet"

# JWT Secret
export JWT_SECRET="your-jwt-secret-key"

# Optional: Compliance API Keys
export CHAINALYSIS_API_KEY="your-chainalysis-key"
export ELLIPTIC_API_KEY="your-elliptic-key"

# Optional: External API Keys
export BITGO_ACCESS_TOKEN="your-bitgo-token"
export BLOCKCYPHER_TOKEN="your-blockcypher-token"
export FIREBLOCKS_API_KEY="your-fireblocks-key"
```

## Deployment Steps

### 1. Create Kubernetes Secrets
```bash
cd /path/to/KoreNet
export NAMESPACE=korenet
./Infrastructure/scripts/create-bitcoin-secrets.sh
```

### 2. Initialize Database
```bash
cd BitcoinService.Module
npm install
npm run init-db
```

### 3. Deploy Bitcoin Service
```bash
cd /path/to/KoreNet
export NAMESPACE=korenet
export IMAGE_TAG=latest
./Infrastructure/scripts/deploy-bitcoin-service.sh
```

### 4. Verify Deployment
```bash
# Check pod status
kubectl get pods -l app.kubernetes.io/name=bitcoin-service -n korenet

# Check service status
kubectl get svc -l app.kubernetes.io/name=bitcoin-service -n korenet

# Check ingress status
kubectl get ingress -l app.kubernetes.io/name=bitcoin-service -n korenet

# Test health endpoint
curl -f https://btc.korenet.cloud/health
```

## Production Endpoints

- **Health Check**: https://btc.korenet.cloud/health
- **Node Status**: https://btc.korenet.cloud/btc/node/status
- **API Documentation**: https://btc.korenet.cloud/

## Monitoring and Logs

### View Logs
```bash
# View Bitcoin service logs
kubectl logs -l app.kubernetes.io/name=bitcoin-service -n korenet -f

# View specific pod logs
kubectl logs <pod-name> -n korenet -f
```

### Check Metrics
```bash
# View resource usage
kubectl top pods -l app.kubernetes.io/name=bitcoin-service -n korenet

# Check HPA status
kubectl get hpa -n korenet
```

## Troubleshooting

### Common Issues

1. **Pod not starting**
   - Check secrets are created: `kubectl get secrets -n korenet`
   - Check resource limits: `kubectl describe pod <pod-name> -n korenet`

2. **Database connection issues**
   - Verify PostgreSQL is running: `kubectl get pods -l app=postgresql -n korenet`
   - Check connection string in secrets

3. **Bitcoin node connectivity**
   - Verify bitcoin-node is running: `kubectl get pods -l app=bitcoin-node -n korenet`
   - Check RPC credentials in secrets

4. **Ingress not accessible**
   - Check ingress controller: `kubectl get pods -n ingress-nginx`
   - Verify TLS certificates: `kubectl get certificates -n korenet`

### Update API Keys
```bash
# Update compliance API key
kubectl patch secret compliance-secrets -n korenet --type='json' \
  -p='[{"op": "replace", "path": "/data/chainalysis-api-key", "value":"'$(echo -n 'NEW_API_KEY' | base64)'"}]'

# Update external API key
kubectl patch secret external-api-secrets -n korenet --type='json' \
  -p='[{"op": "replace", "path": "/data/bitgo-token", "value":"'$(echo -n 'NEW_TOKEN' | base64)'"}]'
```

## Security Considerations

- All API keys are stored as Kubernetes secrets
- TLS certificates are managed by cert-manager
- Network policies restrict pod-to-pod communication
- Non-root containers with security contexts
- Rate limiting configured on ingress

## Scaling

The Bitcoin service is configured with horizontal pod autoscaling:
- Minimum replicas: 2
- Maximum replicas: 10
- CPU target: 70%
- Memory target: 80%

To manually scale:
```bash
kubectl scale deployment bitcoin-service --replicas=5 -n korenet
```
