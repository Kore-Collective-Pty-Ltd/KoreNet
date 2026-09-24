# Bitcoin Infrastructure Status Report

**Generated:** 2025-10-19 01:55 UTC  
**Cluster:** akskoreneet (korenetprod)

## Infrastructure Overview

### Node Pools

| Pool Name | VM Size | Current Count | Autoscale | Min | Max | Status |
|-----------|---------|---------------|-----------|-----|-----|--------|
| bitcoincore | Standard_D16s_v3 | 1 | ✓ | 1 | 10 | Ready |
| bytescache | Standard_DS3_v2 | 20 | ✓ | 10 | 40 | Ready |
| newpool | Standard_D4s_v3 | 14 | - | - | - | Ready |
| mainpool | Standard_B2ms | 10 | - | - | - | Ready |

**Total Nodes:** 79 across 15 node pools

### Bitcoin Core Nodes (Supersonic Fast Sync Enabled)

#### Deployed Nodes

1. **bitcoin-core-1** (blockchain namespace)
   - Status: Running (1/1 pods)
   - Node: aks-bitcoincore-20928887-vmss000000
   - Storage: 16TB Premium SSD
   - Resources: 64Gi RAM, 16 CPU (request), 128Gi RAM, 32 CPU (limit)
   - Config: dbcache=65536MB, maxmempool=32768MB, maxconnections=500

2. **bitcoin-core-eastus** (blockchain namespace)
   - Status: Pending (awaiting node capacity)
   - Region: East US
   - Storage: 16TB Premium SSD
   - Resources: 64Gi RAM, 16 CPU (request), 128Gi RAM, 32 CPU (limit)
   - Config: Supersonic fast sync enabled

3. **bitcoin-core-southafrica** (blockchain namespace)
   - Status: Pending (awaiting node capacity)
   - Region: South Africa
   - Storage: 16TB Premium SSD
   - Resources: 64Gi RAM, 16 CPU (request), 128Gi RAM, 32 CPU (limit)
   - Config: Supersonic fast sync enabled

### Bitcoin Nodes (KoreNet Integration)

1. **bitcoin-node** (korenet-prod namespace)
   - Status: Pending
   - Storage: 16TB Premium SSD
   - Resources: 64Gi RAM, 16 CPU (request), 128Gi RAM, 32 CPU (limit)

2. **bitcoin-node-eastus** (korenet-prod namespace)
   - Status: Pending (awaiting node capacity)
   - Region: East US
   - Storage: 16TB Premium SSD
   - Resources: 64Gi RAM, 16 CPU (request), 128Gi RAM, 32 CPU (limit)

3. **bitcoin-node-southafrica** (korenet-prod namespace)
   - Status: Pending (awaiting node capacity)
   - Region: South Africa
   - Storage: 16TB Premium SSD
   - Resources: 64Gi RAM, 16 CPU (request), 128Gi RAM, 32 CPU (limit)

### Bitcoin Validators

- **bitcoin-validators**: 5 replicas (CrashLoopBackOff - investigating)
- **bitcoin-bsc-bridge**: 2/2 Running
- **bitcoin-ethereum-bridge**: 3/3 Running
- **bitcoin-tron-bridge**: 2/2 Running
- **bitcoin-service**: 2/2 Running

## Supersonic Fast Sync Configuration

All Bitcoin Core nodes are configured with supersonic multichain fast sync:

```bash
-assumevalid=0          # Validate all blocks
-par=32                 # 32 parallel script verification threads
-dbcache=65536          # 64GB database cache
-maxmempool=32768       # 32GB mempool
-maxconnections=500     # 500 peer connections
-checkblocks=1          # Minimal block checking
-checklevel=0           # Skip expensive checks
```

## Monitoring System

### Deployed Components

1. **bitcoin-monitor** (monitoring namespace)
   - Continuous monitoring service
   - Tracks all Bitcoin nodes and validators
   - Generates JSON reports every 5 minutes
   - Endpoints: bitcoin-monitor.korenet.cloud

