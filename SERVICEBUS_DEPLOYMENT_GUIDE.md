# 🚀 Azure Service Bus - Production Deployment Guide
**KoreNet Messaging Infrastructure - Version 77777.7.7**

---

## ✅ Prerequisites Checklist

- [ ] Azure CLI installed and configured
- [ ] Access to Azure subscription (Owner or Contributor role)
- [ ] Access to `koreconfigsa` Key Vault (Key Vault Secrets Officer role)
- [ ] Service Bus namespace created (or permissions to create one)
- [ ] Managed Identity configured for KoreNet API
- [ ] Production deployment pipeline ready

---

## 🏗️ Step-by-Step Deployment

### Step 1: Store Service Bus Connection String in Key Vault

**Time Required**: ~5 minutes

```powershell
# Navigate to config directory
cd c:\Code\KoreNet\KoreNet\config

# Run the automated setup script
.\add-servicebus-secret.ps1
```

**What this script does:**
1. ✓ Authenticates with Azure
2. ✓ Retrieves Service Bus connection string from namespace (or accepts manual entry)
3. ✓ Validates connection string format
4. ✓ Stores as `SERVICEBUS-CONNECTION-STRING` in `koreconfigsa` Key Vault
5. ✓ Verifies successful storage

**Expected Output:**
```
═══════════════════════════════════════════════════════════
Azure Service Bus Connection String Configuration
Key Vault: koreconfigsa
═══════════════════════════════════════════════════════════

✓ Azure CLI version: 2.x.x
✓ Logged in as: your-email@domain.com
✓ Connection string retrieved successfully
  Namespace: korenet-prod
  Endpoint: Endpoint=sb://korenet-prod.servicebus.windows.net
✓ Secret stored successfully!
  Secret Name: SERVICEBUS-CONNECTION-STRING
  Version: abc123def456
```

---

### Step 2: Configure Application Settings

**For Azure App Service:**

```bash
# Set connection string from Key Vault
az webapp config appsettings set \
  --name korenet-api \
  --resource-group korenet-prod-rg \
  --settings SERVICEBUS_CONNECTION_STRING="@Microsoft.KeyVault(VaultName=koreconfigsa;SecretName=SERVICEBUS-CONNECTION-STRING)"
```

**For Azure Container Apps:**

```bash
# Set secret reference
az containerapp secret set \
  --name korenet-api \
  --resource-group korenet-prod-rg \
  --secrets servicebus-cs=keyvaultref:https://koreconfigsa.vault.azure.net/secrets/SERVICEBUS-CONNECTION-STRING,identityref:/subscriptions/{sub-id}/resourceGroups/{rg}/providers/Microsoft.ManagedIdentity/userAssignedIdentities/{identity-name}

# Update environment variable
az containerapp update \
  --name korenet-api \
  --resource-group korenet-prod-rg \
  --set-env-vars SERVICEBUS_CONNECTION_STRING=secretref:servicebus-cs
```

**For Local Development (appsettings.Development.json):**

```json
{
  "Messaging": {
    "ServiceBus": {
      "ConnectionString": "Endpoint=sb://korenet-dev.servicebus.windows.net/;SharedAccessKeyName=...;SharedAccessKey=..."
    }
  }
}
```

> ⚠️ **Never commit connection strings to source control!** Use User Secrets for local development:
> ```bash
> dotnet user-secrets set "Messaging:ServiceBus:ConnectionString" "Endpoint=sb://..."
> ```

---

### Step 3: Grant Managed Identity Access to Key Vault

```bash
# Get the managed identity principal ID
PRINCIPAL_ID=$(az webapp identity show \
  --name korenet-api \
  --resource-group korenet-prod-rg \
  --query principalId \
  --output tsv)

# Grant Key Vault secret read access
az keyvault set-policy \
  --name koreconfigsa \
  --object-id $PRINCIPAL_ID \
  --secret-permissions get list
```

**Verify access:**
```bash
az keyvault secret show \
  --vault-name koreconfigsa \
  --name SERVICEBUS-CONNECTION-STRING \
  --query id
```

