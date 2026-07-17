#!/bin/bash
set -e

echo "========================================="
echo "Universal Core Node - Multi-Chain Startup"
echo "Version: 7.7.7"
echo "========================================="

mkdir -p /var/log/supervisor

wait_for_port() {
    local port=$1
    local service=$2
    local max_wait=300
    local waited=0
    
    echo "Waiting for $service to start on port $port..."
    while ! nc -z localhost $port 2>/dev/null; do
        if [ $waited -ge $max_wait ]; then
            echo "ERROR: $service failed to start within ${max_wait}s"
            return 1
        fi
        sleep 5
        waited=$((waited + 5))
        echo "  Still waiting... (${waited}s/${max_wait}s)"
    done
    echo "✓ $service is running on port $port"
}

get_sync_status() {
    echo ""
    echo "========================================="
    echo "Blockchain Sync Status"
    echo "========================================="
    
    if nc -z localhost 8332 2>/dev/null; then
        echo "Bitcoin Core:"
        bitcoin-cli -rpcuser=korenet -rpcpassword=korenet_secure_rpc_password_change_in_production getblockchaininfo 2>/dev/null | jq -r '.blocks, .headers, .verificationprogress' | head -3 || echo "  Status check failed"
    fi
    
    if nc -z localhost 8545 2>/dev/null; then
        echo "Ethereum:"
        curl -s -X POST -H "Content-Type: application/json" --data '{"jsonrpc":"2.0","method":"eth_syncing","params":[],"id":1}' http://localhost:8545 2>/dev/null | jq -r '.result' || echo "  Status check failed"
    fi
    
    if nc -z localhost 8575 2>/dev/null; then
        echo "BSC:"
        curl -s -X POST -H "Content-Type: application/json" --data '{"jsonrpc":"2.0","method":"eth_syncing","params":[],"id":1}' http://localhost:8575 2>/dev/null | jq -r '.result' || echo "  Status check failed"
    fi
    
    if nc -z localhost 8576 2>/dev/null; then
        echo "Polygon:"
        curl -s -X POST -H "Content-Type: application/json" --data '{"jsonrpc":"2.0","method":"eth_syncing","params":[],"id":1}' http://localhost:8576 2>/dev/null | jq -r '.result' || echo "  Status check failed"
    fi
    
    if nc -z localhost 9650 2>/dev/null; then
        echo "Avalanche:"
        curl -s -X POST -H "Content-Type: application/json" --data '{"jsonrpc":"2.0","method":"info.isBootstrapped","params":{"chain":"X"},"id":1}' http://localhost:9650/ext/info 2>/dev/null | jq -r '.result' || echo "  Status check failed"
    fi
    
    if nc -z localhost 8547 2>/dev/null; then
        echo "Arbitrum:"
        curl -s -X POST -H "Content-Type: application/json" --data '{"jsonrpc":"2.0","method":"eth_syncing","params":[],"id":1}' http://localhost:8547 2>/dev/null | jq -r '.result' || echo "  Status check failed"
    fi
    
    if nc -z localhost 8548 2>/dev/null; then
        echo "KoreChain:"
        curl -s http://localhost:8548/health 2>/dev/null || echo "  Status check failed"
    fi
    
    echo "========================================="
}

trap 'echo "Received SIGTERM, shutting down..."; supervisorctl stop all; exit 0' SIGTERM
trap 'echo "Received SIGINT, shutting down..."; supervisorctl stop all; exit 0' SIGINT

echo ""
echo "Configuration:"
echo "  Bitcoin Supersonic: ${BITCOIN_SUPERSONIC:-true}"
echo "  Ethereum Fast Sync: ${ETHEREUM_FAST_SYNC:-true}"
echo "  BSC Fast Sync: ${BSC_FAST_SYNC:-true}"
echo "  Polygon Fast Sync: ${POLYGON_FAST_SYNC:-true}"
echo "  Avalanche Fast Sync: ${AVALANCHE_FAST_SYNC:-true}"
echo "  Arbitrum Fast Sync: ${ARBITRUM_FAST_SYNC:-true}"
echo "  Cache Size: ${CACHE_SIZE:-65536} MB"
echo "  Mempool Size: ${MEMPOOL_SIZE:-32768} MB"
echo "  Parallel Threads: ${PARALLEL_THREADS:-32}"
echo "  Max Connections: ${MAX_CONNECTIONS:-500}"
echo ""

echo "Starting supervisor..."
exec supervisord -c /etc/supervisor/conf.d/supervisord.conf &
SUPERVISOR_PID=$!

sleep 10

echo ""
echo "Checking service status..."
supervisorctl status

wait_for_port 8332 "Bitcoin Core RPC"
wait_for_port 8545 "Ethereum RPC"

get_sync_status

echo ""
echo "Universal Core Node is running. Monitoring services..."
echo "Press Ctrl+C to stop."
echo ""

while true; do
    sleep 300  # Check every 5 minutes
    
    if ! kill -0 $SUPERVISOR_PID 2>/dev/null; then
        echo "ERROR: Supervisor process died!"
        exit 1
    fi
    
    get_sync_status
done
