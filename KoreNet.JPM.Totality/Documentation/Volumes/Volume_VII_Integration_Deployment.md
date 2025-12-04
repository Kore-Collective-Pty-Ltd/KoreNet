# JPM TOTALITY CODEX
## Volume VII: Integration & Deployment

**Version:** 7.7.77.7.7  
**Classification:** SOVEREIGN CONFIDENTIAL  
**Issuing Authority:** Kore Collective Pty Ltd (2020/118214/07)  
**Effective Date:** December 2025

---

## Executive Summary

The Integration & Deployment volume provides comprehensive guidance for deploying and integrating the JPM Totality system into production environments. This volume covers Kubernetes deployment, Helm chart configuration, CI/CD pipelines, infrastructure as code, and operational procedures.

---

## 1. Deployment Architecture

### 1.1 Infrastructure Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    AZURE KUBERNETES SERVICE (AKS)                        │
│                    Cluster: akskoreneet                                  │
│                    Resource Group: korenetprod                           │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                    INGRESS LAYER                                  │   │
│  │  nginx-ingress-controller (Static IP: 4.157.37.241)              │   │
│  │  TLS: korenetcloud (*.korenet.cloud)                             │   │
│  │  TLS: korenetvip (*.korenet.vip)                                 │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                    JPM TOTALITY SERVICES                          │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│  │  │  Gateway    │  │   Ledger    │  │ Visibility  │              │   │
│  │  │    V2       │  │   Oracle    │  │  God Mode   │              │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│  │  │  Liquidity  │  │  Simulator  │  │  Regulator  │              │   │
│  │  │   Turbine   │  │  Multiverse │  │  Hologram   │              │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│  │  ┌─────────────┐                                                 │   │
│  │  │  Callback   │                                                 │   │
│  │  │   Unifier   │                                                 │   │
│  │  └─────────────┘                                                 │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                    SUPPORTING SERVICES                            │   │
│  │  PostgreSQL │ Redis │ RabbitMQ │ Fabric.Data                     │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 1.2 Service Endpoints

| Service | Internal Endpoint | External Endpoint |
|---------|-------------------|-------------------|
| Gateway V2 | kore-jpm-gateway-v2.korenet.svc:80 | jpm-gateway.korenet.cloud |
| Ledger Oracle | kore-jpm-ledger-oracle.korenet.svc:80 | jpm-ledger.korenet.cloud |
| Visibility | kore-jpm-visibility-godmode.korenet.svc:80 | jpm-visibility.korenet.cloud |
| Liquidity | kore-jpm-liquidity-turbine.korenet.svc:80 | jpm-liquidity.korenet.cloud |
| Simulator | kore-jpm-simulator-multiverse.korenet.svc:80 | jpm-simulator.korenet.cloud |
| Regulator | kore-jpm-regulator-hologram.korenet.svc:80 | jpm-regulator.korenet.cloud |
| Callback | kore-jpm-callback-unifier.korenet.svc:80 | jpm-callback.korenet.cloud |

### 1.3 Port Configuration

| Port | Protocol | Purpose |
|------|----------|---------|
| 80 | HTTP | REST API |
| 443 | HTTPS | TLS-encrypted REST API |
| 8080 | HTTP | Internal HTTP |
| 50051 | gRPC | gRPC services |

---

## 2. Helm Deployment

### 2.1 Chart Structure

```
helm/
├── kore-jpm-gateway-v2/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/
│       ├── deployment.yaml
│       ├── service.yaml
│       ├── ingress.yaml
│       ├── hpa.yaml
│       └── serviceaccount.yaml
├── kore-jpm-ledger-oracle/
├── kore-jpm-visibility-godmode/
├── kore-jpm-liquidity-turbine/
├── kore-jpm-simulator-multiverse/
├── kore-jpm-regulator-hologram/
└── kore-jpm-callback-unifier/
```

### 2.2 Deployment Commands

#### 2.2.1 Deploy Individual Service

