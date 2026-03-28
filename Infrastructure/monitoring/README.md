# Bitcoin Infrastructure Monitoring System

Comprehensive monitoring solution for Bitcoin nodes, cores, and validators in KoreNet.

## Components

### 1. Bitcoin Monitor (`bitcoin-monitor.py`)
Python-based monitoring service that continuously tracks:
- Bitcoin Core node health and sync status
- Network connectivity and peer information
- Mempool status and transaction processing
- Wallet information and balances
- All Bitcoin validator services (17 validators)

**Usage:**
```bash
# Single monitoring cycle
python3 bitcoin-monitor.py

# Continuous monitoring (default: 300s interval)
python3 bitcoin-monitor.py --continuous

# Custom interval
python3 bitcoin-monitor.py --continuous 600
```

**Environment Variables:**
- `BITCOIN_RPC_USERNAME` - Bitcoin RPC username (default: bryanadmin)
- `BITCOIN_RPC_PASSWORD` - Bitcoin RPC password
- `JWT_BEARER` - JWT token for validator API access

### 2. Health Check Script (`bitcoin-health-check.sh`)
Quick bash-based health check for immediate status verification.

**Usage:**
```bash
./bitcoin-health-check.sh
```

**Exit Codes:**
- 0: All nodes healthy
- 1: Partial health (some nodes failed)
- 2: All nodes failed

### 3. Alert System (`bitcoin-alert.sh`)
Automated alerting based on monitoring thresholds.

**Features:**
- Teams notifications via webhook
- Email alerts (configurable)
- Alert logging
- Configurable thresholds

**Usage:**
```bash
export TEAMS_WEBHOOK_URL="https://hooks.teams.com/services/YOUR/WEBHOOK/URL"
./bitcoin-alert.sh
```

**Alert Thresholds:**
- Minimum healthy nodes: 1
- Minimum healthy validators: 10
- Maximum sync behind: 100 blocks
- Minimum peer connections: 8

### 4. Web Dashboard (`bitcoin-dashboard.html`)
Real-time web dashboard displaying:
- Node health status with sync progress
- Validator status grid
- Summary statistics
- Auto-refresh every 60 seconds

**Access:**
- Local: Open `bitcoin-dashboard.html` in browser
- Production: https://bitcoin-dashboard.korenet.cloud

## Monitored Bitcoin Nodes

1. **bitcoin-core-production**
   - URL: `http://bitcoin-core.blockchain.svc.cluster.local:8332`
   - Namespace: blockchain
   - Storage: 16TB Premium SSD

2. **bitcoin-node-korenet-prod**
   - URL: `http://bitcoin-node.korenet-prod.svc.cluster.local:8332`
   - Namespace: korenet-prod
   - Storage: 16TB Premium SSD

3. **bitcoin-core-external**
   - URL: `https://bitcoin.korenet.cloud`
   - Public ingress endpoint

## Monitored Bitcoin Validators

The system monitors 17 Bitcoin validator services:
- bitcoin (main)
- bitcoin-core
- bitcoin-cash
- bitcoin-sv
- bitcoin-gold
- bitcoin-private
- bitcoin-dark
- bitcoin-white
- bitcoin-lightning
- bitcoin-segwit
- bitcoin-interest
- bitcoin-plus
- bitcoin-atom
- bitcoin-z
- bitcoin-blue
- bitcoin-green
- bitcoin-red

## Kubernetes Deployment

Deploy the monitoring system to Kubernetes:

```bash
kubectl apply -f bitcoin-monitor-deployment.yaml
```

This creates:
- `monitoring` namespace
- Bitcoin monitor deployment with continuous monitoring
- Dashboard deployment with nginx
- Ingresses for external access
- ConfigMaps and Secrets for configuration

**Endpoints:**
- Monitoring API: https://bitcoin-monitor.korenet.cloud
- Dashboard: https://bitcoin-dashboard.korenet.cloud

## Building Container Image

```bash
cd Infrastructure/monitoring
docker build -t korenetsacr.azurecr.io/korenet/bitcoin-monitor:77777.7.7 -f Dockerfile.bitcoin-monitor .
docker push korenetsacr.azurecr.io/korenet/bitcoin-monitor:77777.7.7
```

