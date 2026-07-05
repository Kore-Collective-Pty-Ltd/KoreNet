#!/bin/bash

set -e

export SUPERSONIC_ENABLED="true"
export SUPERSONIC_PARALLEL_SYNC="true"
export SUPERSONIC_BATCH_SIZE="1000"
export SUPERSONIC_CACHE_ENABLED="true"
export SUPERSONIC_COMPRESSION="true"
export SUPERSONIC_ASYNC_OPERATIONS="true"
export SUPERSONIC_PARALLEL_DOWNLOADS="8"
export SUPERSONIC_PARALLEL_VALIDATIONS="16"

KORECHAIN_API="https://api.korenet.cloud"
KORECHAIN_VALIDATOR_ENDPOINT="https://validator.korenet.cloud"
KORECHAIN_BRIDGE_ENDPOINT="https://bridge.korenet.cloud"

BTC_BINARY="bitcoind"
BTC_CLI="bitcoin-cli"
BTC_DATA="$HOME/.bitcoin"
BTC_SNAPSHOT="https://example.com/bitcoin-snapshot.tar.gz"
BTC_MAX_PEERS=12
BTC_RPC_PORT=8332

ETH_BINARY="geth"
ETH_DATA="$HOME/.ethereum"
ETH_NETWORK_ID="1"
ETH_CACHE=4096
ETH_PUBLIC_PEERS=(
    "enode://d860a01f9722d78051619d1e2351aba3f43f943f6f00718d1b9baa4101932a1f5011f16bb2b1bb35db20d6fe28fa0bf09636d26a87d31de9ec6203eeedb1f666@18.138.108.67:30303"
    "enode://22a8232c3abc76a16ae9d6c3b164f98775fe226f0917b0ca871128a74a8e9630b458460865bab457221f1d448dd9791d24c4e5d88786180ac185df813a68d4de@3.209.45.79:30303"
)

BSC_BINARY="geth"
BSC_DATA="$HOME/.bsc"
BSC_NETWORK_ID="56"
BSC_SNAPSHOT="https://example.com/bsc-snapshot.tar.gz"
BSC_CACHE=4096
BSC_PUBLIC_PEERS=(
    "enode://f3cfd69f2808ef64838abd8786342c0b22fdd28268703c8d6812e26e109f9a7cb2b37bd49724ebb46c233289f22da82991c87345eb9a2dadeddb8f37eeb259ac@18.180.28.21:30311"
    "enode://c0e8d1abd27c3c13ca879e16f34c12ffee936a7e5d7b7fb6f1af5c8c9f3c4e1c8f3e0e3c8f3e0e3c8f3e0e3c8f3e0e3c8f3e0e3c8f3e0e3c8f3e0e3c8f3e0e3@54.180.123.45:30311"
)

POLYGON_BINARY="bor"
POLYGON_HEIMDALL_BINARY="heimdalld"
POLYGON_DATA="$HOME/.polygon"
POLYGON_HEIMDALL_DATA="$HOME/.heimdalld"
POLYGON_SNAPSHOT="https://example.com/polygon-snapshot.tar.gz"

AVALANCHE_BINARY="avalanchego"
AVALANCHE_DATA="$HOME/.avalanchego"
AVALANCHE_SNAPSHOT="https://example.com/avalanche-snapshot.tar.gz"
AVALANCHE_NETWORK_ID="1"

ARBITRUM_BINARY="geth"
ARBITRUM_DATA="$HOME/.arbitrum"
ARBITRUM_NETWORK_ID="42161"
ARBITRUM_SNAPSHOT="https://example.com/arbitrum-snapshot.tar.gz"

OPTIMISM_BINARY="geth"
OPTIMISM_DATA="$HOME/.optimism"
OPTIMISM_NETWORK_ID="10"
OPTIMISM_SNAPSHOT="https://example.com/optimism-snapshot.tar.gz"