---

### Step 4: Create Service Bus Topics and Subscriptions

**Option A: Using Azure Portal**
1. Navigate to Service Bus namespace: `korenet-prod`
2. Go to "Topics" blade
3. Create topics listed in `SERVICEBUS_KEYVAULT_REFERENCE.md` (40+ topics)
4. For each topic, create subscriptions as documented

**Option B: Using Azure CLI (Automated)**

Create a script `create-servicebus-topics.sh`:

```bash
#!/bin/bash
NAMESPACE="korenet-prod"
RG="korenet-prod-rg"

# Bank Messaging Topics
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name bank.message.received
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name bank.message.sent
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name bank.transaction.initiated
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name bank.transaction.completed
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name bank.transaction.failed
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name bank.reconciliation.required
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name bank.statement.received

# Create subscription for Bank Messaging
for topic in bank.message.received bank.message.sent bank.transaction.initiated bank.transaction.completed bank.transaction.failed bank.reconciliation.required bank.statement.received; do
  az servicebus topic subscription create \
    --namespace-name $NAMESPACE \
    --resource-group $RG \
    --topic-name $topic \
    --name korenet-bank-messaging
done

# Teams Integration Topics
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name teams.notification.alert
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name teams.notification.info
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name teams.notification.warning
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name teams.notification.critical
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name teams.escalation.required
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name teams.escalation.resolved

# Create subscription for Teams Integration
for topic in teams.notification.alert teams.notification.info teams.notification.warning teams.notification.critical teams.escalation.required teams.escalation.resolved; do
  az servicebus topic subscription create \
    --namespace-name $NAMESPACE \
    --resource-group $RG \
    --topic-name $topic \
    --name korenet-teams-integration
done

# Agent Synchronization Topics
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name agent.sync.state
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name agent.sync.config
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name agent.sync.data
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name agent.registration.new
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name agent.registration.updated
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name agent.heartbeat

# Create subscription for Agent Sync
for topic in agent.sync.state agent.sync.config agent.sync.data agent.registration.new agent.registration.updated agent.heartbeat; do
  az servicebus topic subscription create \
    --namespace-name $NAMESPACE \
    --resource-group $RG \
    --topic-name $topic \
    --name korenet-agent-sync
done

# Universal Ledger Sync Topics (UBL, ULL, UAL, UTL)
# UBL - Universal Bank Ledger
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.ubl.entry
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.ubl.batch
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.ubl.reconciliation

# ULL - Universal Liquidity Ledger
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.ull.entry
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.ull.batch
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.ull.reconciliation

# UAL - Universal Asset Ledger
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.ual.entry
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.ual.batch
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.ual.reconciliation

# UTL - Universal Transaction Ledger
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.utl.entry
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.utl.batch
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name ledger.sync.utl.reconciliation

# Create subscription for Universal Ledger Sync
for topic in ledger.sync.ubl.entry ledger.sync.ubl.batch ledger.sync.ubl.reconciliation ledger.sync.ull.entry ledger.sync.ull.batch ledger.sync.ull.reconciliation ledger.sync.ual.entry ledger.sync.ual.batch ledger.sync.ual.reconciliation ledger.sync.utl.entry ledger.sync.utl.batch ledger.sync.utl.reconciliation; do
  az servicebus topic subscription create \
    --namespace-name $NAMESPACE \
    --resource-group $RG \
    --topic-name $topic \
    --name korenet-universal-ledger-sync
done

# Core Events Topics
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name system.startup.completed
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name system.shutdown.initiated
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name system.healthcheck.passed
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name system.healthcheck.failed
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name system.configuration.updated
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name system.error.critical

# Operations Topics
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name operation.audit.log
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name operation.compliance.report
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name operation.security.alert
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name operation.performance.metrics
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name operation.deployment.completed
az servicebus topic create --namespace-name $NAMESPACE --resource-group $RG --name operation.rollback.initiated

echo "✅ All Service Bus topics and subscriptions created successfully!"
```