```bash
helm upgrade --install kore-jpm-gateway-v2 \
  ./helm/kore-jpm-gateway-v2 \
  --namespace korenet \
  --values ./helm/kore-jpm-gateway-v2/values.yaml \
  --set image.tag=7.7.77.7.7
```

#### 2.2.2 Deploy All Services

```bash
#!/bin/bash
NAMESPACE="korenet"
VERSION="7.7.77.7.7"

SERVICES=(
  "kore-jpm-gateway-v2"
  "kore-jpm-ledger-oracle"
  "kore-jpm-visibility-godmode"
  "kore-jpm-liquidity-turbine"
  "kore-jpm-simulator-multiverse"
  "kore-jpm-regulator-hologram"
  "kore-jpm-callback-unifier"
)

for SERVICE in "${SERVICES[@]}"; do
  echo "Deploying $SERVICE..."
  helm upgrade --install $SERVICE \
    ./helm/$SERVICE \
    --namespace $NAMESPACE \
    --set image.tag=$VERSION \
    --wait --timeout 5m
done
```

### 2.3 Configuration Values

#### 2.3.1 Global Values

```yaml
global:
  imageRegistry: korenetsacr.azurecr.io
  imageTag: "7.7.77.7.7"
  imagePullSecrets:
    - name: acr-secret
  
  redis:
    host: redis-master.korenet.svc.cluster.local
    port: 6379
  
  rabbitmq:
    host: rabbitmq.korenet.svc.cluster.local
    port: 5672
  
  postgresql:
    host: postgresql.korenet.svc.cluster.local
    port: 5432
    database: korenet
  
  fabricData:
    host: fabric-data.korenet.svc.cluster.local
    grpcPort: 50051
    httpPort: 8080
```

#### 2.3.2 Service-Specific Values

```yaml
# kore-jpm-gateway-v2/values.yaml
replicaCount: 3

resources:
  limits:
    cpu: 2000m
    memory: 2Gi
  requests:
    cpu: 500m
    memory: 512Mi

autoscaling:
  enabled: true
  minReplicas: 3
  maxReplicas: 10
  targetCPUUtilizationPercentage: 70

jpm:
  apiEndpoint: "https://api.jpmorgan.com/payments/v1"
  environment: "production"
```

---

## 3. CI/CD Pipeline

### 3.1 GitHub Actions Workflow

```yaml
name: JPM Totality CI/CD

on:
  push:
    branches: [main]
    paths:
      - 'KoreNet.JPM.Totality/**'
  pull_request:
    branches: [main]
    paths:
      - 'KoreNet.JPM.Totality/**'

env:
  REGISTRY: korenetsacr.azurecr.io
  VERSION: 7.7.77.7.7

jobs:
  build:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        service:
          - kore-jpm-gateway-v2
          - kore-jpm-ledger-oracle
          - kore-jpm-visibility-godmode
          - kore-jpm-liquidity-turbine
          - kore-jpm-simulator-multiverse
          - kore-jpm-regulator-hologram
          - kore-jpm-callback-unifier
    
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup .NET
        uses: actions/setup-dotnet@v4
        with:
          dotnet-version: '9.0.x'
      
      - name: Build
        run: |
          cd KoreNet.JPM.Totality/${{ matrix.service }}
          dotnet build --configuration Release
      
      - name: Test
        run: |
          cd KoreNet.JPM.Totality/${{ matrix.service }}
          dotnet test --configuration Release --no-build
      
      - name: Login to ACR
        uses: azure/docker-login@v1
        with:
          login-server: ${{ env.REGISTRY }}
          username: ${{ secrets.ACR_USERNAME }}
          password: ${{ secrets.ACR_PASSWORD }}
      
      - name: Build and Push Docker Image
        run: |
          cd KoreNet.JPM.Totality/${{ matrix.service }}
          docker build -t ${{ env.REGISTRY }}/korenet/${{ matrix.service }}:${{ env.VERSION }} .
          docker push ${{ env.REGISTRY }}/korenet/${{ matrix.service }}:${{ env.VERSION }}

  deploy:
    needs: build
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    
    steps:
      - uses: actions/checkout@v4
      
      - name: Azure Login
        uses: azure/login@v2
        with:
          creds: ${{ secrets.AZURE_CREDENTIALS }}
      
      - name: Set AKS Context
        uses: azure/aks-set-context@v4
        with:
          resource-group: korenetprod
          cluster-name: akskoreneet
      
      - name: Deploy to AKS
        run: |
          cd KoreNet.JPM.Totality/helm
          for service in kore-jpm-*; do
            helm upgrade --install $service ./$service \
              --namespace korenet \
              --set image.tag=${{ env.VERSION }} \
              --wait --timeout 5m
          done
```

