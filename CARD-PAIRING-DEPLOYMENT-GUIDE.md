# 🚀 Card Pairing System - Deployment & Usage Guide

## 📍 WHERE TO DEPLOY

### 🏛️ Production Environment: Azure Kubernetes Service (AKS)

**Primary Deployment Location:**
- **Resource Group**: `korenetprod`
- **AKS Cluster**: `akskoreneet`
- **Region**: East US 2
- **Namespace**: `default`

**Infrastructure Components:**
```yaml
Azure Resources:
├── AKS Cluster (akskoreneet)
│   ├── korenet-api pods (card pairing APIs)
│   ├── vault services (account management)
│   ├── compliance services (OFAC/AML/KYC)
│   └── settlement services (multi-layer sync)
│
├── Azure Key Vault (koreconfigsa)
│   ├── JWT tokens
│   ├── Emergency JWT tokens
│   ├── API keys
│   └── LICK HMAC keys
│
├── PostgreSQL Database
│   ├── vault_accounts table
│   ├── card_vault_link table
│   ├── external_accounts table
│   └── settlement_layers table
│
└── Azure Container Registry (korenetsacr)
    └── PowerShell modules container
```

## 🔧 DEPLOYMENT STEPS

### Step 1: Infrastructure Prerequisites

#### 1.1 Azure Authentication
```powershell
# Login to Azure
az login

# Set subscription
az account set --subscription "your-subscription-id"

# Get AKS credentials
az aks get-credentials --resource-group korenetprod --name akskoreneet
```

#### 1.2 Verify AKS Access
```powershell
# Check cluster connectivity
kubectl cluster-info

# List running pods
kubectl get pods -n default

# Verify korenet-api is running
kubectl get pods -l app=korenet-api
```

### Step 2: Deploy Card Pairing Scripts

#### 2.1 Upload to AKS Pod
```powershell
# Get running korenet-api pod
$podName = kubectl get pods -l app=korenet-api -o jsonpath="{.items[0].metadata.name}"

# Copy card pairing scripts to pod
kubectl cp card-pairing-automation.ps1 $podName:/app/scripts/
kubectl cp card-pairing-validation.psm1 $podName:/app/modules/
kubectl cp card-pairing-emergency.psm1 $podName:/app/modules/
kubectl cp test-card-pairing.ps1 $podName:/app/scripts/
```

#### 2.2 Alternative: Container Deployment
```yaml
# card-pairing-configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: card-pairing-scripts
  namespace: default
data:
  card-pairing-automation.ps1: |
    # [Full script content from card-pairing-automation.ps1]
  card-pairing-validation.psm1: |
    # [Full module content from card-pairing-validation.psm1]
  card-pairing-emergency.psm1: |
    # [Full module content from card-pairing-emergency.psm1]
```

```powershell
# Deploy configmap
kubectl apply -f card-pairing-configmap.yaml

# Mount to korenet-api deployment
kubectl patch deployment korenet-api -p '{"spec":{"template":{"spec":{"volumes":[{"name":"card-pairing-scripts","configMap":{"name":"card-pairing-scripts"}}],"containers":[{"name":"korenet-api","volumeMounts":[{"name":"card-pairing-scripts","mountPath":"/app/card-pairing"}]}]}}}}'
```

### Step 3: Configure Environment Variables

#### 3.1 Azure Key Vault Secrets
```powershell
# Set required secrets in Azure Key Vault
az keyvault secret set --vault-name koreconfigsa --name "jwt-token" --value "your_jwt_token"
az keyvault secret set --vault-name koreconfigsa --name "emergency-jwt-token" --value "your_emergency_jwt_token"
az keyvault secret set --vault-name koreconfigsa --name "jwt-secret-key" --value "FqZ4zNkaQ4eWOGNWsJsKHf2cdzYd7Dioa9Mf+/vAwlg="
az keyvault secret set --vault-name koreconfigsa --name "lick-hmac-key" --value "your_lick_hmac_key"
```

#### 3.2 Kubernetes Secret
```yaml
# card-pairing-secrets.yaml
apiVersion: v1
kind: Secret
metadata:
  name: card-pairing-secrets
  namespace: default
type: Opaque
data:
  JWT_TOKEN: <base64-encoded-jwt-token>
  EMERGENCY_JWT_TOKEN: <base64-encoded-emergency-jwt-token>
  JWT_SECRET_KEY: <base64-encoded-jwt-secret>
  LICK_HMAC_KEY: <base64-encoded-lick-key>
```

```powershell
kubectl apply -f card-pairing-secrets.yaml
```

### Step 4: API Endpoint Configuration

#### 4.1 Internal Cluster APIs
```yaml
Primary APIs (Internal):
- http://korenet-api:8080/api/v1
- http://vault-service:8080/api/v1  
- http://compliance-service:8080/api/v1
- http://settlement-service:8080/api/v1

Emergency APIs (Internal):
- http://korenet-api:8080/api/v1/emergency
- http://vault-service:8080/api/v1/emergency
```

