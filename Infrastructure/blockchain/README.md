# Universal Blockchain Validator Infrastructure

## Overview

This directory contains the production-grade universal blockchain validator infrastructure for KoreNet. The system supports fast synchronization and containerized deployment of validators across multiple blockchain networks.

## Supported Blockchains

- **Bitcoin** - Full node with supersonic fast sync
- **Ethereum** - Snap sync with enhanced cache
- **BSC (Binance Smart Chain)** - Snap sync with pruning
- **Polygon** - Bor + Heimdall with state sync
- **Tron** - Full node with batch sync
- **Avalanche** - State sync enabled
- **Arbitrum** - Full sync with L1 integration

## Components

### 1. Fast Sync Booster (`fast_sync_booster.sh`)

Production-grade script for fast-syncing Bitcoin nodes using rsync over SSH.

**Features:**
- Rsync-based chainstate and blocks transfer
- Automatic wallet backup before sync
- Dry-run mode for testing
- SSH key authentication support
- Post-sync validation

**Usage:**
```bash
sudo ./fast_sync_booster.sh \
  --remote user@FULLNODE_HOST \
  --remote-data-dir /var/lib/bitcoin \
  --local-data-dir /var/lib/bitcoin \
  --ssh-key /root/.ssh/id_rsa \
  --dry-run  # Optional: test without making changes
```

**Systemd Integration:**
```bash
# Install service and timer
sudo cp fast-sync-booster.service /etc/systemd/system/
sudo cp fast-sync-booster.timer /etc/systemd/system/

# Enable daily sync at 03:00
sudo systemctl daemon-reload
sudo systemctl enable --now fast-sync-booster.timer

# Check timer status
sudo systemctl list-timers fast-sync-booster.timer
```

### 2. Multi-Chain Fast Sync (`fast_sync_multi_chain.sh`)

Unified script for fast-syncing multiple blockchain nodes simultaneously.

**Features:**
- Parallel sync for all supported chains
- Automatic peer discovery
- Snapshot support for Bitcoin
- Public peer connections for Ethereum
- Health check commands included

**Usage:**
```bash
# Configure environment variables (optional)
export BTC_DATA="$HOME/.bitcoin"
export ETH_DATA="$HOME/.ethereum"
export BTC_SNAPSHOT="https://your-trusted-source.com/bitcoin-snapshot.tar.gz"

# Run multi-chain sync
./fast_sync_multi_chain.sh
```

**Check Sync Status:**
```bash
# Bitcoin
bitcoin-cli -datadir=$HOME/.bitcoin getblockchaininfo

# Ethereum
geth attach $HOME/.ethereum/geth.ipc --exec 'eth.syncing'

# BSC
geth attach $HOME/.bsc/geth.ipc --exec 'eth.syncing'

# Polygon
curl -s -X POST -H 'Content-Type: application/json' \
  --data '{"jsonrpc":"2.0","method":"eth_syncing","params":[],"id":1}' \
  http://localhost:8545

# Tron
curl -s http://localhost:8090/wallet/getnowblock

# Avalanche
curl -s -X POST --data '{"jsonrpc":"2.0","id":1,"method":"info.getBlockchainID","params":{"alias":"X"}}' \
  -H 'content-type:application/json;' http://localhost:9650/ext/info

# Arbitrum
curl -s -X POST -H 'Content-Type: application/json' \
  --data '{"jsonrpc":"2.0","method":"eth_syncing","params":[],"id":1}' \
  http://localhost:8547
```

### 3. Universal Validator Container

Containerized validator supporting all blockchain networks in a single deployment.

**Build:**
```bash
docker build -f Dockerfile.universal-validator \
  -t korenetsacr.azurecr.io/universal-validator:77777.7.7 .
```

**Push to Registry:**
```bash
az acr login --name korenetsacr
docker push korenetsacr.azurecr.io/universal-validator:77777.7.7
```

### 4. Kubernetes Deployment

Production-ready Kubernetes deployment with StatefulSets and persistent storage.

