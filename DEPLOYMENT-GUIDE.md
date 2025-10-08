# KoreNet v7.7.7 Production Deployment Guide
# Complete step-by-step deployment guide for enterprise Azure integration

## Overview
This guide provides step-by-step instructions for deploying the complete KoreNet v7.7.7 enterprise architecture to Azure, including AKS, Azure Functions, Event Grid, monitoring, security, and CI/CD automation.

## Prerequisites

### Required Tools
- Azure CLI (latest version)
- kubectl (latest version)
- Docker Desktop (for local testing)
- PowerShell 5.1+ or PowerShell Core 7+
- Git
- Azure DevOps CLI (for CI/CD setup)

### Azure Requirements
- Azure subscription with appropriate permissions
- Resource group creation permissions
- AKS cluster creation permissions
- Azure Container Registry access
- Key Vault administration permissions
- Azure Functions deployment permissions

### Permissions Required
- Contributor role on target resource group
- AKS Cluster Admin role
- Key Vault Administrator role
- Storage Account Contributor role
- Azure DevOps Project Administrator (for CI/CD)

## Phase 1: Infrastructure Setup

### Step 1: Create Resource Group and Core Resources

```powershell
# Set deployment variables
$resourceGroup = "korenet-production-rg"
$location = "East US"
$acrName = "korenetsacrv7"
$keyVaultName = "korenet-keyvault-prod"

# Create resource group
az group create --name $resourceGroup --location $location

# Create Azure Container Registry
az acr create --resource-group $resourceGroup --name $acrName --sku Premium --location $location

# Create Key Vault
az keyvault create --name $keyVaultName --resource-group $resourceGroup --location $location
```

### Step 2: Create AKS Cluster

```powershell
$aksClusterName = "korenet-aks-prod"
$nodeCount = 3
$nodeSize = "Standard_D4s_v3"

# Create AKS cluster with security features
az aks create `
    --resource-group $resourceGroup `
    --name $aksClusterName `
    --node-count $nodeCount `
    --node-vm-size $nodeSize `
    --enable-addons monitoring,azure-keyvault-secrets-provider `
    --enable-managed-identity `
    --enable-rbac `
    --network-plugin azure `
    --network-policy calico `
    --enable-pod-security-policy `
    --kubernetes-version 1.28 `
    --location $location

# Get AKS credentials
az aks get-credentials --resource-group $resourceGroup --name $aksClusterName --overwrite-existing
```

### Step 3: Configure Container Registry Integration

```powershell
# Attach ACR to AKS
az aks update -n $aksClusterName -g $resourceGroup --attach-acr $acrName

# Login to ACR for local operations
az acr login --name $acrName
```

## Phase 2: Application Deployment

### Step 1: Create Kubernetes Namespace

```powershell
# Create production namespace
kubectl create namespace korenet-production

# Set as default namespace for convenience
kubectl config set-context --current --namespace=korenet-production
```

### Step 2: Deploy Secrets and ConfigMaps

```powershell
# Create database connection secret
kubectl create secret generic korenet-secrets `
    --from-literal=database-connection="Server=korenet-sql-prod.database.windows.net;Database=KoreNetProd;Integrated Security=true;" `
    --from-literal=redis-connection="korenet-redis-prod.redis.cache.windows.net:6380,password=<redis-key>,ssl=True,abortConnect=False" `
    --from-literal=service-bus-connection="<service-bus-connection-string>" `
    --namespace=korenet-production

# Create configuration
kubectl create configmap korenet-config `
    --from-literal=ENVIRONMENT="production" `
    --from-literal=LOG_LEVEL="INFO" `
    --from-literal=METRICS_ENABLED="true" `
    --from-literal=HEALTH_CHECK_INTERVAL="30" `
    --namespace=korenet-production
```

### Step 3: Deploy Core Applications

```powershell
# Apply the main Kubernetes deployment
kubectl apply -f k8s-korenet-production-v777.yaml