### 3.2 Build Pipeline Stages

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│   Checkout  │───▶│    Build    │───▶│    Test     │───▶│   Docker    │
│             │    │   (.NET 9)  │    │             │    │    Build    │
└─────────────┘    └─────────────┘    └─────────────┘    └──────┬──────┘
                                                                │
┌─────────────┐    ┌─────────────┐    ┌─────────────┐           │
│   Verify    │◀───│   Deploy    │◀───│  Push ACR   │◀──────────┘
│             │    │   (Helm)    │    │             │
└─────────────┘    └─────────────┘    └─────────────┘
```

### 3.3 Deployment Verification

```bash
#!/bin/bash
# verify-deployment.sh

NAMESPACE="korenet"
SERVICES=(
  "kore-jpm-gateway-v2"
  "kore-jpm-ledger-oracle"
  "kore-jpm-visibility-godmode"
  "kore-jpm-liquidity-turbine"
  "kore-jpm-simulator-multiverse"
  "kore-jpm-regulator-hologram"
  "kore-jpm-callback-unifier"
)

echo "Verifying JPM Totality deployment..."

for SERVICE in "${SERVICES[@]}"; do
  echo "Checking $SERVICE..."
  
  # Check deployment status
  READY=$(kubectl get deployment $SERVICE -n $NAMESPACE -o jsonpath='{.status.readyReplicas}')
  DESIRED=$(kubectl get deployment $SERVICE -n $NAMESPACE -o jsonpath='{.spec.replicas}')
  
  if [ "$READY" == "$DESIRED" ]; then
    echo "  ✓ $SERVICE: $READY/$DESIRED replicas ready"
  else
    echo "  ✗ $SERVICE: $READY/$DESIRED replicas ready"
    exit 1
  fi
  
  # Check health endpoint
  POD=$(kubectl get pods -n $NAMESPACE -l app.kubernetes.io/name=$SERVICE -o jsonpath='{.items[0].metadata.name}')
  HEALTH=$(kubectl exec -n $NAMESPACE $POD -- curl -s http://localhost:8080/health)
  
  if [ "$HEALTH" == "Healthy" ]; then
    echo "  ✓ $SERVICE: Health check passed"
  else
    echo "  ✗ $SERVICE: Health check failed"
    exit 1
  fi
done

echo "All services deployed successfully!"
```

---

## 4. Infrastructure as Code (Bicep)

### 4.1 Main Deployment Template

```bicep
// jpm-totality.bicep
targetScope = 'resourceGroup'

@description('Environment name')
param environment string = 'production'

@description('Location for resources')
param location string = resourceGroup().location

@description('AKS cluster name')
param aksClusterName string = 'akskoreneet'

@description('Container registry name')
param acrName string = 'korenetsacr'

@description('Key Vault name')
param keyVaultName string = 'korenet-kv'

// Container Registry
resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

// Key Vault
resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

// AKS Cluster
resource aksCluster 'Microsoft.ContainerService/managedClusters@2024-01-01' existing = {
  name: aksClusterName
}

// Application Insights
resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'jpm-totality-insights'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    Request_Source: 'rest'
  }
}

// Log Analytics Workspace
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: 'jpm-totality-logs'
  location: location
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 90
  }
}