Run the script:
```bash
chmod +x create-servicebus-topics.sh
./create-servicebus-topics.sh
```

---

### Step 5: Deploy Application

**Build and publish:**
```bash
cd c:\Code\KoreNet\KoreNet
dotnet publish -c Release -o ./publish
```

**Deploy to Azure:**
```bash
# Using Azure CLI
az webapp deployment source config-zip \
  --resource-group korenet-prod-rg \
  --name korenet-api \
  --src ./publish.zip
```

**Or using Azure DevOps pipeline:**
```yaml
# azure-pipelines.yml (excerpt)
- task: AzureWebApp@1
  inputs:
    azureSubscription: 'KoreNet-Production'
    appName: 'korenet-api'
    package: '$(Build.ArtifactStagingDirectory)/**/*.zip'
    appSettings: |
      -ASPNETCORE_ENVIRONMENT Production
      -SERVICEBUS_CONNECTION_STRING "@Microsoft.KeyVault(VaultName=koreconfigsa;SecretName=SERVICEBUS-CONNECTION-STRING)"
```

---

### Step 6: Verify Deployment

**Test 1: Health Check**
```bash
curl https://korenet-api.azurewebsites.net/health
```

Expected response:
```json
{
  "status": "Healthy",
  "checks": {
    "servicebus": {
      "status": "Healthy",
      "provider": "AzureServiceBus",
      "namespace": "korenet-prod",
      "topicsEnabled": 43
    }
  }
}
```

**Test 2: Publish Test Message**
```bash
curl -X POST https://korenet-api.azurewebsites.net/api/messaging/test \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -d '{
    "topic": "system.healthcheck.passed",
    "message": "Service Bus deployment test"
  }'
```

**Test 3: Check Azure Monitor**
```bash
# View Service Bus metrics
az monitor metrics list \
  --resource /subscriptions/{sub-id}/resourceGroups/korenet-prod-rg/providers/Microsoft.ServiceBus/namespaces/korenet-prod \
  --metric IncomingMessages \
  --interval PT1M
```

---

## 📊 Post-Deployment Configuration

### 1. Set Up Monitoring Alerts

```bash
# Alert on Service Bus connection failures
az monitor metrics alert create \
  --name "ServiceBus-ConnectionFailures" \
  --resource-group korenet-prod-rg \
  --scopes /subscriptions/{sub-id}/resourceGroups/korenet-prod-rg/providers/Microsoft.ServiceBus/namespaces/korenet-prod \
  --condition "total ServerErrors > 10" \
  --window-size 5m \
  --evaluation-frequency 1m \
  --action email admin@korenet.vip

# Alert on dead letter queue messages
az monitor metrics alert create \
  --name "ServiceBus-DeadLetterMessages" \
  --resource-group korenet-prod-rg \
  --scopes /subscriptions/{sub-id}/resourceGroups/korenet-prod-rg/providers/Microsoft.ServiceBus/namespaces/korenet-prod \
  --condition "total DeadLetterMessages > 0" \
  --window-size 5m \
  --evaluation-frequency 1m \
  --action email devops@korenet.vip
```

### 2. Configure Log Analytics

```bash
# Enable diagnostic settings
az monitor diagnostic-settings create \
  --name "ServiceBus-Diagnostics" \
  --resource /subscriptions/{sub-id}/resourceGroups/korenet-prod-rg/providers/Microsoft.ServiceBus/namespaces/korenet-prod \
  --workspace /subscriptions/{sub-id}/resourceGroups/korenet-prod-rg/providers/Microsoft.OperationalInsights/workspaces/korenet-logs \
  --logs '[{"category": "OperationalLogs", "enabled": true}]' \
  --metrics '[{"category": "AllMetrics", "enabled": true}]'
```

### 3. Set Up Backup/Disaster Recovery