# Wait for deployments to be ready
kubectl rollout status deployment/ledger-watcher -n korenet-production --timeout=300s
kubectl rollout status deployment/payment-processor -n korenet-production --timeout=300s
kubectl rollout status deployment/transaction-processor -n korenet-production --timeout=300s
```

### Step 4: Verify Application Health

```powershell
# Check pod status
kubectl get pods -n korenet-production

# Check service endpoints
kubectl get services -n korenet-production

# Test health endpoints
kubectl port-forward service/ledger-watcher-service 8080:8080 -n korenet-production &
curl http://localhost:8080/health
```

## Phase 3: Azure Functions Deployment

### Step 1: Create Function App

```powershell
$functionAppName = "korenet-functions-prod"
$storageAccountName = "korenetstorageprod"

# Create storage account for functions
az storage account create `
    --name $storageAccountName `
    --location $location `
    --resource-group $resourceGroup `
    --sku Standard_LRS

# Create function app
az functionapp create `
    --resource-group $resourceGroup `
    --consumption-plan-location $location `
    --runtime dotnet `
    --functions-version 4 `
    --name $functionAppName `
    --storage-account $storageAccountName `
    --disable-app-insights false
```

### Step 2: Deploy Function Code

```powershell
# Create function project directory
mkdir korenet-functions
cd korenet-functions

# Initialize function project
func init --dotnet

# Copy the C# function code to HttpTrigger1.cs
# (Copy content from azure-functions-korenet-v777.cs)

# Deploy to Azure
func azure functionapp publish $functionAppName
```

### Step 3: Configure Function App Settings

```powershell
# Set application settings
az functionapp config appsettings set `
    --name $functionAppName `
    --resource-group $resourceGroup `
    --settings `
    "FUNCTIONS_WORKER_RUNTIME=dotnet" `
    "AzureWebJobsStorage=<storage-connection-string>" `
    "APPINSIGHTS_INSTRUMENTATIONKEY=<app-insights-key>" `
    "ServiceBusConnection=<service-bus-connection-string>" `
    "EventGridConnection=<event-grid-connection-string>"
```

## Phase 4: Event-Driven Architecture

### Step 1: Create Event Grid Topic

```powershell
$eventGridTopicName = "korenet-events-prod"

# Create Event Grid topic
az eventgrid topic create `
    --resource-group $resourceGroup `
    --name $eventGridTopicName `
    --location $location

# Create subscription for Azure Functions
az eventgrid event-subscription create `
    --source-resource-id "/subscriptions/<subscription-id>/resourceGroups/$resourceGroup/providers/Microsoft.EventGrid/topics/$eventGridTopicName" `
    --name "korenet-functions-subscription" `
    --endpoint-type azurefunction `
    --endpoint "/subscriptions/<subscription-id>/resourceGroups/$resourceGroup/providers/Microsoft.Web/sites/$functionAppName/functions/ProcessPaymentWorkflow"
```

### Step 2: Create Service Bus Resources

```powershell
$serviceBusNamespace = "korenet-servicebus-prod"

# Create Service Bus namespace
az servicebus namespace create `
    --resource-group $resourceGroup `
    --name $serviceBusNamespace `
    --location $location `
    --sku Premium

# Create payment processing queue
az servicebus queue create `
    --resource-group $resourceGroup `
    --namespace-name $serviceBusNamespace `
    --name payment-processing

# Create dead letter queue
az servicebus queue create `
    --resource-group $resourceGroup `
    --namespace-name $serviceBusNamespace `
    --name payment-processing-deadletter
```

## Phase 5: Monitoring and Observability

### Step 1: Deploy Application Insights

```powershell
$appInsightsName = "korenet-appinsights-prod"

# Create Application Insights
az monitor app-insights component create `
    --app $appInsightsName `
    --location $location `
    --resource-group $resourceGroup `
    --kind web `
    --application-type web
```

### Step 2: Deploy Monitoring Stack