**Deploy:**
```bash
# Deploy to validators namespace
kubectl apply -f universal-validator-deployment.yaml

# Check status
kubectl get pods -n validators
kubectl get pvc -n validators
kubectl get svc -n validators

# View logs
kubectl logs -n validators universal-validator-0 -f

# Check health
kubectl exec -n validators universal-validator-0 -- /usr/local/bin/entrypoint.sh health
```

**Access Validators:**
```bash
# Bitcoin RPC
kubectl port-forward -n validators svc/universal-validator 8332:8332

# Ethereum RPC
kubectl port-forward -n validators svc/universal-validator 8545:8545

# Via ingress
curl https://validators.korenet.cloud
```

## Configuration

### Universal Validator Config (`universal-validator-config.yaml`)

Main configuration file for all blockchain validators.

**Key Settings:**
- `validator.mode`: Set to `production` for live operations
- `validator.chains`: List of enabled blockchains
- `validator.fast_sync.enabled`: Enable fast sync features
- `validator.supersonic.enabled`: Enable supersonic performance mode

**Supersonic Settings:**
- `cache_size`: 65536 MB (64GB) for Bitcoin
- `mempool_size`: 32768 MB (32GB)
- `parallel_threads`: 32
- `max_connections`: 500

### Per-Chain Configuration

Each blockchain has specific configuration:

**Bitcoin:**
- RPC port: 8332
- P2P port: 8333
- DB cache: 65GB
- Max mempool: 32GB
- Parallel threads: 32

**Ethereum:**
- RPC port: 8545
- WS port: 8546
- Sync mode: snap
- Cache: 16GB

**BSC:**
- RPC port: 8575
- WS port: 8576
- Sync mode: snap
- Pruning: enabled

**Polygon:**
- Bor RPC: 8545
- Heimdall RPC: 26657
- Sync mode: snap

**Tron:**
- RPC port: 8090
- gRPC port: 50051
- Batch size: 1000

**Avalanche:**
- RPC port: 9650
- HTTPS port: 9651
- State sync: enabled

**Arbitrum:**
- RPC port: 8547
- WS port: 8548
- L1 URL: http://ethereum:8545

## Storage Requirements

### Kubernetes PVC Sizes

- **Bitcoin**: 16 TiB (Premium SSD)
- **Ethereum**: 8 TiB (Premium SSD)
- **BSC**: 4 TiB (Premium SSD)
- **Polygon**: 4 TiB (Premium SSD)
- **Tron**: 2 TiB (Premium SSD)
- **Avalanche**: 2 TiB (Premium SSD)
- **Arbitrum**: 2 TiB (Premium SSD)

**Total per validator**: ~42 TiB

### Resource Requirements

**Per Validator Pod:**
- CPU: 32 cores (request), 64 cores (limit)
- Memory: 128 GiB (request), 256 GiB (limit)

**Recommended Node Pool:**
- VM Size: Standard_E64s_v5 or larger
- Nodes: 3+ for high availability
- Storage: Premium SSD with enhanced IOPS

## Security

### Best Practices

1. **SSH Keys**: Use dedicated SSH keys for fast sync operations
2. **Trusted Sources**: Only sync from verified full nodes
3. **Wallet Backups**: Always backup wallets before sync operations
4. **Network Isolation**: Use VPN or private networks for rsync
5. **Access Control**: Restrict RPC access with authentication
6. **TLS/mTLS**: Enable TLS for all RPC endpoints
7. **Firewall Rules**: Limit P2P connections to known peers

### Systemd Service Security

```ini
[Service]
Type=oneshot
User=root
# Restrict to specific remote host
ExecStart=/usr/local/bin/fast_sync_booster.sh \
  --remote validator@trusted-node.internal \
  --remote-data-dir /var/lib/bitcoin \
  --local-data-dir /var/lib/bitcoin \
  --ssh-key /root/.ssh/validator_sync_key
```

### Kubernetes Security