```bash
# Enable geo-disaster recovery pairing (Premium tier)
az servicebus georecovery-alias set \
  --resource-group korenet-prod-rg \
  --namespace-name korenet-prod \
  --alias korenet-servicebus-dr \
  --partner-namespace /subscriptions/{sub-id}/resourceGroups/korenet-dr-rg/providers/Microsoft.ServiceBus/namespaces/korenet-dr
```

---

## 🧪 Testing Scenarios

### Scenario 1: Bank Transaction Flow
```csharp
// Publish bank transaction event
await eventBus.PublishAsync(new BankTransactionEvent
{
    TransactionId = "TEST-001",
    BankCode = "FNB",
    Amount = 1000.00m,
    Currency = "ZAR",
    Status = "INITIATED"
});

// Verify received in subscription
// Check Azure Portal > Service Bus > Topics > bank.transaction.initiated
```

### Scenario 2: Teams Escalation
```csharp
// Trigger critical alert to Teams
await eventBus.PublishAsync(new TeamsEscalationEvent
{
    Severity = "CRITICAL",
    Title = "Service Bus Deployment Test",
    Description = "Testing escalation flow",
    AssignedTo = "devops-team"
});

// Verify Teams channel receives notification
```

### Scenario 3: Ledger Synchronization
```csharp
// Sync entry to Universal Bank Ledger (UBL)
await eventBus.PublishAsync(new UBLSyncEvent
{
    LedgerId = "UBL-001",
    EntryId = "ENTRY-001",
    EntryType = "DEBIT",
    Amount = 50000.00m,
    AccountId = "ACC-123"
});

// Verify reconciliation in target ledger system
```

---

## 🚨 Troubleshooting

### Issue: Connection String Not Resolved
**Symptom**: Application logs show "Connection string is null or empty"

**Solution**:
1. Verify Key Vault secret exists:
   ```bash
   az keyvault secret show --vault-name koreconfigsa --name SERVICEBUS-CONNECTION-STRING
   ```
2. Check managed identity has access:
   ```bash
   az keyvault show --name koreconfigsa --query properties.accessPolicies
   ```
3. Restart app service:
   ```bash
   az webapp restart --name korenet-api --resource-group korenet-prod-rg
   ```

### Issue: Topics Not Found
**Symptom**: "Topic 'bank.message.received' does not exist"

**Solution**:
Run topic creation script (Step 4) or manually create in Azure Portal

### Issue: Messages Going to Dead Letter Queue
**Symptom**: Messages not processed, appearing in DLQ

**Solution**:
1. Check subscription filters
2. Review message TTL settings
3. Check if max delivery count exceeded
4. Investigate processing errors in application logs

---

## 📚 Additional Documentation

- **Configuration Reference**: `config/SERVICEBUS_KEYVAULT_REFERENCE.md`
- **Event Types**: `src/KoreNet.Messaging/Models/KoreNetEvent.cs`
- **Setup Script**: `config/add-servicebus-secret.ps1`
- **API Keys**: `config/production-api-keys.json`

---

## ✅ Final Production Checklist

- [ ] Service Bus connection string stored in Key Vault
- [ ] Application settings configured with Key Vault reference
- [ ] Managed identity granted Key Vault access
- [ ] All 40+ topics created in Service Bus namespace
- [ ] 4 main subscriptions created (bank, teams, agent, ledger)
- [ ] Application deployed to production
- [ ] Health check endpoint responding
- [ ] Test messages published and consumed successfully
- [ ] Monitoring alerts configured
- [ ] Log Analytics enabled
- [ ] Dead letter queue monitoring active
- [ ] Disaster recovery enabled (if Premium tier)
- [ ] Documentation updated
- [ ] Team notified of new Service Bus infrastructure

---

**🎉 Service Bus is now active in production and ready to handle:**
- ✅ Bank messaging with KoreNet and all teams
- ✅ Microsoft Teams integration
- ✅ Agent synchronization
- ✅ Universal ledger synchronization (UBL, ULL, UAL, UTL)
- ✅ All other necessary messaging functions

---

**Support Contact**: devops@korenet.vip  
**Version**: 77777.7.7  
**Last Updated**: 2024-01-20