## Monitoring Reports

Reports are saved to `reports/` directory:
- `bitcoin_monitoring_YYYYMMDD_HHMMSS.json` - Timestamped reports
- `bitcoin_monitoring_latest.json` - Latest report (used by dashboard)

**Report Structure:**
```json
{
  "timestamp": "2025-10-19T12:00:00Z",
  "nodes": {
    "node-name": {
      "status": "healthy|warning|critical",
      "blockchain": {
        "blocks": 850000,
        "headers": 850000,
        "verification_progress": 99.99,
        "size_on_disk": 550.5
      },
      "network": {
        "connections": 125,
        "version": 230000
      },
      "issues": []
    }
  },
  "validators": {
    "validators": {
      "bitcoin": {"status": "healthy"},
      "bitcoin-core": {"status": "healthy"}
    }
  },
  "summary": {
    "nodes_total": 3,
    "nodes_healthy": 3,
    "validators_total": 17,
    "validators_healthy": 17
  }
}
```

## Automation

### Cron Setup
Add to crontab for automated monitoring:

```bash
# Run monitoring every 5 minutes
*/5 * * * * cd /home/ubuntu/repos/KoreNet/Infrastructure/monitoring && python3 bitcoin-monitor.py >> /var/log/bitcoin-monitor.log 2>&1

# Run health check every hour
0 * * * * /home/ubuntu/repos/KoreNet/Infrastructure/monitoring/bitcoin-health-check.sh >> /var/log/bitcoin-health.log 2>&1

# Run alert check every 10 minutes
*/10 * * * * /home/ubuntu/repos/KoreNet/Infrastructure/monitoring/bitcoin-alert.sh >> /var/log/bitcoin-alerts.log 2>&1
```

### Kubernetes CronJob
Deploy as CronJob for scheduled monitoring:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: bitcoin-monitor-cron
  namespace: monitoring
spec:
  schedule: "*/5 * * * *"
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: bitcoin-monitor
            image: korenetsacr.azurecr.io/korenet/bitcoin-monitor:77777.7.7
            command: ["python3", "/app/bitcoin-monitor.py"]
          restartPolicy: OnFailure
```

## Troubleshooting

### Node Connection Issues
```bash
# Test RPC connectivity
curl -u bryanadmin:PASSWORD \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"1.0","id":"test","method":"getblockchaininfo","params":[]}' \
  http://bitcoin-core.blockchain.svc.cluster.local:8332
```

### Check Pod Logs
```bash
kubectl logs -n monitoring deployment/bitcoin-monitor -f
```

### Verify Node Deployment
```bash
kubectl get pods -n blockchain
kubectl get pods -n korenet-prod
kubectl describe pod bitcoin-core-0 -n blockchain
```

### Check Storage
```bash
kubectl get pvc -n blockchain
kubectl get pvc -n korenet-prod
```

## Metrics and Alerts

### Key Metrics Tracked
- Block height and sync progress
- Peer connection count
- Mempool size and transaction count
- Disk usage
- Network version
- Wallet balance and transaction count

### Alert Conditions
- Node unreachable
- Sync behind by >100 blocks
- Low peer count (<8 connections)
- Initial block download in progress
- Large mempool (>50,000 transactions)
- Critical validator failures

## Integration

### Prometheus Metrics
The monitoring system can export metrics for Prometheus:

```python
# Add to bitcoin-monitor.py
from prometheus_client import start_http_server, Gauge

bitcoin_blocks = Gauge('bitcoin_blocks', 'Current block height', ['node'])
bitcoin_connections = Gauge('bitcoin_connections', 'Peer connections', ['node'])
```

### Grafana Dashboard
Import the monitoring data into Grafana for visualization:
- Node sync progress over time
- Peer connection trends
- Mempool size graphs
- Validator health matrix

## Security

- RPC credentials stored in Kubernetes secrets
- JWT tokens for API authentication
- TLS encryption for external endpoints
- Network policies for pod-to-pod communication

## Support

For issues or questions:
- Email: bryan@korechain.cloud
- Dashboard: https://bitcoin-dashboard.korenet.cloud
- Logs: `/var/log/bitcoin-*.log`
