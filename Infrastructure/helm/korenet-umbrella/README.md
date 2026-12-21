Azure Key Vault & TLS Orchestrator

For validating and remediating Key Vault access and TLS secret bindings used by the umbrella chart, see:
- Infrastructure/helm/scripts/akv-tls-orchestrator.ps1

Run in dry-run to generate a report without making changes:
pwsh ./Infrastructure/helm/scripts/akv-tls-orchestrator.ps1 -DryRun

# KoreNet Enterprise Helm Umbrella Chart

This Helm umbrella chart deploys the complete KoreNet Enterprise solution with all business modules, infrastructure components, and supporting services.

## Overview

The KoreNet Enterprise umbrella chart includes:

### Core Services
- **KoreNet.API**: Main API gateway with custom domains
- **Fabric.Data**: Central data layer with gRPC services

### Business Modules
- **KoreID.Module**: Identity and authentication services
- **KoreValues.Module**: Data and logic processing
- **LICK.Module**: Liquidity management
- **KorePulse.Module**: Monitoring and pulse services
- **Stablecoin.Module**: Cryptocurrency operations

### Infrastructure Services
- **PostgreSQL**: Primary database with persistence
- **Redis**: Caching and session storage
- **RabbitMQ**: Message bus for inter-service communication

## Quick Start

1. **Prerequisites**:
   ```bash
   # Ensure you have a Kubernetes cluster and Helm 3.x installed
   kubectl cluster-info
   helm version
   ```

2. **Deploy**:
   ```bash
   # Run the automated deployment script
   chmod +x ../deploy-umbrella.sh
   ../deploy-umbrella.sh
   ```

## Manual Deployment

### 1. Add Helm Repositories

```bash
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo add cert-manager https://charts.jetstack.io
helm repo update
```

### 2. Install Prerequisites

```bash
# Install cert-manager
helm install cert-manager cert-manager/cert-manager \
    --namespace cert-manager \
    --create-namespace \
    --set installCRDs=true

# Install ingress-nginx
helm install ingress-nginx ingress-nginx/ingress-nginx \
    --namespace ingress-nginx \
    --create-namespace \
    --set controller.service.type=LoadBalancer
```

### 3. Build Docker Images

```bash
# Build all component images
docker build -t korenet/api:1.0.0 ../../KoreNet.API/
docker build -t korenet/fabric-data:1.0.0 ../../Fabric.Data/
docker build -t korenet/koreid:1.0.0 ../../KoreID.Module/
docker build -t korenet/korevalues:1.0.0 ../../KoreValues.Module/
docker build -t korenet/lick:1.0.0 ../../LICK.Module/
docker build -t korenet/korepulse:1.0.0 ../../KorePulse.Module/
docker build -t korenet/stablecoin:1.0.0 ../../Stablecoin.Module/
```

### 4. Deploy the Chart

```bash
# Create namespace
kubectl create namespace korenet

# Create secrets
kubectl create secret generic korenet-secrets \
    --namespace=korenet \
    --from-literal=database-connection-string="Host=postgresql;Port=5432;Database=korenet_fabric;Username=korenet;Password=korenet-password" \
    --from-literal=jwt-secret-key="korenet-JWT-Secret-Key-2024-Production-Grade" \
    --from-literal=encryption-key="S29yZU5ldC1FbnRlcnByaXNlLUVuY3J5cHRpb24tS2V5LTIwMjQ=" \
    --from-literal=paylockx-api-key="your-paylockx-api-key" \
    --from-literal=rabbitmq-password="korenet-rabbitmq-password"

# Update dependencies
helm dependency update

# Deploy
helm upgrade --install korenet . \
    --namespace=korenet \
    --timeout=10m \
    --wait
```

## Configuration

### Custom Domains

The chart configures two custom domains:
- `api.korenet.cloud` - General API endpoints
- `hooks.korenet.cloud` - Webhook endpoints

Both domains route to the KoreNet.API service with automatic SSL certificates.

### PayLockX Integration

PayLockX vault integration is configured through the global values:

```yaml
global:
  paylockx:
    baseUrl: "https://api.paylockx.com"
    apiKey: "your-api-key"
    threadingEnabled: true
    maxConcurrentThreads: 20
```

### Resource Configuration

Each service can be configured with custom resource limits:

```yaml
korenet-api:
  resources:
    limits:
      cpu: 1000m
      memory: 1Gi
    requests:
      cpu: 500m
      memory: 512Mi
```

### Scaling Configuration

Horizontal Pod Autoscaling is enabled by default:

```yaml
korenet-api:
  autoscaling:
    enabled: true
    minReplicas: 3
    maxReplicas: 10
    targetCPUUtilizationPercentage: 70
```

## Service Architecture

```
┌─────────────────┐    ┌─────────────────┐
│   Ingress       │────│  KoreNet.API    │
│   Controller    │    │   (Gateway)     │
└─────────────────┘    └─────────────────┘
                                │
                       ┌─────────────────┐
                       │  Fabric.Data    │
                       │ (gRPC Hub)      │
                       └─────────────────┘
                                │
    ┌────────────┬───────────────┼───────────────┬────────────┐
    │            │               │               │            │
┌───▼───┐   ┌───▼───┐   ┌───▼───┐   ┌───▼───┐   ┌───▼───┐
│KoreID │   │KoreVal│   │ LICK  │   │KorePul│   │Stable │
│Module │   │Module │   │Module │   │Module │   │Module │
└───────┘   └───────┘   └───────┘   └───────┘   └───────┘
```

## Port Mapping

- KoreNet.API: 8080 (HTTP)
- Fabric.Data: 5001 (gRPC)
- KoreID.Module: 5002
- KoreValues.Module: 5003
- LICK.Module: 5004
- KorePulse.Module: 5005
- Stablecoin.Module: 5006

## Monitoring

### Health Checks

All services expose health endpoints:
- `/health` - Basic health status
- `/health/ready` - Readiness probe
- `/health/live` - Liveness probe

### Verification Commands

```bash
# Check all pods
kubectl get pods -n korenet

# Check services
kubectl get services -n korenet

# Check ingress
kubectl get ingress -n korenet

# Test API endpoints
curl https://api.korenet.cloud/health
curl https://hooks.korenet.cloud/health
```

## Troubleshooting

### Common Issues

1. **Pod Startup Failures**:
   ```bash
   kubectl describe pod <pod-name> -n korenet
   kubectl logs <pod-name> -n korenet
   ```

2. **Service Communication**:
   ```bash
   kubectl exec -it <pod-name> -n korenet -- curl http://korenet-fabric-data:5001/health
   ```

3. **DNS Configuration**:
   ```bash
   # Get external IP
   kubectl get service ingress-nginx-controller -n ingress-nginx
   
   # Configure DNS records to point to the external IP
   # api.korenet.cloud    A/CNAME    <EXTERNAL_IP>
   # hooks.korenet.cloud  A/CNAME    <EXTERNAL_IP>
   ```

## Uninstalling

```bash
# Uninstall the release
helm uninstall korenet -n korenet

# Delete the namespace
kubectl delete namespace korenet
```

## Support

For issues and support, refer to the main project documentation or contact the KoreNet development team.
