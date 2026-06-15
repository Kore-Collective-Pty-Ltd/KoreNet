# Bitcoin Node Setup

## Environment Variables Required

Before starting the Bitcoin node, set the following environment variables:

```bash
export BITCOIN_RPC_USER=your_rpc_username
export BITCOIN_RPC_PASSWORD=your_secure_rpc_password
```

## Starting the Bitcoin Node

```bash
# Set environment variables
export BITCOIN_RPC_USER=bitcoin
export BITCOIN_RPC_PASSWORD=your_secure_password

# Start the Bitcoin node container
docker-compose -f Infrastructure/docker-compose.yml up -d bitcoin-node

# Test RPC connectivity
python3 test-bitcoin-sync.py

# Monitor sync progress
python3 monitor-bitcoin-sync.py
```

## Verification

The Bitcoin node will:
- Start syncing with the Bitcoin mainnet
- Accept RPC connections on port 8332
- Store blockchain data in a persistent volume
- Show sync progress in the logs

Use `docker-compose -f Infrastructure/docker-compose.yml logs bitcoin-node` to monitor sync progress.