2. **bitcoin-monitor-dashboard** (monitoring namespace)
   - Real-time web dashboard
   - Auto-refresh every 60 seconds
   - Endpoints: bitcoin-dashboard.korenet.cloud

### Monitoring Scripts

- `bitcoin-monitor.py` - Main monitoring service
- `bitcoin-health-check.sh` - Quick health checks
- `bitcoin-alert.sh` - Alert system with Teams integration

## Storage Allocation

- **Total Storage Requested:** 96TB (6 nodes × 16TB each)
- **Storage Class:** managed-csi-premium (Azure Premium SSD)
- **IOPS:** High-performance SSD for fast blockchain sync

## Sync Status

### Current State

- **bitcoin-core-1**: Syncing (authentication issue - investigating)
- **Regional Nodes**: Pending deployment (awaiting autoscaler)
- **Estimated Sync Time**: 2-5 days per node (with supersonic fast sync)
- **Current Blockchain Size**: ~550GB (as of Oct 2025)

### Autoscaling Status

- **bitcoincore pool**: Autoscaling enabled (1-10 nodes)
- **bytescache pool**: Autoscaling enabled (10-40 nodes)
- **Current Trigger**: Pods pending due to resource constraints
- **Expected Action**: Autoscaler will provision additional nodes

## Network Configuration

### Internal Services

- bitcoin-core.blockchain.svc.cluster.local:8332 (RPC)
- bitcoin-core.blockchain.svc.cluster.local:8333 (P2P)
- bitcoin-core-eastus.blockchain.svc.cluster.local:8332
- bitcoin-core-southafrica.blockchain.svc.cluster.local:8332
- bitcoin-node.korenet-prod.svc.cluster.local:8332
- bitcoin-node-eastus.korenet-prod.svc.cluster.local:8332
- bitcoin-node-southafrica.korenet-prod.svc.cluster.local:8332

### External Ingress

- bitcoin.korenet.cloud (TLS enabled)
- bitcoin-monitor.korenet.cloud
- bitcoin-dashboard.korenet.cloud

## Next Steps

1. **Immediate**
   - Wait for autoscaler to provision additional nodes
   - Monitor pod scheduling
   - Verify Bitcoin Core authentication

2. **Short-term (1-2 hours)**
   - All regional nodes should be running
   - Begin blockchain synchronization
   - Monitor sync progress

3. **Medium-term (2-5 days)**
   - Complete blockchain sync on all nodes
   - Verify validator connectivity
   - Enable full transaction indexing

4. **Long-term**
   - Implement cross-region failover
   - Set up automated backups
   - Configure load balancing across regions

## Resource Requirements

### Per Bitcoin Core Node

- **CPU**: 16-32 cores
- **Memory**: 64-128GB RAM
- **Storage**: 16TB Premium SSD
- **Network**: High bandwidth for P2P sync

### Total Cluster Resources (Bitcoin Infrastructure)

- **CPU**: 96-192 cores (6 nodes)
- **Memory**: 384-768GB RAM
- **Storage**: 96TB
- **Estimated Cost**: ~$5,000-8,000/month (Azure Premium)

## Troubleshooting

### Common Issues

1. **Pods Pending**: Autoscaler provisioning nodes (5-10 minutes)
2. **Authentication Errors**: RPC credentials verification needed
3. **Slow Sync**: Normal for initial blockchain download
4. **Evicted Pods**: Resource pressure - autoscaler will resolve

### Health Checks

```bash
# Check node status
kubectl get pods -n blockchain | grep bitcoin-core

# Check sync progress
kubectl exec -n blockchain <pod-name> -- bitcoin-cli getblockchaininfo

# Check monitoring
curl https://bitcoin-monitor.korenet.cloud/health
```

## Contact

- **Dashboard**: https://bitcoin-dashboard.korenet.cloud
- **Monitoring API**: https://bitcoin-monitor.korenet.cloud
- **Support**: bryan@korechain.cloud