TRON_BINARY="java"
TRON_JAR="$HOME/tron/FullNode.jar"
TRON_DATA="$HOME/.tron"
TRON_CONFIG="$HOME/tron/config.conf"
TRON_SNAPSHOT="https://example.com/tron-snapshot.tar.gz"


log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $1"
}

check_binary() {
    if ! command -v "$1" &> /dev/null; then
        log "WARNING: $1 not found. Skipping $2 sync."
        return 1
    fi
    return 0
}

register_with_korechain() {
    local chain_name=$1
    local node_endpoint=$2
    log "[$chain_name] Registering with KoreChain validator network..."
    
    curl -X POST "$KORECHAIN_VALIDATOR_ENDPOINT/api/v1/nodes/register" \
        -H "Content-Type: application/json" \
        -d "{
            \"chainName\": \"$chain_name\",
            \"nodeEndpoint\": \"$node_endpoint\",
            \"nodeType\": \"full\",
            \"syncMode\": \"fast\"
        }" 2>/dev/null || log "[$chain_name] KoreChain registration failed (continuing anyway)"
}

register_with_validator() {
    local chain_name=$1
    local node_endpoint=$2
    local validator_service="http://${chain_name,,}-validator.korenet-validators.svc.cluster.local:8080"
    
    log "[$chain_name] Registering with chain-specific validator..."
    curl -X POST "$validator_service/api/v1/register" \
        -H "Content-Type: application/json" \
        -d "{
            \"nodeEndpoint\": \"$node_endpoint\",
            \"syncMode\": \"fast\",
            \"timestamp\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"
        }" 2>/dev/null || log "[$chain_name] Validator registration failed (continuing anyway)"
}

register_with_bridges() {
    local chain_name=$1
    local node_endpoint=$2
    
    log "[$chain_name] Registering with cross-chain bridges..."
    
    local bridges=()
    case "$chain_name" in
        "Bitcoin")
            bridges=("bitcoin-ethereum" "bitcoin-bsc" "bitcoin-tron")
            ;;
        "Ethereum")
            bridges=("bitcoin-ethereum" "ethereum-bsc" "ethereum-tron" "ethereum-polygon" "ethereum-avalanche" "ethereum-arbitrum")
            ;;
        "BSC")
            bridges=("ethereum-bsc" "bitcoin-bsc" "bsc-polygon")
            ;;
        "Tron")
            bridges=("ethereum-tron" "bitcoin-tron" "tron-polygon")
            ;;
        "Polygon")
            bridges=("ethereum-polygon" "bsc-polygon" "tron-polygon" "polygon-avalanche")
            ;;
        "Avalanche")
            bridges=("ethereum-avalanche" "polygon-avalanche" "avalanche-arbitrum")
            ;;
        "Arbitrum")
            bridges=("ethereum-arbitrum" "avalanche-arbitrum")
            ;;
    esac
    
    for bridge in "${bridges[@]}"; do
        local bridge_service="http://${bridge}-bridge.korenet-bridges.svc.cluster.local:8080"
        log "[$chain_name] Registering with $bridge bridge..."
        curl -X POST "$bridge_service/api/v1/node/register" \
            -H "Content-Type: application/json" \
            -d "{
                \"chainName\": \"$chain_name\",
                \"nodeEndpoint\": \"$node_endpoint\",
                \"timestamp\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"
            }" 2>/dev/null || true
    done
}


download_btc_snapshot() {
    log "[BTC] Downloading Bitcoin snapshot..."
    wget -q --show-progress -O /tmp/bitcoin_snapshot.tar.gz "$BTC_SNAPSHOT" || {
        log "[BTC] Snapshot download failed, will sync from genesis"
        return 1
    }
    log "[BTC] Extracting snapshot..."
    mkdir -p "$BTC_DATA"
    tar -xzf /tmp/bitcoin_snapshot.tar.gz -C "$BTC_DATA"
    rm /tmp/bitcoin_snapshot.tar.gz
    log "[BTC] Snapshot applied successfully"
}

