#!/bin/bash

BTC_BINARY="bitcoind"
BTC_DATA="$HOME/.bitcoin"
BTC_SNAPSHOT="https://example.com/bitcoin-snapshot.tar.gz"  # Replace with trusted snapshot
BTC_MAX_PEERS=8

ETH_BINARY="geth"
ETH_DATA="$HOME/.ethereum"
ETH_NETWORK_ID="1"  # Mainnet
ETH_PUBLIC_PEERS=(
    "enode://d1e5a3c6b6d9d6e2a7e3f5c9e6b7e5c9d6e5c9e6d5e6c9e6d5e6c9e6d5e6c9@54.174.123.45:30303"
    "enode://d2e5a3c6b6d9d6e2a7e3f5c9e6b7e5c9d6e5c9e6d5e6c9e6d5e6c9e6d5e6c9@54.175.123.45:30303"
    "enode://d3e5a3c6b6d9d6e2a7e3f5c9e6b7e5c9d6e5c9e6d5e6c9e6d5e6c9e6d5e6c9@54.176.123.45:30303"
)

download_btc_snapshot() {
    echo "[BTC] Downloading snapshot..."
    wget -O /tmp/bitcoin_snapshot.tar.gz "$BTC_SNAPSHOT"
    echo "[BTC] Extracting snapshot..."
    mkdir -p "$BTC_DATA"
    tar -xzf /tmp/bitcoin_snapshot.tar.gz -C "$BTC_DATA"
    echo "[BTC] Snapshot applied."
}

start_btc_node() {
    echo "[BTC] Starting Bitcoin node..."
    $BTC_BINARY -datadir="$BTC_DATA" -daemon
    sleep 10
}

discover_btc_peers() {
    echo "[BTC] Discovering fastest public peers..."
    PEERS=$(dig +short A seed.bitcoin.sipa.be \
         seed.bitcoinstats.com \
         dnsseed.bluematt.me \
         dnsseed.bitcoin.dashjr.org \
         | head -n $BTC_MAX_PEERS)

    for peer in $PEERS; do
        echo "[BTC] Adding peer: $peer"
        $BTC_BINARY -datadir="$BTC_DATA" addnode "$peer" add
    done
}

start_eth_node() {
    echo "[ETH] Starting Ethereum node..."
    $ETH_BINARY --datadir "$ETH_DATA" --syncmode "fast" --networkid $ETH_NETWORK_ID --cache 2048 &
    sleep 10
}

add_eth_peers() {
    echo "[ETH] Adding public peers..."
    for peer in "${ETH_PUBLIC_PEERS[@]}"; do
        echo "[ETH] Adding peer: $peer"
        $ETH_BINARY attach "$ETH_DATA/geth.ipc" --exec "admin.addPeer('$peer')"
    done
}

echo "=== Multi-Chain Fast Sync Script ==="

download_btc_snapshot
start_btc_node
discover_btc_peers

start_eth_node
add_eth_peers

echo "Multi-chain nodes are now syncing!"
echo "Check Bitcoin sync: bitcoin-cli -datadir=$BTC_DATA getblockchaininfo"
echo "Check Ethereum sync: geth attach $ETH_DATA/geth.ipc"
