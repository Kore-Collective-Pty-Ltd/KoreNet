#!/bin/bash

set -euo pipefail

BTC_BINARY="${BTC_BINARY:-bitcoind}"
BTC_DATA="${BTC_DATA:-$HOME/.bitcoin}"
BTC_SNAPSHOT="${BTC_SNAPSHOT:-https://example.com/bitcoin-snapshot.tar.gz}"
BTC_MAX_PEERS="${BTC_MAX_PEERS:-8}"

ETH_BINARY="${ETH_BINARY:-geth}"
ETH_DATA="${ETH_DATA:-$HOME/.ethereum}"
ETH_NETWORK_ID="${ETH_NETWORK_ID:-1}"
ETH_PUBLIC_PEERS=(
    "enode://d860a01f9722d78051619d1e2351aba3f43f943f6f00718d1b9baa4101932a1f5011f16bb2b1bb35db20d6fe28fa0bf09636d26a87d31de9ec6203eeedb1f666@18.138.108.67:30303"
    "enode://22a8232c3abc76a16ae9d6c3b164f98775fe226f0917b0ca871128a74a8e9630b458460865bab457221f1d448dd9791d24c4e5d88786180ac185df813a68d4de@3.209.45.79:30303"
    "enode://ca6de62fce278f96aea6ec5a2daadb877e51651247cb96ee310a318def462913b653963c155a0ef6c7d50048bba6e6cea881130857413d9f50a621546b590758@34.255.23.113:30303"
)

BSC_BINARY="${BSC_BINARY:-geth}"
BSC_DATA="${BSC_DATA:-$HOME/.bsc}"
BSC_NETWORK_ID="${BSC_NETWORK_ID:-56}"

POLYGON_BOR_BINARY="${POLYGON_BOR_BINARY:-bor}"
POLYGON_DATA="${POLYGON_DATA:-$HOME/.polygon}"

TRON_JAR="${TRON_JAR:-/usr/local/bin/tron-fullnode.jar}"
TRON_DATA="${TRON_DATA:-$HOME/.tron}"

AVALANCHE_BINARY="${AVALANCHE_BINARY:-avalanchego}"
AVALANCHE_DATA="${AVALANCHE_DATA:-$HOME/.avalanche}"

ARBITRUM_BINARY="${ARBITRUM_BINARY:-nitro}"
ARBITRUM_DATA="${ARBITRUM_DATA:-$HOME/.arbitrum}"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')]${NC} $1"
}

info() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')] INFO:${NC} $1"
}

warn() {
    echo -e "${YELLOW}[$(date +'%Y-%m-%d %H:%M:%S')] WARNING:${NC} $1"
}

download_btc_snapshot() {
    if [ "$BTC_SNAPSHOT" != "https://example.com/bitcoin-snapshot.tar.gz" ]; then
        log "[BTC] Downloading snapshot from $BTC_SNAPSHOT..."
        wget -O /tmp/bitcoin_snapshot.tar.gz "$BTC_SNAPSHOT"
        log "[BTC] Extracting snapshot..."
        mkdir -p "$BTC_DATA"
        tar -xzf /tmp/bitcoin_snapshot.tar.gz -C "$BTC_DATA"
        log "[BTC] Snapshot applied."
    else
        warn "[BTC] No snapshot URL configured, skipping snapshot download"
    fi
}

start_btc_node() {
    log "[BTC] Starting Bitcoin node..."
    $BTC_BINARY \
        -datadir="$BTC_DATA" \
        -daemon \
        -server=1 \
        -txindex=1 \
        -dbcache=65536 \
        -maxmempool=32768 \
        -par=32 \
        -maxconnections=500
    sleep 10
    log "[BTC] Bitcoin node started"
}

discover_btc_peers() {
    log "[BTC] Discovering fastest public peers..."
    PEERS=$(dig +short A seed.bitcoin.sipa.be \
         seed.bitcoinstats.com \
         dnsseed.bluematt.me \
         dnsseed.bitcoin.dashjr.org \
         2>/dev/null | head -n $BTC_MAX_PEERS)

    for peer in $PEERS; do
        info "[BTC] Adding peer: $peer"
        bitcoin-cli -datadir="$BTC_DATA" addnode "$peer" add 2>/dev/null || true
    done
}

start_eth_node() {
    log "[ETH] Starting Ethereum node..."
    $ETH_BINARY \
        --datadir "$ETH_DATA" \
        --syncmode "snap" \
        --networkid $ETH_NETWORK_ID \
        --cache 16384 \
        --http \
        --http.addr 0.0.0.0 \
        --http.port 8545 \
        --http.api eth,net,web3,txpool \
        --ws \
        --ws.addr 0.0.0.0 \
        --ws.port 8546 \
        --maxpeers 100 \
        &
    sleep 10
    log "[ETH] Ethereum node started"
}