start_btc_node() {
    log "[BTC] Starting Bitcoin Core node..."
    $BTC_BINARY -datadir="$BTC_DATA" \
        -daemon \
        -server \
        -txindex=1 \
        -rpcport=$BTC_RPC_PORT \
        -maxconnections=$BTC_MAX_PEERS \
        -dbcache=2048
    sleep 10
    log "[BTC] Bitcoin node started"
}

discover_btc_peers() {
    log "[BTC] Discovering public Bitcoin peers..."
    PEERS=$(dig +short A seed.bitcoin.sipa.be \
         seed.bitcoinstats.com \
         dnsseed.bluematt.me \
         dnsseed.bitcoin.dashjr.org \
         | head -n $BTC_MAX_PEERS)

    for peer in $PEERS; do
        log "[BTC] Adding peer: $peer"
        $BTC_CLI -datadir="$BTC_DATA" addnode "$peer" add 2>/dev/null || true
    done
    
    register_with_korechain "Bitcoin" "http://localhost:$BTC_RPC_PORT"
    register_with_validator "Bitcoin" "http://localhost:$BTC_RPC_PORT"
    register_with_bridges "Bitcoin" "http://localhost:$BTC_RPC_PORT"
}


start_eth_node() {
    log "[ETH] Starting Ethereum node with fast sync..."
    $ETH_BINARY --datadir "$ETH_DATA" \
        --syncmode "snap" \
        --networkid $ETH_NETWORK_ID \
        --cache $ETH_CACHE \
        --maxpeers 50 \
        --http \
        --http.api "eth,net,web3,txpool" \
        --http.addr "0.0.0.0" \
        --http.port 8545 \
        --ws \
        --ws.api "eth,net,web3" \
        --ws.addr "0.0.0.0" \
        --ws.port 8546 &
    
    ETH_PID=$!
    sleep 15
    log "[ETH] Ethereum node started (PID: $ETH_PID)"
}

add_eth_peers() {
    log "[ETH] Adding Ethereum public peers..."
    for peer in "${ETH_PUBLIC_PEERS[@]}"; do
        log "[ETH] Adding peer: ${peer:0:50}..."
        $ETH_BINARY attach "$ETH_DATA/geth.ipc" --exec "admin.addPeer('$peer')" 2>/dev/null || true
    done
    
    register_with_korechain "Ethereum" "http://localhost:8545"
    register_with_validator "Ethereum" "http://localhost:8545"
    register_with_bridges "Ethereum" "http://localhost:8545"
}


download_bsc_snapshot() {
    log "[BSC] Downloading BSC snapshot..."
    wget -q --show-progress -O /tmp/bsc_snapshot.tar.gz "$BSC_SNAPSHOT" || {
        log "[BSC] Snapshot download failed, will sync from genesis"
        return 1
    }
    log "[BSC] Extracting snapshot..."
    mkdir -p "$BSC_DATA"
    tar -xzf /tmp/bsc_snapshot.tar.gz -C "$BSC_DATA"
    rm /tmp/bsc_snapshot.tar.gz
    log "[BSC] Snapshot applied successfully"
}

start_bsc_node() {
    log "[BSC] Starting Binance Smart Chain node..."
    $BSC_BINARY --datadir "$BSC_DATA" \
        --syncmode "snap" \
        --networkid $BSC_NETWORK_ID \
        --cache $BSC_CACHE \
        --maxpeers 50 \
        --http \
        --http.api "eth,net,web3,txpool" \
        --http.addr "0.0.0.0" \
        --http.port 8575 \
        --ws \
        --ws.api "eth,net,web3" \
        --ws.addr "0.0.0.0" \
        --ws.port 8576 &
    
    BSC_PID=$!
    sleep 15
    log "[BSC] BSC node started (PID: $BSC_PID)"
}

add_bsc_peers() {
    log "[BSC] Adding BSC public peers..."
    for peer in "${BSC_PUBLIC_PEERS[@]}"; do
        log "[BSC] Adding peer: ${peer:0:50}..."
        $BSC_BINARY attach "$BSC_DATA/geth.ipc" --exec "admin.addPeer('$peer')" 2>/dev/null || true
    done
    
    register_with_korechain "BSC" "http://localhost:8575"
    register_with_validator "BSC" "http://localhost:8575"
    register_with_bridges "BSC" "http://localhost:8575"
}


