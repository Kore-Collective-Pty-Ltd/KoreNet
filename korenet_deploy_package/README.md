# KoreNet ConfigMap-Driven Compliance Digest Deployment Package

This package contains everything needed to deploy the ConfigMap-driven compliance digest system for KoreVault to production.

## 🎯 What's Included

- **ConfigMap Integration**: Vault status data stored in Kubernetes ConfigMap
- **Real-time Updates**: Message bus integration for vault status changes
- **Compliance Digest Script**: Bash script for generating audit-ready reports
- **Production Deployment**: Helm-based deployment with retry logic and monitoring

## 📋 Prerequisites

### Required Tools
- `kubectl` configured with access to target Kubernetes cluster
- `helm` v3.x installed
- Kubernetes cluster with sufficient resources

### Required Access
- Kubernetes cluster admin or namespace admin permissions
- Container registry access for KoreNet images
- Network connectivity to `api.korenet.cloud`

### Environment Variables
```bash
export KORENET_NAMESPACE="korenet"              # Target namespace
export KORENET_RELEASE="korenet-umbrella"       # Helm release name
export TEAMS_WEBHOOK_URL="https://hooks.teams.com/..."  # Optional notifications
export DEPLOY_TIMEOUT="15m"                     # Deployment timeout
```

## 🚀 Quick Start

### 1. Verify Prerequisites
```bash
# Check kubectl access
kubectl cluster-info

# Check helm installation
helm version

# Verify namespace access
kubectl get namespaces
```

### 2. Deploy KoreNet with ConfigMap System
```bash
# Make scripts executable
chmod +x deploy_korenet.sh generate_korevault_compliance_digest.sh

# Deploy to production
./deploy_korenet.sh
```

### 3. Verify Deployment
```bash
# Check ConfigMap exists
kubectl get configmap korevault-configmap -n korenet

# View vault data
kubectl get configmap korevault-configmap -n korenet -o jsonpath='{.data.vaults}'

# Check KoreVault pods
kubectl get pods -n korenet -l app.kubernetes.io/name=korevault
```

### 4. Generate Compliance Digest
```bash
# Generate audit-ready compliance report
./generate_korevault_compliance_digest.sh

# View generated report
ls -la /tmp/korevault_compliance_digest_*.txt
```

## 📊 ConfigMap Structure

The `korevault-configmap` contains vault status data in this format:
```
vault_name=status:local_ids
```

### Status Values
- `SYNCED` - ✅ Fully Synced & Bank ID Assigned
- `PENDING_BANK_ID` - 🟡 Synced but Pending Bank ID  
- `BLOCKED_SIGNATURES` - 🔴 Not Fully Synced / No Bank ID

### Example Data
```
NBD=SYNCED:NBD-VAULT-202508-0097745-AE
Capitec=PENDING_BANK_ID:CAP-VAULT-202508-004
BNYM=BLOCKED_SIGNATURES:BNYM-ESC-202508-ESC-002
```

## 🔧 Configuration Files

### `config/values.yaml`
Main Helm values for KoreNet umbrella chart

### `config/korevault-values.yaml`
KoreVault-specific configuration including:
- ConfigMap mounting
- Environment variables
- Resource limits
- Service configuration

## 🔄 Real-time Status Updates

The system automatically updates ConfigMap when vault status changes occur:

1. **Vault Operation** → Message Bus (`vault.operations` topic)
2. **ConfigMapUpdateService** → Processes status change
3. **ConfigMap Update** → Kubernetes ConfigMap updated
4. **Compliance Digest** → Reflects new status immediately

## 📈 Monitoring & Verification

### Health Checks
```bash
# Check all KoreNet services
kubectl get pods -n korenet

# View service logs
kubectl logs -n korenet -l app.kubernetes.io/name=korevault

# Check ConfigMap updates
kubectl describe configmap korevault-configmap -n korenet
```

### Compliance Reporting
```bash
# Generate compliance digest
./generate_korevault_compliance_digest.sh

# Schedule regular reports (cron example)
0 9 * * * /path/to/generate_korevault_compliance_digest.sh
```

## 🚨 Troubleshooting

### Common Issues

**ConfigMap Not Found**
```bash
kubectl get configmap -n korenet
kubectl describe configmap korevault-configmap -n korenet
```

**Pod Not Starting**
```bash
kubectl describe pod -n korenet -l app.kubernetes.io/name=korevault
kubectl logs -n korenet -l app.kubernetes.io/name=korevault
```

**Compliance Digest Fails**
```bash
# Check kubectl access
kubectl auth can-i get configmap -n korenet

# Verify ConfigMap data
kubectl get configmap korevault-configmap -n korenet -o yaml
```

### Support
- Check deployment logs: `kubectl logs -n korenet deployment/korevault`
- View ConfigMap events: `kubectl get events -n korenet --field-selector involvedObject.name=korevault-configmap`
- Monitor message bus: Check RabbitMQ management console for `vault.operations` topic

## 🎉 Success Criteria

✅ ConfigMap `korevault-configmap` exists with vault data  
✅ KoreVault pods running and healthy  
✅ Compliance digest script generates reports  
✅ Real-time status updates working via message bus  
✅ All services in production mode  
✅ API endpoints using `https://api.korenet.cloud`  

The ConfigMap-driven compliance digest system is now ready for production use!

# Example: Query last 60 days of transactions for vaultId KCSA-0001
const { MongoClient } = require('mongodb');
const uri = 'mongodb://localhost:27017'; // Update with your connection string

async function getRecentTransactions(vaultId) {
  const client = new MongoClient(uri);
  try {
    await client.connect();
    const db = client.db('your_database'); // Replace with your DB name
    const collection = db.collection('transactions');
    const sixtyDaysAgo = new Date(Date.now() - 60 * 24 * 60 * 60 * 1000);

    const transactions = await collection.find({
      vaultId: vaultId,
      date: { $gte: sixtyDaysAgo }
    }).toArray();

    console.log(transactions);
    return transactions;
  } finally {
    await client.close();
  }
}

getRecentTransactions('KCSA-0001');