// Redis Cache
resource redis 'Microsoft.Cache/redis@2023-08-01' = {
  name: 'jpm-totality-redis'
  location: location
  properties: {
    sku: {
      name: 'Premium'
      family: 'P'
      capacity: 1
    }
    enableNonSslPort: false
    minimumTlsVersion: '1.2'
  }
}

// Service Bus (for RabbitMQ alternative)
resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: 'jpm-totality-bus'
  location: location
  sku: {
    name: 'Premium'
    tier: 'Premium'
    capacity: 1
  }
}

// Outputs
output appInsightsKey string = appInsights.properties.InstrumentationKey
output redisHostName string = redis.properties.hostName
output serviceBusEndpoint string = serviceBus.properties.serviceBusEndpoint
```

### 4.2 Deployment Script

```bash
#!/bin/bash
# deploy-bicep.sh

RESOURCE_GROUP="korenetprod"
LOCATION="southafricanorth"
TEMPLATE="jpm-totality.bicep"

echo "Deploying JPM Totality infrastructure..."

az deployment group create \
  --resource-group $RESOURCE_GROUP \
  --template-file $TEMPLATE \
  --parameters environment=production \
  --parameters location=$LOCATION

echo "Infrastructure deployment complete!"
```

---

## 5. Secret Management

### 5.1 Azure Key Vault Integration

#### 5.1.1 Secret Structure

```
korenet-kv/
├── secrets/
│   ├── jpm-api-key
│   ├── jpm-api-secret
│   ├── jwt-signing-key
│   ├── redis-password
│   ├── rabbitmq-password
│   ├── postgresql-password
│   └── lick-master-key
├── certificates/
│   ├── korenetcloud (*.korenet.cloud)
│   └── korenetvip (*.korenet.vip)
└── keys/
    ├── sovereign-key-1
    ├── sovereign-key-2
    └── sovereign-key-3
```

#### 5.1.2 Secret Injection

```yaml
# Kubernetes Secret Provider Class
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: jpm-totality-secrets
  namespace: korenet
spec:
  provider: azure
  parameters:
    usePodIdentity: "false"
    useVMManagedIdentity: "true"
    userAssignedIdentityID: "<managed-identity-client-id>"
    keyvaultName: "korenet-kv"
    objects: |
      array:
        - |
          objectName: jpm-api-key
          objectType: secret
        - |
          objectName: jpm-api-secret
          objectType: secret
        - |
          objectName: jwt-signing-key
          objectType: secret
    tenantId: "<tenant-id>"
  secretObjects:
    - secretName: jpm-totality-secrets
      type: Opaque
      data:
        - objectName: jpm-api-key
          key: JPM_API_KEY
        - objectName: jpm-api-secret
          key: JPM_API_SECRET
        - objectName: jwt-signing-key
          key: JWT_SIGNING_KEY
```

### 5.2 Key Vault Harmonization Map

| Secret Name | Source | Target Service | Environment Variable |
|-------------|--------|----------------|---------------------|
| jpm-api-key | korenet-kv | Gateway V2 | JPM_API_KEY |
| jpm-api-secret | korenet-kv | Gateway V2 | JPM_API_SECRET |
| jwt-signing-key | korenet-kv | All Services | JWT_SIGNING_KEY |
| redis-password | korenet-kv | All Services | REDIS_PASSWORD |
| rabbitmq-password | korenet-kv | All Services | RABBITMQ_PASSWORD |
| postgresql-password | korenet-kv | Ledger Oracle | POSTGRESQL_PASSWORD |
| lick-master-key | korenet-kv | UV-LICK | LICK_MASTER_KEY |

---

## 6. Monitoring and Alerting

### 6.1 Prometheus Metrics

```yaml
# ServiceMonitor for Prometheus
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: jpm-totality-monitor
  namespace: korenet
spec:
  selector:
    matchLabels:
      app.kubernetes.io/part-of: jpm-totality
  endpoints:
    - port: http
      path: /metrics
      interval: 30s
```

### 6.2 Alert Rules

```yaml
# PrometheusRule for alerts
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: jpm-totality-alerts
  namespace: korenet