add_eth_peers() {
    log "[ETH] Adding public peers..."
    for peer in "${ETH_PUBLIC_PEERS[@]}"; do
        info "[ETH] Adding peer: $peer"
        $ETH_BINARY attach "$ETH_DATA/geth.ipc" --exec "admin.addPeer('$peer')" 2>/dev/null || true
    done
}

start_bsc_node() {
    log "[BSC] Starting BSC node..."
    $BSC_BINARY \
        --datadir "$BSC_DATA" \
        --syncmode "snap" \
        --networkid $BSC_NETWORK_ID \
        --cache 16384 \
        --http \
        --http.addr 0.0.0.0 \
        --http.port 8575 \
        --http.api eth,net,web3,txpool \
        --ws \
        --ws.addr 0.0.0.0 \
        --ws.port 8576 \
        --maxpeers 100 \
        --port 30311 \
        &
    sleep 10
    log "[BSC] BSC node started"
}

start_polygon_node() {
    log "[POLYGON] Starting Polygon node..."
    $POLYGON_BOR_BINARY server \
        --datadir "$POLYGON_DATA/bor" \
        --port 30303 \
        --http \
        --http.addr 0.0.0.0 \
        --http.port 8545 \
        --http.api eth,net,web3,txpool \
        --ws \
        --ws.addr 0.0.0.0 \
        --ws.port 8546 \
        --cache 16384 \
        &
    sleep 10
    log "[POLYGON] Polygon node started"
}

start_tron_node() {
    if [ -f "$TRON_JAR" ]; then
        log "[TRON] Starting Tron node..."
        mkdir -p "$TRON_DATA"
        java -jar "$TRON_JAR" -c "$TRON_DATA/config.conf" &
        sleep 10
        log "[TRON] Tron node started"
    else
        warn "[TRON] Tron JAR not found at $TRON_JAR, skipping"
    fi
}

start_avalanche_node() {
    if command -v $AVALANCHE_BINARY &> /dev/null; then
        log "[AVALANCHE] Starting Avalanche node..."
        $AVALANCHE_BINARY \
            --data-dir="$AVALANCHE_DATA" \
            --http-host=0.0.0.0 \
            --http-port=9650 \
            --staking-port=9651 \
            &
        sleep 10
        log "[AVALANCHE] Avalanche node started"
    else
        warn "[AVALANCHE] Avalanche binary not found, skipping"
    fi
}

start_arbitrum_node() {
    if command -v $ARBITRUM_BINARY &> /dev/null; then
        log "[ARBITRUM] Starting Arbitrum node..."
        $ARBITRUM_BINARY \
            --persistent.chain "$ARBITRUM_DATA" \
            --http.addr 0.0.0.0 \
            --http.port 8547 \
            --ws.addr 0.0.0.0 \
            --ws.port 8548 \
            --l1.url http://localhost:8545 \
            &
        sleep 10
        log "[ARBITRUM] Arbitrum node started"
    else
        warn "[ARBITRUM] Arbitrum binary not found, skipping"
    fi
}

main() {
    log "=== Multi-Chain Fast Sync Script ==="
    
    if command -v $BTC_BINARY &> /dev/null; then
        download_btc_snapshot
        start_btc_node
        discover_btc_peers
    else
        warn "Bitcoin binary not found, skipping Bitcoin"
    fi
    
    if command -v $ETH_BINARY &> /dev/null; then
        start_eth_node
        add_eth_peers
    else
        warn "Ethereum binary not found, skipping Ethereum"
    fi
    
    if command -v $BSC_BINARY &> /dev/null; then
        start_bsc_node
    else
        warn "BSC binary not found, skipping BSC"
    fi
    
    if command -v $POLYGON_BOR_BINARY &> /dev/null; then
        start_polygon_node
    else
        warn "Polygon binary not found, skipping Polygon"
    fi
    
    start_tron_node
    
    start_avalanche_node
    
    start_arbitrum_node
    
    log "=== Multi-chain nodes are now syncing! ==="
    log ""
    log "Check sync status:"
    log "  Bitcoin:   bitcoin-cli -datadir=$BTC_DATA getblockchaininfo"
    log "  Ethereum:  geth attach $ETH_DATA/geth.ipc --exec 'eth.syncing'"
    log "  BSC:       geth attach $BSC_DATA/geth.ipc --exec 'eth.syncing'"
    log "  Polygon:   curl -s -X POST -H 'Content-Type: application/json' --data '{\"jsonrpc\":\"2.0\",\"method\":\"eth_syncing\",\"params\":[],\"id\":1}' http://localhost:8545"
    log "  Tron:      curl -s http://localhost:8090/wallet/getnowblock"
    log "  Avalanche: curl -s -X POST --data '{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"info.getBlockchainID\",\"params\":{\"alias\":\"X\"}}' -H 'content-type:application/json;' http://localhost:9650/ext/info"
    log "  Arbitrum:  curl -s -X POST -H 'Content-Type: application/json' --data '{\"jsonrpc\":\"2.0\",\"method\":\"eth_syncing\",\"params\":[],\"id\":1}' http://localhost:8547"
}

main "$@"