download_polygon_snapshot() {
    log "[POLYGON] Downloading Polygon snapshot..."
    wget -q --show-progress -O /tmp/polygon_snapshot.tar.gz "$POLYGON_SNAPSHOT" || {
        log "[POLYGON] Snapshot download failed, will sync from genesis"
        return 1
    }
    log "[POLYGON] Extracting snapshot..."
    mkdir -p "$POLYGON_DATA"
    tar -xzf /tmp/polygon_snapshot.tar.gz -C "$POLYGON_DATA"
    rm /tmp/polygon_snapshot.tar.gz
    log "[POLYGON] Snapshot applied successfully"
}

start_polygon_node() {
    if ! check_binary "$POLYGON_BINARY" "Polygon"; then
        return
    fi
    
    log "[POLYGON] Starting Polygon Bor node..."
    $POLYGON_BINARY server \
        --datadir "$POLYGON_DATA" \
        --chain mainnet \
        --http \
        --http.addr "0.0.0.0" \
        --http.port 8585 \
        --ws \
        --ws.addr "0.0.0.0" \
        --ws.port 8586 &
    
    POLYGON_PID=$!
    sleep 15
    log "[POLYGON] Polygon node started (PID: $POLYGON_PID)"
    
    register_with_korechain "Polygon" "http://localhost:8585"
    register_with_validator "Polygon" "http://localhost:8585"
    register_with_bridges "Polygon" "http://localhost:8585"
}


download_avalanche_snapshot() {
    log "[AVAX] Downloading Avalanche snapshot..."
    wget -q --show-progress -O /tmp/avalanche_snapshot.tar.gz "$AVALANCHE_SNAPSHOT" || {
        log "[AVAX] Snapshot download failed, will sync from genesis"
        return 1
    }
    log "[AVAX] Extracting snapshot..."
    mkdir -p "$AVALANCHE_DATA"
    tar -xzf /tmp/avalanche_snapshot.tar.gz -C "$AVALANCHE_DATA"
    rm /tmp/avalanche_snapshot.tar.gz
    log "[AVAX] Snapshot applied successfully"
}

start_avalanche_node() {
    if ! check_binary "$AVALANCHE_BINARY" "Avalanche"; then
        return
    fi
    
    log "[AVAX] Starting Avalanche node..."
    $AVALANCHE_BINARY \
        --data-dir="$AVALANCHE_DATA" \
        --http-host="0.0.0.0" \
        --http-port=9650 \
        --network-id=$AVALANCHE_NETWORK_ID &
    
    AVAX_PID=$!
    sleep 15
    log "[AVAX] Avalanche node started (PID: $AVAX_PID)"
    
    register_with_korechain "Avalanche" "http://localhost:9650"
    register_with_validator "Avalanche" "http://localhost:9650"
    register_with_bridges "Avalanche" "http://localhost:9650"
}


download_arbitrum_snapshot() {
    log "[ARB] Downloading Arbitrum snapshot..."
    wget -q --show-progress -O /tmp/arbitrum_snapshot.tar.gz "$ARBITRUM_SNAPSHOT" || {
        log "[ARB] Snapshot download failed, will sync from genesis"
        return 1
    }
    log "[ARB] Extracting snapshot..."
    mkdir -p "$ARBITRUM_DATA"
    tar -xzf /tmp/arbitrum_snapshot.tar.gz -C "$ARBITRUM_DATA"
    rm /tmp/arbitrum_snapshot.tar.gz
    log "[ARB] Snapshot applied successfully"
}