spec:
  groups:
    - name: jpm-totality
      rules:
        - alert: HighErrorRate
          expr: |
            sum(rate(http_requests_total{status=~"5.."}[5m])) 
            / sum(rate(http_requests_total[5m])) > 0.05
          for: 5m
          labels:
            severity: critical
          annotations:
            summary: High error rate detected
            
        - alert: HighLatency
          expr: |
            histogram_quantile(0.99, 
              sum(rate(http_request_duration_seconds_bucket[5m])) by (le)
            ) > 1
          for: 5m
          labels:
            severity: warning
          annotations:
            summary: High latency detected
            
        - alert: PodNotReady
          expr: |
            kube_pod_status_ready{namespace="korenet",
              pod=~"kore-jpm-.*"} == 0
          for: 5m
          labels:
            severity: critical
          annotations:
            summary: Pod not ready
```

### 6.3 Grafana Dashboard

```json
{
  "dashboard": {
    "title": "JPM Totality Dashboard",
    "panels": [
      {
        "title": "Request Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "sum(rate(http_requests_total{namespace=\"korenet\"}[5m])) by (service)"
          }
        ]
      },
      {
        "title": "Error Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "sum(rate(http_requests_total{namespace=\"korenet\",status=~\"5..\"}[5m])) by (service)"
          }
        ]
      },
      {
        "title": "Latency (p99)",
        "type": "graph",
        "targets": [
          {
            "expr": "histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket{namespace=\"korenet\"}[5m])) by (le, service))"
          }
        ]
      }
    ]
  }
}
```

---

## 7. Rollback Procedures

### 7.1 Helm Rollback

```bash
# List release history
helm history kore-jpm-gateway-v2 -n korenet

# Rollback to previous version
helm rollback kore-jpm-gateway-v2 1 -n korenet

# Rollback all services
for service in kore-jpm-*; do
  helm rollback $service 1 -n korenet
done
```

### 7.2 Blue-Green Deployment

```yaml
# Blue deployment
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kore-jpm-gateway-v2-blue
  namespace: korenet
spec:
  replicas: 3
  selector:
    matchLabels:
      app: kore-jpm-gateway-v2
      version: blue
  template:
    metadata:
      labels:
        app: kore-jpm-gateway-v2
        version: blue
    spec:
      containers:
        - name: gateway
          image: korenetsacr.azurecr.io/korenet/kore-jpm-gateway-v2:7.7.77.7.6

---
# Green deployment
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kore-jpm-gateway-v2-green
  namespace: korenet
spec:
  replicas: 3
  selector:
    matchLabels:
      app: kore-jpm-gateway-v2
      version: green
  template:
    metadata:
      labels:
        app: kore-jpm-gateway-v2
        version: green
    spec:
      containers:
        - name: gateway
          image: korenetsacr.azurecr.io/korenet/kore-jpm-gateway-v2:7.7.77.7.7
```

---

## Appendix A: Deployment Checklist

### Pre-Deployment

- [ ] All tests passing
- [ ] Docker images built and pushed
- [ ] Helm charts validated
- [ ] Secrets configured in Key Vault
- [ ] TLS certificates valid
- [ ] Database migrations applied

### Deployment

- [ ] Deploy to staging environment
- [ ] Run smoke tests
- [ ] Deploy to production
- [ ] Verify health checks
- [ ] Monitor error rates
- [ ] Verify metrics collection

### Post-Deployment

- [ ] Update documentation
- [ ] Notify stakeholders
- [ ] Archive deployment artifacts
- [ ] Update runbooks if needed

---

**Document Control**

| Field | Value |
|-------|-------|
| Document ID | JPM-TOT-VOL7-001 |
| Classification | SOVEREIGN CONFIDENTIAL |
| Author | Kore Collective |
| Approved By | Sovereign Authority |
| Review Date | June 2026 |

---

*This document is the property of Kore Collective Pty Ltd and contains confidential information. Unauthorized distribution is prohibited.*
