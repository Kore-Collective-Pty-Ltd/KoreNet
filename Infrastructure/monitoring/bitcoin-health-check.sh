#!/bin/bash

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

BITCOIN_RPC_USER="${BITCOIN_RPC_USERNAME:-bryanadmin}"
BITCOIN_RPC_PASS="${BITCOIN_RPC_PASSWORD:-S!exy123!@#}"

declare -A NODES=(
    ["bitcoin-core-blockchain"]="http://bitcoin-core.blockchain.svc.cluster.local:8332"
    ["bitcoin-node-korenet-prod"]="http://bitcoin-node.korenet-prod.svc.cluster.local:8332"
    ["bitcoin-core-external"]="https://bitcoin.korenet.cloud"
)

echo "=========================================="
echo "Bitcoin Infrastructure Health Check"
echo "=========================================="
echo "Timestamp: $(date -u +"%Y-%m-%d %H:%M:%S UTC")"
echo ""

bitcoin_rpc() {
    local node_url=$1
    local method=$2
    local params=${3:-[]}
    
    curl -s -u "${BITCOIN_RPC_USER}:${BITCOIN_RPC_PASS}" \
        -H "Content-Type: application/json" \
        -d "{\"jsonrpc\":\"1.0\",\"id\":\"health-check\",\"method\":\"${method}\",\"params\":${params}}" \
        "${node_url}" 2>/dev/null
}

check_node() {
    local name=$1
    local url=$2
    
    echo "Checking: ${name}"
    echo "URL: ${url}"
    
    local response=$(bitcoin_rpc "${url}" "getblockchaininfo")
    
    if [ -z "$response" ] || echo "$response" | grep -q "error"; then
        echo -e "${RED}✗ FAILED${NC} - Cannot connect to node"
        echo ""
        return 1
    fi
    
    local blocks=$(echo "$response" | jq -r '.result.blocks // "N/A"')
    local headers=$(echo "$response" | jq -r '.result.headers // "N/A"')
    local chain=$(echo "$response" | jq -r '.result.chain // "N/A"')
    local verification=$(echo "$response" | jq -r '.result.verificationprogress // 0')
    local ibd=$(echo "$response" | jq -r '.result.initialblockdownload // true')
    
    local sync_pct=$(echo "$verification * 100" | bc -l | xargs printf "%.2f")
    
    local net_response=$(bitcoin_rpc "${url}" "getnetworkinfo")
    local connections=$(echo "$net_response" | jq -r '.result.connections // 0')
    local version=$(echo "$net_response" | jq -r '.result.version // "N/A"')
    
    local status="${GREEN}✓ HEALTHY${NC}"
    local issues=()
    
    if [ "$ibd" = "true" ]; then
        issues+=("Initial block download in progress")
        status="${YELLOW}⚠ WARNING${NC}"
    fi
    
    if [ "$blocks" != "N/A" ] && [ "$headers" != "N/A" ]; then
        local behind=$((headers - blocks))
        if [ $behind -gt 10 ]; then
            issues+=("Behind by ${behind} blocks")
            status="${YELLOW}⚠ WARNING${NC}"
        fi
    fi
    
    if [ "$connections" -lt 8 ]; then
        issues+=("Low peer count: ${connections}")
        status="${YELLOW}⚠ WARNING${NC}"
    fi
    
    echo -e "Status: ${status}"
    echo "Chain: ${chain}"
    echo "Version: ${version}"
    echo "Blocks: ${blocks}"
    echo "Headers: ${headers}"
    echo "Sync Progress: ${sync_pct}%"
    echo "Connections: ${connections}"
    
    if [ ${#issues[@]} -gt 0 ]; then
        echo "Issues:"
        for issue in "${issues[@]}"; do
            echo "  - ${issue}"
        done
    fi
    
    echo ""
    return 0
}

total_nodes=${#NODES[@]}
healthy_nodes=0

for node_name in "${!NODES[@]}"; do
    if check_node "$node_name" "${NODES[$node_name]}"; then
        ((healthy_nodes++)) || true
    fi
done

echo "=========================================="
echo "Summary"
echo "=========================================="
echo "Total Nodes: ${total_nodes}"
echo "Healthy Nodes: ${healthy_nodes}"
echo "Failed Nodes: $((total_nodes - healthy_nodes))"

if [ $healthy_nodes -eq $total_nodes ]; then
    echo -e "Overall Status: ${GREEN}ALL HEALTHY${NC}"
    exit 0
elif [ $healthy_nodes -gt 0 ]; then
    echo -e "Overall Status: ${YELLOW}PARTIAL${NC}"
    exit 1
else
    echo -e "Overall Status: ${RED}ALL FAILED${NC}"
    exit 2
fi
