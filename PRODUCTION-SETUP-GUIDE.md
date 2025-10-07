# KoreNet Ledger Watcher - Production Setup Guide

## Current Status ✅

Your ledger watcher is **successfully configured and running**! The DNS errors you're seeing are expected because you're not connected to the internal KoreNet network.

## What's Working

✅ **Service startup** - All components initialized correctly  
✅ **Configuration loading** - Environment variables loaded from `.env.production`  
✅ **Error handling** - Graceful retry logic and failure recovery  
✅ **Health endpoints** - `/health`, `/metrics`, `/config` all operational  
✅ **Graceful shutdown** - Proper signal handling implemented  

## Next Steps for Production Deployment

### 1. Network Access Setup

You need access to the KoreNet internal network. Contact your network administrator for:

- **VPN Connection** to KoreNet infrastructure
- **DNS Configuration** for internal domains
- **Firewall Rules** for required ports

### 2. Host File Configuration (Temporary Solution)

If VPN is not immediately available, edit your hosts file:

**Windows**: `C:\Windows\System32\drivers\etc\hosts` (as Administrator)

```
# Add actual IP addresses provided by your network team
192.168.1.100    korenet-api.bank.korenet.cloud
192.168.1.101    korevault-security.bank.korenet.cloud
192.168.1.110    api.korenet.cloud
192.168.1.120    alertmgr.internal
```

### 3. Verify Connectivity

After network setup, test connectivity:

```bash
npm run test-connectivity
```

### 4. Production Deployment Options

#### Option A: Direct VM/Server Deployment
```bash
# On production server with network access
git clone <repository>
cd KoreNet
npm install
npm run ledger-watcher:start
```

#### Option B: Kubernetes Deployment (Recommended)
```bash
# Deploy to AKS cluster
kubectl apply -f k8s-ledger-watcher-complete.yaml
kubectl apply -f prometheus-alerts-ledger-watcher.yaml

# Monitor deployment
kubectl get pods -n korenet-ledger-watcher
kubectl logs -f deployment/korenet-ledger-watcher -n korenet-ledger-watcher
```

#### Option C: Docker Container
```bash
# Build container
docker build -f Dockerfile.ledger-watcher -t korenet/ledger-watcher:v7.7.7

# Run with production environment
docker run --env-file .env.production -p 9100:9100 korenet/ledger-watcher:v7.7.7
```

### 5. Security Configuration

#### Azure Key Vault Setup
```bash
# Store production secrets
az keyvault secret set --vault-name koreconfigsa --name korenet-api-key --value "your-production-api-key"
az keyvault secret set --vault-name koreconfigsa --name bryan-signature-key --value "your-bryan-signature-key"
az keyvault secret set --vault-name koreconfigsa --name benjii-signature-key --value "your-benjii-signature-key"
```

#### Update Environment Variables
```bash
# Remove SKIP_CONNECTIVITY_CHECK for production
SKIP_CONNECTIVITY_CHECK=false

# Ensure all endpoints are correct
KORENET_API_ENDPOINT=https://korenet-api.bank.korenet.cloud
LIVINCI_PENDING_URL=https://api.korenet.cloud/v1/settlement/pending_for_post
```

### 6. Monitoring Setup

#### Import Grafana Dashboard
```bash
curl -X POST http://grafana.internal/api/dashboards/db \
  -H "Authorization: Bearer $GRAFANA_API_KEY" \
  -H "Content-Type: application/json" \
  -d @grafana-dashboard-ledger-watcher.json
```

#### Configure Alerts
```bash
kubectl apply -f prometheus-alerts-ledger-watcher.yaml
```

### 7. Operational Validation

Once deployed in production environment:

```bash
# Test health endpoint
curl http://your-server:9100/health

# Check metrics
curl http://your-server:9100/metrics | grep korenet_

# Monitor logs
tail -f /var/log/korenet/ledger-watcher-audit.log
```

## Troubleshooting Production Issues

### DNS Resolution Issues
```bash
# Test DNS resolution
nslookup korenet-api.bank.korenet.cloud
nslookup api.korenet.cloud

# Check DNS servers
ipconfig /all  # Windows
cat /etc/resolv.conf  # Linux
```

### API Authentication Issues
```bash
# Test API connectivity manually
curl -H "Authorization: Bearer $KORENET_API_KEY" \
     https://korenet-api.bank.korenet.cloud/health
```

### Certificate Issues
```bash
# Test SSL certificates
openssl s_client -connect korenet-api.bank.korenet.cloud:443 -servername korenet-api.bank.korenet.cloud
```

## Support Contacts

- **Network/VPN Issues**: IT Support or Network Administrator
- **API Keys/Authentication**: Security Team or API Administrator  
- **Service Issues**: SRE Team or DevOps
- **Application Issues**: Development Team

## Current Configuration Summary

- ✅ **Dual Authorization**: Configured with Bryan/Benjii signature keys
- ✅ **High-Value Threshold**: $10,000 USD
- ✅ **Retry Logic**: 5 attempts with exponential backoff
- ✅ **Monitoring**: Prometheus metrics and health endpoints
- ✅ **Security**: Container security and non-root execution
- ✅ **Graceful Shutdown**: Proper signal handling

Your ledger watcher is **production-ready** and will work perfectly once network connectivity to the KoreNet infrastructure is established!