#### 4.2 External Production APIs
```yaml
Primary APIs (External):
- https://api.livinci-codex.com/api/v1
- https://api.korenet.cloud/api/v1

Emergency APIs (External):  
- https://api.livinci-codex.com/api/v1/emergency
- https://api.korenet.cloud/api/v1/emergency
```

## 🎯 HOW TO USE THE CARD PAIRING SYSTEM

### Method 1: Direct Pod Execution (Recommended for Production)

#### 1.1 Access the AKS Pod
```powershell
# Get running korenet-api pod
$podName = kubectl get pods -l app=korenet-api -o jsonpath="{.items[0].metadata.name}"

# Execute interactive shell
kubectl exec -it $podName -- pwsh
```

#### 1.2 Run Card Pairing Inside Pod
```powershell
# Inside the pod
cd /app/card-pairing

# Standard production execution
.\card-pairing-automation.ps1 `
    -VaultId "vault_7f2e9a1b-4c8d-4e5f-9a0b-1c2d3e4f5a6b" `
    -CardToken "card_3k9j2h5g-8f7e-4a2b-9c8d-7e6f5a4b3c2d" `
    -NewAccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -Force

# Emergency override (critical issues only)
.\card-pairing-automation.ps1 `
    -VaultId "vault_7f2e9a1b-4c8d-4e5f-9a0b-1c2d3e4f5a6b" `
    -CardToken "card_3k9j2h5g-8f7e-4a2b-9c8d-7e6f5a4b3c2d" `
    -NewAccountId "acc_5m8n7b4c-2d1e-4f5a-8b9c-6d7e8f9a0b1c" `
    -EmergencyOverride `
    -Force
```

### Method 2: Server-Side Execution via kubectl

#### 2.1 One-Command Execution
```powershell
# Standard execution
kubectl exec $podName -- pwsh -c "
cd /app/card-pairing
.\card-pairing-automation.ps1 -VaultId 'vault_123' -CardToken 'card_456' -NewAccountId 'acc_789' -Force
"

# Dry run testing
kubectl exec $podName -- pwsh -c "
cd /app/card-pairing
.\card-pairing-automation.ps1 -VaultId 'vault_123' -CardToken 'card_456' -NewAccountId 'acc_789' -DryRun
"
```

#### 2.2 Copy Results Back
```powershell
# Copy automation report from pod
kubectl cp $podName:/app/card-pairing/card-pairing-automation-report-*.json ./

# Copy test report from pod
kubectl cp $podName:/app/card-pairing/card-pairing-test-report-*.json ./
```

### Method 3: Local Development/Testing

#### 3.1 Prerequisites Setup
```powershell
# Set environment variables
$env:JWT_TOKEN = "your_jwt_token"
$env:EMERGENCY_JWT_TOKEN = "your_emergency_jwt_token"
$env:JWT_SECRET_KEY = "FqZ4zNkaQ4eWOGNWsJsKHf2cdzYd7Dioa9Mf+/vAwlg="

# Set API endpoints for external access
$env:API_BASE_URL = "https://api.livinci-codex.com/api/v1"
```

#### 3.2 Run Locally
```powershell
# Quick test
.\test-card-pairing.ps1 -QuickTest

# Full automation (careful - this hits production APIs)
.\card-pairing-automation.ps1 `
    -VaultId "vault_123" `
    -CardToken "card_456" `
    -NewAccountId "acc_789" `
    -DryRun  # Always use DryRun first
```

## 🔄 COMMON USAGE SCENARIOS

### Scenario 1: Bank Account Closure
```powershell
# Customer's bank closed their account emergency
kubectl exec $podName -- pwsh -c "
Import-Module /app/card-pairing/card-pairing-emergency.psm1
Invoke-EmergencyCardRepair -VaultId 'customer_vault_123' -CardToken 'customer_card_456' -NewAccountId 'new_account_789' -Force
"
```

### Scenario 2: Compliance Issues
```powershell
# High-risk customer needs emergency override
kubectl exec $podName -- pwsh -c "
cd /app/card-pairing
.\card-pairing-automation.ps1 -VaultId 'highrisk_vault_123' -CardToken 'highrisk_card_456' -NewAccountId 'verified_account_789' -EmergencyOverride -Force
"
```

### Scenario 3: Batch Operations
```powershell
# Multiple cards needing pairing updates
$affectedCards = @(
    @{ VaultId = "vault_1"; CardToken = "card_1"; NewAccountId = "acc_1" },
    @{ VaultId = "vault_2"; CardToken = "card_2"; NewAccountId = "acc_2" },
    @{ VaultId = "vault_3"; CardToken = "card_3"; NewAccountId = "acc_3" }
)

foreach ($card in $affectedCards) {
    kubectl exec $podName -- pwsh -c "
    cd /app/card-pairing
    .\card-pairing-automation.ps1 -VaultId '$($card.VaultId)' -CardToken '$($card.CardToken)' -NewAccountId '$($card.NewAccountId)' -Force
    "
    Start-Sleep -Seconds 30  # Rate limiting between operations
}
```

### Scenario 4: Health Monitoring
```powershell
# Regular health checks
kubectl exec $podName -- pwsh -c "
Import-Module /app/card-pairing/card-pairing-validation.psm1
Invoke-ComprehensiveValidation -VaultId 'monitored_vault_123' -CardToken 'monitored_card_456' -AccountId 'current_account_789'
"
```

