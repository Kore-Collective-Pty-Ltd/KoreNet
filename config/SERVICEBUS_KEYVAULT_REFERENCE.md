# Azure Service Bus - Key Vault Configuration
**KoreNet Production Environment - Version 7.7.7**

## 🔐 Key Vault Secret Details

| Property | Value |
|----------|-------|
| **Key Vault Name** | `koreconfigsa` |
| **Key Vault URI** | `https://koreconfigsa.vault.azure.net/` |
| **Secret Name** | `SERVICEBUS-CONNECTION-STRING` (compat: `SERVICE-BUS-CONNECTION-STRING`) |
| **Environment Variable** | `SERVICEBUS_CONNECTION_STRING` and `SERVICE_BUS_CONNECTION_STRING` |
| **Tier** | Premium |

## 📋 Quick Setup

### 1. Store Connection String (Run PowerShell Script)
```powershell
cd c:\Code\KoreNet\KoreNet\config
.\add-servicebus-secret.ps1
```

The script will:
- ✅ Authenticate with Azure
- ✅ Retrieve Service Bus connection string (or accept manual entry)
- ✅ Store in `koreconfigsa` Key Vault as `SERVICEBUS-CONNECTION-STRING` and `SERVICE-BUS-CONNECTION-STRING`
- ✅ Validate storage

### 2. Application Configuration Reference

**Current placeholder in `appsettings.Production.json`:**
```json
"Messaging": {
  "ServiceBus": {
    "ConnectionString": "#{SERVICEBUS_CONNECTION_STRING}#"
  }
}
```

This placeholder gets replaced at deployment time with Key Vault reference.

### 3. Azure App Service Configuration

Add application setting in Azure App Service:

| Name | Value |
|------|-------|
| `SERVICEBUS_CONNECTION_STRING` | `@Microsoft.KeyVault(VaultName=koreconfigsa;SecretName=SERVICEBUS-CONNECTION-STRING)` |
| `SERVICE_BUS_CONNECTION_STRING` | `@Microsoft.KeyVault(VaultName=koreconfigsa;SecretName=SERVICE-BUS-CONNECTION-STRING)` |

### 4. Managed Identity Access

Grant Key Vault access to the application's managed identity:

```bash
# Get managed identity principal ID
$principalId = az webapp identity show --name korenet-api --resource-group korenet-prod-rg --query principalId -o tsv

# Grant Key Vault access
az keyvault set-policy --name koreconfigsa --object-id $principalId --secret-permissions get list
```

## 🏗️ Service Bus Configuration

### Namespace Details
- **Namespace**: `korenet-prod` (or as configured)
- **Tier**: Premium (recommended for production)
- **Protocol**: AMQP with TLS 1.2

### Topics Created (40+ topics across 6 categories)

#### 1️⃣ Bank Messaging (7 topics)
- `bank.message.received`
- `bank.message.sent`
- `bank.transaction.initiated`
- `bank.transaction.completed`
- `bank.transaction.failed`
- `bank.reconciliation.required`
- `bank.statement.received`

**Subscription**: `korenet-bank-messaging`

#### 2️⃣ Teams Integration (6 topics)
- `teams.notification.alert`
- `teams.notification.info`
- `teams.notification.warning`
- `teams.notification.critical`
- `teams.escalation.required`
- `teams.escalation.resolved`

**Subscription**: `korenet-teams-integration`

#### 3️⃣ Agent Synchronization (6 topics)
- `agent.sync.state`
- `agent.sync.config`
- `agent.sync.data`
- `agent.registration.new`
- `agent.registration.updated`
- `agent.heartbeat`

**Subscription**: `korenet-agent-sync`

#### 4️⃣ Universal Ledger Synchronization (12 topics)
- `ledger.sync.ubl.entry` - Universal Bank Ledger
- `ledger.sync.ubl.batch`
- `ledger.sync.ubl.reconciliation`
- `ledger.sync.ull.entry` - Universal Liquidity Ledger
- `ledger.sync.ull.batch`
- `ledger.sync.ull.reconciliation`
- `ledger.sync.ual.entry` - Universal Asset Ledger
- `ledger.sync.ual.batch`
- `ledger.sync.ual.reconciliation`
- `ledger.sync.utl.entry` - Universal Transaction Ledger
- `ledger.sync.utl.batch`
- `ledger.sync.utl.reconciliation`

**Subscription**: `korenet-universal-ledger-sync`

#### 5️⃣ Core Events (6 topics)
- `system.startup.completed`
- `system.shutdown.initiated`
- `system.healthcheck.passed`
- `system.healthcheck.failed`
- `system.configuration.updated`
- `system.error.critical`