```powershell
# Create monitoring namespace
kubectl create namespace monitoring

# Add Prometheus Helm repository
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

# Install Prometheus stack
helm install prometheus prometheus-community/kube-prometheus-stack `
    --namespace monitoring `
    --set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false `
    --set prometheus.prometheusSpec.retention=30d

# Install Grafana with preconfigured dashboards
helm install grafana grafana/grafana `
    --namespace monitoring `
    --set adminPassword=<secure-password> `
    --set service.type=LoadBalancer
```

## Phase 6: Security Implementation

### Step 1: Deploy Security Components

```powershell
# Apply security configuration
kubectl apply -f security-compliance-v777.yaml

# Verify security scanner deployment
kubectl get daemonset security-scanner -n kube-system

# Check Azure Policy compliance
az policy state list --resource-group $resourceGroup
```

### Step 2: Configure Network Security

```powershell
# Apply network policies
kubectl get networkpolicy -n korenet-production

# Verify pod security policies
kubectl get psp

# Check RBAC configuration
kubectl get rolebinding -n korenet-production
```

## Phase 7: Backup and Disaster Recovery

### Step 1: Deploy Velero Backup System

```powershell
# Create backup storage account
$backupStorageAccount = "korenetstorageprod"

# Apply backup configuration
kubectl apply -f backup-disaster-recovery-v777.yaml

# Verify Velero installation
kubectl get deployment velero -n velero

# Test backup creation
velero backup create test-backup --include-namespaces korenet-production
```

### Step 2: Configure Azure Backup

```powershell
$recoveryVaultName = "korenet-recovery-vault-prod"

# Create Recovery Services Vault
az backup vault create `
    --resource-group $resourceGroup `
    --name $recoveryVaultName `
    --location $location

# Configure backup policies
az backup policy create `
    --vault-name $recoveryVaultName `
    --resource-group $resourceGroup `
    --name "KoreNet-7Year-Policy" `
    --policy backup-policy-7year.json
```

## Phase 8: CI/CD Pipeline Setup

### Step 1: Create Azure DevOps Project

```powershell
# Create Azure DevOps project (if not exists)
az devops project create --name "KoreNet-Production"

# Set default project
az devops configure --defaults organization=https://dev.azure.com/<your-org> project=KoreNet-Production
```

### Step 2: Import Pipeline Configuration

```powershell
# Create pipeline from YAML file
az pipelines create `
    --name "KoreNet-v777-Production" `
    --description "Complete CI/CD pipeline for KoreNet v7.7.7" `
    --yaml-path azure-pipelines-korenet-v777.yml `
    --repository https://github.com/<your-org>/korenet `
    --branch main
```

### Step 3: Configure Pipeline Variables

```powershell
# Set pipeline variables
az pipelines variable create --name "AZURE_SUBSCRIPTION_ID" --value "<subscription-id>" --pipeline-name "KoreNet-v777-Production"
az pipelines variable create --name "RESOURCE_GROUP" --value "$resourceGroup" --pipeline-name "KoreNet-v777-Production"
az pipelines variable create --name "AKS_CLUSTER_NAME" --value "$aksClusterName" --pipeline-name "KoreNet-v777-Production"
az pipelines variable create --name "ACR_NAME" --value "$acrName" --pipeline-name "KoreNet-v777-Production"
```

## Phase 9: Validation and Testing

### Step 1: Run Comprehensive Validation

```powershell
# Execute validation script
.\validate-korenet-deployment.ps1 -Environment "production" -Namespace "korenet-production" -Version "7.7.7" -VerboseOutput
```

### Step 2: Performance Testing

```powershell
# Run load tests against the APIs
kubectl run --rm -i --tty load-test --image=busybox -- /bin/sh

# Inside the pod, test endpoints
wget -O- http://ledger-watcher-service:8080/health
wget -O- http://payment-processor-service:8080/health
wget -O- http://transaction-processor-service:8081/health
```

### Step 3: Security Validation

```powershell
# Run security scans
kubectl get vulnerabilityreports -A