- ServiceAccount: `Korenet-deploy`
- Network Policies: Restrict ingress/egress
- Pod Security: Non-root user (validator)
- Secrets: Store RPC credentials in Kubernetes secrets
- TLS: Use cert-manager for automatic certificate rotation

## Monitoring

### Health Checks

**Script-based:**
```bash
# Check all validators
/usr/local/bin/entrypoint.sh health
```

**Kubernetes:**
```bash
# Liveness probe
kubectl exec -n validators universal-validator-0 -- /usr/local/bin/entrypoint.sh health

# Readiness probe
kubectl describe pod -n validators universal-validator-0 | grep -A 10 Readiness
```

### Metrics

- Block height per chain
- Sync progress percentage
- Peer connection count
- Mempool size
- Validation time
- Disk usage
- Network throughput

### Logging

**View logs:**
```bash
# Container logs
kubectl logs -n validators universal-validator-0 -f

# Specific chain logs
kubectl logs -n validators universal-validator-0 -f | grep "\[BTC\]"
kubectl logs -n validators universal-validator-0 -f | grep "\[ETH\]"
```

## Troubleshooting

### Fast Sync Issues

**Problem**: SSH connection fails
```bash
# Test connectivity
ssh -i /root/.ssh/id_rsa user@remote-host "echo 'Connection OK'"

# Check SSH key permissions
chmod 600 /root/.ssh/id_rsa
```

**Problem**: Rsync fails with permission denied
```bash
# Ensure remote user has sudo access
# Add to remote /etc/sudoers:
validator ALL=(ALL) NOPASSWD: /usr/bin/systemctl, /usr/bin/tar, /usr/bin/chown
```

**Problem**: Disk space insufficient
```bash
# Check available space
df -h /var/lib/bitcoin

# Clean up old backups
rm -rf /root/bitcoin_fast_sync_backup_*
```

### Container Build Issues

**Problem**: Build fails downloading binaries
```bash
# Check network connectivity
curl -I https://bitcoincore.org/bin/bitcoin-core-27.0/

# Use alternative mirrors
# Edit Dockerfile to use different download URLs
```

**Problem**: Out of disk space during build
```bash
# Clean Docker cache
docker system prune -a

# Check available space
df -h /var/lib/docker
```

### Kubernetes Deployment Issues

**Problem**: Pods stuck in Pending
```bash
# Check PVC status
kubectl get pvc -n validators

# Check node resources
kubectl describe nodes | grep -A 5 "Allocated resources"

# Check events
kubectl get events -n validators --sort-by='.lastTimestamp'
```

**Problem**: ImagePullBackOff
```bash
# Check image exists
az acr repository show-tags --name korenetsacr --repository universal-validator

# Verify registry credentials
kubectl get secret -n validators
```

**Problem**: CrashLoopBackOff
```bash
# Check logs
kubectl logs -n validators universal-validator-0 --previous

# Check resource limits
kubectl describe pod -n validators universal-validator-0 | grep -A 10 Limits
```

## Maintenance

### Regular Tasks

**Daily:**
- Monitor sync progress
- Check disk usage
- Review error logs

**Weekly:**
- Verify peer connections
- Check blockchain info
- Test RPC endpoints

**Monthly:**
- Update blockchain software
- Rotate SSH keys
- Review security logs
- Test backup/restore procedures

### Updates

**Update validator image:**
```bash
# Build new version
docker build -f Dockerfile.universal-validator \
  -t korenetsacr.azurecr.io/universal-validator:7.7.8 .

# Push to registry
docker push korenetsacr.azurecr.io/universal-validator:7.7.8

# Update deployment
kubectl set image statefulset/universal-validator \
  -n validators \
  validator=korenetsacr.azurecr.io/universal-validator:7.7.8

# Monitor rollout
kubectl rollout status statefulset/universal-validator -n validators
```

## Support

For issues or questions:
- Check logs: `kubectl logs -n validators universal-validator-0`
- Review events: `kubectl get events -n validators`
- Contact: bryan@korenet.cloud

## License

Proprietary - Kore Collective Pty Ltd