#### 6️⃣ Operations (6 topics)
- `operation.audit.log`
- `operation.compliance.report`
- `operation.security.alert`
- `operation.performance.metrics`
- `operation.deployment.completed`
- `operation.rollback.initiated`

## 🔧 Configuration Properties

### Encryption
- **Status**: ✅ Enabled
- **Algorithm**: AES-256

### Concurrency
- **Max Concurrent Calls**: 20 (production)
- **Prefetch Count**: 50 (production)

### Retry Policy
- **Max Retry Attempts**: 5
- **Retry Mode**: Exponential
- **Delay**: 1-30 seconds

### Failover Chain
1. **Primary**: Azure Service Bus (AMQP)
2. **Secondary**: Redis (if Service Bus unavailable)
3. **Tertiary**: gRPC (direct peer-to-peer)

## 🧪 Testing Connection

### Health Check Endpoint
```bash
curl https://korenet-api.azurewebsites.net/health/servicebus
```

Expected response:
```json
{
  "status": "Healthy",
  "provider": "AzureServiceBus",
  "namespace": "korenet-prod",
  "topicsEnabled": 43,
  "subscriptionsActive": 4,
  "lastMessageSent": "2024-01-20T10:30:45Z",
  "lastMessageReceived": "2024-01-20T10:30:47Z"
}
```

### Test Message Publishing
```csharp
// Example: Publish bank transaction event
await _eventBus.PublishAsync(new BankTransactionEvent
{
    TransactionId = "TXN-123456",
    BankCode = "FNB",
    Amount = 100000.00m,
    Currency = "ZAR",
    Status = "COMPLETED"
});
```

## 📊 Monitoring

### Key Metrics to Monitor
- **Message Throughput**: Messages/second per topic
- **Message Latency**: End-to-end processing time
- **Dead Letter Queue**: Failed messages requiring intervention
- **Active Subscriptions**: Health of consumers
- **Throttling Events**: Rate limit breaches

### Azure Monitor Queries
```kusto
// Service Bus metrics
AzureMetrics
| where ResourceProvider == "MICROSOFT.SERVICEBUS"
| where MetricName in ("IncomingMessages", "OutgoingMessages", "ActiveMessages")
| summarize avg(Average) by MetricName, bin(TimeGenerated, 5m)
```

## 🚨 Troubleshooting

### Connection Issues
1. **Verify secret exists**:
   ```bash
  az keyvault secret show --vault-name koreconfigsa --name SERVICEBUS-CONNECTION-STRING
  az keyvault secret show --vault-name koreconfigsa --name SERVICE-BUS-CONNECTION-STRING
   ```

2. **Check managed identity**:
   ```bash
   az webapp identity show --name korenet-api --resource-group korenet-prod-rg
   ```

3. **Test connectivity**:
   ```bash
   # From Azure Cloud Shell or VM in same VNet
   nslookup korenet-prod.servicebus.windows.net
   ```

### Message Delivery Failures
- Check Dead Letter Queue for each subscription
- Review message expiration settings (TTL)
- Verify subscription filters are not too restrictive
- Check if max delivery count is exceeded

### Performance Issues
- Increase `MaxConcurrentCalls` if CPU is underutilized
- Increase `PrefetchCount` for higher throughput
- Consider partitioning for very high volume topics
- Review message size (keep under 256KB for best performance)

## 📚 Additional Resources

- [Azure Service Bus Documentation](https://docs.microsoft.com/azure/service-bus-messaging/)
- [Key Vault References](https://docs.microsoft.com/azure/app-service/app-service-key-vault-references)
- [KoreNet Messaging Library](../src/KoreNet.Messaging/README.md)
- [Event Types Reference](../src/KoreNet.Messaging/Models/KoreNetEvent.cs)

## ✅ Production Checklist

- [ ] Service Bus namespace created (Premium tier)
- [ ] Connection string stored in `koreconfigsa` Key Vault
- [ ] Application setting configured with Key Vault reference
- [ ] Managed identity granted Key Vault access
- [ ] All 40+ topics created in Service Bus namespace
- [ ] Subscriptions created for 4 main topic groups
- [ ] Dead letter queue monitoring configured
- [ ] Alert rules set up for critical failures
- [ ] Encryption enabled and validated
- [ ] Failover mechanisms tested (Service Bus → Redis → gRPC)
- [ ] Health check endpoint responding correctly
- [ ] Load testing completed with expected message volume
- [ ] Monitoring dashboards configured in Azure Monitor
- [ ] Runbook updated with Service Bus procedures

---
**Document Version**: 1.0  
**Last Updated**: 2024-01-20  
**Maintained By**: KoreNet DevOps Team  
**Environment**: Production (ASPNETCORE_ENVIRONMENT=Production)