# Check compliance status
az policy state list --filter "ComplianceState eq 'NonCompliant'" --resource-group $resourceGroup
```

## Phase 10: Production Readiness

### Step 1: DNS and SSL Configuration

```powershell
# Configure ingress with SSL
kubectl apply -f - <<EOF
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: korenet-ingress
  namespace: korenet-production
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
spec:
  tls:
  - hosts:
    - api.korenet.com
    secretName: korenet-tls-secret
  rules:
  - host: api.korenet.com
    http:
      paths:
      - path: /ledger
        pathType: Prefix
        backend:
          service:
            name: ledger-watcher-service
            port:
              number: 8080
      - path: /payments
        pathType: Prefix
        backend:
          service:
            name: payment-processor-service
            port:
              number: 8080
      - path: /transactions
        pathType: Prefix
        backend:
          service:
            name: transaction-processor-service
            port:
              number: 8081
EOF
```

### Step 2: Final Health Checks

```powershell
# Comprehensive health check
kubectl get all -n korenet-production
kubectl get all -n monitoring
kubectl get all -n velero

# Check external endpoints
curl -k https://api.korenet.com/ledger/health
curl -k https://api.korenet.com/payments/health
curl -k https://api.korenet.com/transactions/health
```

## Maintenance and Operations

### Daily Operations

1. **Monitor Application Health**
   ```powershell
   .\validate-korenet-deployment.ps1 -Environment production
   ```

2. **Check Backup Status**
   ```powershell
   velero backup get
   kubectl get backup -n velero
   ```

3. **Review Security Compliance**
   ```powershell
   az policy state list --resource-group $resourceGroup
   kubectl get vulnerabilityreports -A
   ```

### Weekly Operations

1. **Update Security Patches**
   ```powershell
   # Trigger security pipeline
   az pipelines run --name "KoreNet-v777-Production"
   ```

2. **Performance Review**
   ```powershell
   # Check Application Insights metrics
   # Review Grafana dashboards
   # Analyze resource utilization
   ```

3. **Backup Verification**
   ```powershell
   # Test backup restoration
   velero restore create --from-backup <backup-name>
   ```

### Emergency Procedures

1. **Disaster Recovery**
   ```powershell
   # Restore from backup
   velero restore create --from-backup <latest-backup>
   
   # Scale up replicas if needed
   kubectl scale deployment ledger-watcher --replicas=5 -n korenet-production
   ```

2. **Security Incident Response**
   ```powershell
   # Enable security monitoring
   kubectl apply -f security-incident-response.yaml
   
   # Isolate affected components
   kubectl patch deployment <affected-deployment> -p '{"spec":{"replicas":0}}'
   ```

## Troubleshooting Guide

### Common Issues

1. **Pod Startup Issues**
   ```powershell
   # Check pod logs
   kubectl logs -f <pod-name> -n korenet-production
   
   # Check events
   kubectl describe pod <pod-name> -n korenet-production
   ```

2. **Service Connectivity Issues**
   ```powershell
   # Test service resolution
   kubectl run test-pod --image=busybox --rm -it -- nslookup <service-name>
   
   # Check network policies
   kubectl get networkpolicy -n korenet-production
   ```

3. **Performance Issues**
   ```powershell
   # Check resource usage
   kubectl top pods -n korenet-production
   kubectl top nodes
   
   # Review HPA status
   kubectl get hpa -n korenet-production
   ```

## Support and Documentation

- **Architecture Documentation**: See architecture diagrams in `docs/architecture/`
- **API Documentation**: Available at `https://api.korenet.com/swagger`
- **Monitoring Dashboards**: Grafana at `https://<grafana-endpoint>`
- **Application Insights**: Azure Portal > Application Insights > korenet-appinsights-prod

## Security Contacts

- **Security Team**: security@korenet.com
- **DevOps Team**: devops@korenet.com
- **Emergency Hotline**: +1-XXX-XXX-XXXX

---

**Deployment Status**: ✅ Complete  
**Last Updated**: $(Get-Date)  
**Version**: 7.7.7  
**Environment**: Production