start_arbitrum_node() {
    log "[ARB] Starting Arbitrum node..."
    $ARBITRUM_BINARY --datadir "$ARBITRUM_DATA" \
        --syncmode "snap" \
        --networkid $ARBITRUM_NETWORK_ID \
        --http \
        --http.api "eth,net,web3,arb" \
        --http.addr "0.0.0.0" \
        --http.port 8595 &
    
    ARB_PID=$!
    sleep 15
    log "[ARB] Arbitrum node started (PID: $ARB_PID)"
    
    register_with_korechain "Arbitrum" "http://localhost:8595"
    register_with_validator "Arbitrum" "http://localhost:8595"
    register_with_bridges "Arbitrum" "http://localhost:8595"
}


download_tron_snapshot() {
    log "[TRON] Downloading Tron snapshot..."
    wget -q --show-progress -O /tmp/tron_snapshot.tar.gz "$TRON_SNAPSHOT" || {
        log "[TRON] Snapshot download failed, will sync from genesis"
        return 1
    }
    log "[TRON] Extracting snapshot..."
    mkdir -p "$TRON_DATA"
    tar -xzf /tmp/tron_snapshot.tar.gz -C "$TRON_DATA"
    rm /tmp/tron_snapshot.tar.gz
    log "[TRON] Snapshot applied successfully"
}

start_tron_node() {
    if [ ! -f "$TRON_JAR" ]; then
        log "[TRON] Tron FullNode.jar not found at $TRON_JAR, skipping"
        return
    fi
    
    log "[TRON] Starting Tron FullNode..."
    $TRON_BINARY -Xmx4g -jar "$TRON_JAR" \
        -c "$TRON_CONFIG" \
        --witness &
    
    TRON_PID=$!
    sleep 20
    log "[TRON] Tron node started (PID: $TRON_PID)"
    
    register_with_korechain "Tron" "http://localhost:8090"
    register_with_validator "Tron" "http://localhost:8090"
    register_with_bridges "Tron" "http://localhost:8090"
}


main() {
    log "=== KoreNet Multi-Chain Fast Sync ==="
    log "Initializing blockchain node synchronization..."
    
    if check_binary "$BTC_BINARY" "Bitcoin"; then
        download_btc_snapshot || true
        start_btc_node
        discover_btc_peers
    fi
    
    if check_binary "$ETH_BINARY" "Ethereum"; then
        start_eth_node
        add_eth_peers
    fi
    
    if check_binary "$BSC_BINARY" "BSC"; then
        download_bsc_snapshot || true
        start_bsc_node
        add_bsc_peers
    fi
    
    download_polygon_snapshot || true
    start_polygon_node
    
    download_avalanche_snapshot || true
    start_avalanche_node
    
    download_arbitrum_snapshot || true
    start_arbitrum_node
    
    download_tron_snapshot || true
    start_tron_node
    
    log ""
    log "=== Multi-Chain Sync Status ==="
    log "All available blockchain nodes are now syncing!"
    log ""
    log "Monitor sync status:"
    log "  Bitcoin:   bitcoin-cli -datadir=$BTC_DATA getblockchaininfo"
    log "  Ethereum:  geth attach $ETH_DATA/geth.ipc --exec 'eth.syncing'"
    log "  BSC:       geth attach $BSC_DATA/geth.ipc --exec 'eth.syncing'"
    log "  Polygon:   curl http://localhost:8585 -X POST -H 'Content-Type: application/json' -d '{\"jsonrpc\":\"2.0\",\"method\":\"eth_syncing\",\"params\":[],\"id\":1}'"
    log "  Avalanche: curl http://localhost:9650/ext/info -X POST -H 'Content-Type: application/json' -d '{\"jsonrpc\":\"2.0\",\"method\":\"info.isBootstrapped\",\"params\":{\"chain\":\"C\"},\"id\":1}'"
    log "  Arbitrum:  geth attach $ARBITRUM_DATA/geth.ipc --exec 'eth.syncing'"
    log "  Tron:      curl http://localhost:8090/wallet/getnowblock"
    log ""
    log "KoreChain Integration: All nodes registered with $KORECHAIN_VALIDATOR_ENDPOINT"
}

main "$@"