## 📊 MONITORING & OPERATIONS

### Log Access
```powershell
# View korenet-api logs
kubectl logs -f deployment/korenet-api

# View specific pod logs
kubectl logs -f $podName

# View logs from card pairing operations
kubectl exec $podName -- tail -f /app/logs/card-pairing.log
```

### Health Checks
```powershell
# System health
kubectl exec $podName -- pwsh -c "
Import-Module /app/card-pairing/card-pairing-emergency.psm1
Invoke-DiagnosticHealthCheck -VaultId 'system_vault' -CardToken 'system_card' -AccountId 'system_account'
"

# API connectivity test
kubectl exec $podName -- curl -s http://localhost:8080/health
```

### Report Collection
```powershell
# Collect all reports
kubectl exec $podName -- find /app/card-pairing -name "*.json" -type f -exec ls -la {} \;

# Copy reports to local
kubectl cp $podName:/app/card-pairing/ ./card-pairing-reports/ -c korenet-api
```

## 🚨 EMERGENCY PROCEDURES

### Critical Production Issue
```powershell
# Emergency access to production
az aks get-credentials --resource-group korenetprod --name akskoreneet --admin

# Direct emergency execution
$podName = kubectl get pods -l app=korenet-api -o jsonpath="{.items[0].metadata.name}"
kubectl exec -it $podName -- pwsh

# Inside pod - emergency repair
cd /app/card-pairing
Import-Module ./card-pairing-emergency.psm1
Invoke-EmergencyCardRepair -VaultId "CRITICAL_VAULT_ID" -CardToken "CRITICAL_CARD_TOKEN" -NewAccountId "NEW_ACCOUNT_ID" -Force
```

### System Recovery
```powershell
# Get troubleshooting guidance
kubectl exec $podName -- pwsh -c "
Import-Module /app/card-pairing/card-pairing-emergency.psm1
Get-TroubleshootingGuidance -IssueType 'card-pairing-failure'
"

# Resolve common issues automatically
kubectl exec $podName -- pwsh -c "
Import-Module /app/card-pairing/card-pairing-emergency.psm1
Resolve-CommonIssues -VaultId 'problematic_vault' -CardToken 'problematic_card' -NewAccountId 'recovery_account'
"
```

## 🔒 SECURITY CONSIDERATIONS

### Authentication
- JWT tokens stored in Azure Key Vault
- Emergency tokens with elevated permissions
- LICK HMAC signatures for API calls
- TLS 1.3+ encryption for all communications

### Access Control
- RBAC permissions for AKS access
- Pod-level security policies
- Network policies for internal communication
- Audit trails for all operations

### Compliance
- OFAC/AML/KYC integration
- Regulatory approval workflows
- Risk assessment scoring
- Geographic compliance checks

## 🎯 SUCCESS METRICS

### Expected Performance
- **99.5%** success rate for standard operations
- **<2 minutes** average processing time
- **<5%** emergency override usage
- **Zero** compliance violations

### Monitoring Dashboards
```powershell
# Access Azure Monitor
az monitor metrics list --resource "/subscriptions/your-sub/resourceGroups/korenetprod/providers/Microsoft.ContainerService/managedClusters/akskoreneet"

# Application Insights queries
kubectl exec $podName -- curl -s "https://your-app-insights.applicationinsights.azure.com/api/v1/queries"
```

## 📞 SUPPORT & ESCALATION

### Contact Matrix
1. **Level 1**: Standard automation with validation
2. **Level 2**: Force override for non-critical issues  
3. **Level 3**: Emergency override for critical issues
4. **Level 4**: Manual intervention and system administration

### Emergency Contacts
- **AKS Admin**: For cluster-level issues
- **Database Admin**: For PostgreSQL problems
- **Security Team**: For authentication failures
- **Compliance Team**: For regulatory issues

---

## 🎉 QUICK START CHECKLIST

✅ **Infrastructure Ready**
- [ ] AKS cluster `akskoreneet` accessible
- [ ] korenet-api pods running
- [ ] Azure Key Vault `koreconfigsa` configured
- [ ] Database connectivity verified

✅ **Scripts Deployed**
- [ ] card-pairing-automation.ps1 uploaded
- [ ] card-pairing-validation.psm1 uploaded  
- [ ] card-pairing-emergency.psm1 uploaded
- [ ] test-card-pairing.ps1 uploaded

✅ **Secrets Configured**
- [ ] JWT_TOKEN in Key Vault
- [ ] EMERGENCY_JWT_TOKEN in Key Vault
- [ ] JWT_SECRET_KEY in Key Vault
- [ ] LICK_HMAC_KEY in Key Vault

✅ **Testing Complete**
- [ ] `.\test-card-pairing.ps1 -QuickTest` passes
- [ ] API connectivity verified
- [ ] Module imports successful
- [ ] Sample dry run completed

**Ready to use! Start with dry runs, then proceed to production operations.**

For detailed examples and advanced scenarios, see `CARD-PAIRING-USAGE-EXAMPLES.md`.