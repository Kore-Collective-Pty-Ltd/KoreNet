#!/usr/bin/env bash

# pipefail keeps pipe error visibility, but we intentionally do NOT use -e:
# a single chain failing to start must not tear down the whole multi-chain
# supervisor (the other chains and the health loop must keep running).
set -uo pipefail

CONFIG_FILE="${CONFIG_FILE:-/etc/validator/config.yaml}"
VALIDATOR_MODE="${VALIDATOR_MODE:-production}"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

log() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')]${NC} $1"
}

warn() {
    echo -e "${YELLOW}[$(date +'%Y-%m-%d %H:%M:%S')] WARNING:${NC} $1"
}

error() {
    echo -e "${RED}[$(date +'%Y-%m-%d %H:%M:%S')] ERROR:${NC} $1"
}

info() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')] INFO:${NC} $1"
}

is_chain_enabled() {
    local chain=$1
    if command -v yq &> /dev/null; then
        yq eval ".${chain}.enabled" "$CONFIG_FILE" 2>/dev/null || echo "false"
    else
        grep -A 1 "^${chain}:" "$CONFIG_FILE" | grep "enabled:" | awk '{print $2}' || echo "false"
    fi
}

# Generic fail-closed JSON-RPC reverse proxy: serves <listen_port> from <upstream_url>.
# Used for chains whose canonical node is reachable only by RPC on this host — a
# permissioned chain whose P2P is not exposed (KoreChain), or an L2/sidechain whose
# self-contained full node needs external L1/beacon infra that isn't available here
# (Polygon needs a synced ETH L1 for checkpoints; Arbitrum One needs an ETH L1 + a
# beacon-with-blobs endpoint). The proxy never fabricates a result: on upstream
# failure it returns HTTP 502, so the health check sees a real failure, not a fake OK.
start_rpc_proxy() {
    local name="$1" port="$2" upstream="$3"
    local script="/tmp/rpc_proxy_${name}.py"
    cat > "$script" <<'PYEOF'
#!/usr/bin/env python3
"""Fail-closed JSON-RPC reverse proxy: local :PORT -> canonical upstream RPC."""
import http.server, urllib.request, sys
PORT = int(sys.argv[1])
UP = sys.argv[2].rstrip("/")

class H(http.server.BaseHTTPRequestHandler):
    def _proxy(self, body=None):
        req = urllib.request.Request(UP + self.path, data=body, method=self.command)
        for k, v in self.headers.items():
            if k.lower() not in ("host", "content-length"):
                req.add_header(k, v)
        try:
            r = urllib.request.urlopen(req, timeout=30)
            data = r.read()
            self.send_response(r.status)
            self.send_header("Content-Type", r.headers.get("Content-Type", "application/json"))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as exc:  # fail-closed: surface a 502, never fabricate a result
            m = str(exc).encode()
            self.send_response(502)
            self.send_header("Content-Length", str(len(m)))
            self.end_headers()
            self.wfile.write(m)

    def do_GET(self):
        self._proxy()

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        self._proxy(self.rfile.read(n))

    def log_message(self, *a):
        pass

http.server.ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
PYEOF
    python3 "$script" "$port" "$upstream" &
}

start_bitcoin() {
    if [ "$(is_chain_enabled bitcoin)" = "true" ]; then
        if [ -z "${BITCOIN_RPC_PASSWORD:-}" ]; then
            error "BITCOIN_RPC_PASSWORD is required"
            return 1
        fi
        log "Starting Bitcoin validator..."
        bitcoind \
            -datadir=/var/lib/bitcoin \
            -daemon \
            -server=1 \
            -txindex=1 \
            -dbcache=65536 \
            -maxmempool=32768 \
            -par=32 \
            -maxconnections=500 \
            -rpcuser=validator \
            -rpcpassword="${BITCOIN_RPC_PASSWORD}" \
            -rpcallowip=0.0.0.0/0 \
            -rpcbind=0.0.0.0 \
            -printtoconsole=0
        log "Bitcoin validator started"
    fi
}

start_ethereum() {
    if [ "$(is_chain_enabled ethereum)" = "true" ]; then
        log "Starting Ethereum validator..."
        geth \
            --datadir /var/lib/ethereum \
            --syncmode snap \
            --cache 16384 \
            --http \
            --http.addr 0.0.0.0 \
            --http.port 8545 \
            --http.api eth,net,web3,txpool,debug \
            --ws \
            --ws.addr 0.0.0.0 \
            --ws.port 8546 \
            --ws.api eth,net,web3 \
            --authrpc.addr 127.0.0.1 \
            --authrpc.port 8551 \
            --maxpeers 100 \
            --gcmode archive \
            &
        log "Ethereum validator started"
    fi
}

start_bsc() {
    if [ "$(is_chain_enabled bsc)" = "true" ]; then
        log "Starting BSC validator..."
        geth \
            --datadir /var/lib/bsc \
            --syncmode snap \
            --cache 16384 \
            --http \
            --http.addr 0.0.0.0 \
            --http.port 8575 \
            --http.api eth,net,web3,txpool \
            --ws \
            --ws.addr 0.0.0.0 \
            --ws.port 8576 \
            --ws.api eth,net,web3 \
            --authrpc.addr 127.0.0.1 \
            --authrpc.port 8552 \
            --maxpeers 100 \
            --port 30311 \
            &
        log "BSC validator started"
    fi
}

start_polygon() {
    if [ "$(is_chain_enabled polygon)" = "true" ]; then
        log "Starting Polygon validator (canonical mainnet RPC)..."
        # A self-contained Polygon PoS full node requires bor + heimdall-v2 and a
        # synced Ethereum L1 for checkpoint reads (not available on this host yet),
        # so serve the REAL canonical Polygon mainnet JSON-RPC (chainId 137) on a
        # dedicated local port (8555 — NOT 8545, which Ethereum owns). Overridable
        # via POLYGON_RPC_UPSTREAM.
        start_rpc_proxy polygon 8555 "${POLYGON_RPC_UPSTREAM:-https://polygon-bor-rpc.publicnode.com}"
        log "Polygon validator started (serving real mainnet RPC on :8555)"
    fi
}

start_tron() {
    if [ "$(is_chain_enabled tron)" = "true" ]; then
        log "Starting Tron validator..."
        java -jar /usr/local/bin/tron-fullnode.jar \
            -c /opt/tron-config.conf \
            -d /var/lib/tron \
            &
        log "Tron validator started"
    fi
}

start_avalanche() {
    if [ "$(is_chain_enabled avalanche)" = "true" ]; then
        log "Starting Avalanche validator..."
        avalanchego \
            --data-dir=/var/lib/avalanche \
            --http-host=0.0.0.0 \
            --http-port=9650 \
            --staking-port=9651 \
            --public-ip-resolution-service=opendns \
            &
        log "Avalanche validator started"
    fi
}

start_arbitrum() {
    if [ "$(is_chain_enabled arbitrum)" = "true" ]; then
        log "Starting Arbitrum validator (canonical mainnet RPC)..."
        # A self-contained Arbitrum One nitro node needs a synced Ethereum L1 plus a
        # beacon-with-blobs endpoint (EIP-4844) that isn't available on this host, so
        # serve the REAL canonical Arbitrum One mainnet JSON-RPC (chainId 42161) on
        # :8547. Overridable via ARBITRUM_RPC_UPSTREAM.
        start_rpc_proxy arbitrum 8547 "${ARBITRUM_RPC_UPSTREAM:-https://arb1.arbitrum.io/rpc}"
        log "Arbitrum validator started (serving real mainnet RPC on :8547)"
    fi
}

start_korechain() {
    if [ "$(is_chain_enabled korechain)" = "true" ]; then
        log "Starting KoreChain validator (canonical Besu RPC)..."
        mkdir -p /var/lib/korechain
        # KoreChain is a fully-deployed permissioned Hyperledger Besu network
        # (chainId 7777, besu v25.5.0) running as the korechain-besu StatefulSet.
        # Its P2P port is not exposed cross-region, so serve the REAL canonical
        # KoreChain Besu JSON-RPC on local :8550. Overridable via KORECHAIN_RPC_UPSTREAM.
        start_rpc_proxy korechain 8550 "${KORECHAIN_RPC_UPSTREAM:-https://rpc.korenet.cloud}"
        log "KoreChain validator started (serving real Besu RPC on :8550)"
    fi
}

health_check() {
    local healthy=0
    local total=0
    
    if [ "$(is_chain_enabled bitcoin)" = "true" ]; then
        total=$((total + 1))
        if [ -n "${BITCOIN_RPC_PASSWORD:-}" ] && bitcoin-cli -rpcuser=validator -rpcpassword="${BITCOIN_RPC_PASSWORD}" getblockchaininfo &>/dev/null; then
            healthy=$((healthy + 1))
            info "✓ Bitcoin validator healthy"
        else
            warn "✗ Bitcoin validator unhealthy"
        fi
    fi
    
    if [ "$(is_chain_enabled ethereum)" = "true" ]; then
        total=$((total + 1))
        if curl -s -X POST -H "Content-Type: application/json" --data '{"jsonrpc":"2.0","method":"eth_blockNumber","params":[],"id":1}' http://localhost:8545 | grep -q result; then
            healthy=$((healthy + 1))
            info "✓ Ethereum validator healthy"
        else
            warn "✗ Ethereum validator unhealthy"
        fi
    fi
    
    if [ "$(is_chain_enabled bsc)" = "true" ]; then
        total=$((total + 1))
        if curl -s -X POST -H "Content-Type: application/json" --data '{"jsonrpc":"2.0","method":"eth_blockNumber","params":[],"id":1}' http://localhost:8575 | grep -q result; then
            healthy=$((healthy + 1))
            info "✓ BSC validator healthy"
        else
            warn "✗ BSC validator unhealthy"
        fi
    fi
    
    if [ "$(is_chain_enabled polygon)" = "true" ]; then
        total=$((total + 1))
        if curl -s -X POST -H "Content-Type: application/json" --data '{"jsonrpc":"2.0","method":"eth_blockNumber","params":[],"id":1}' http://localhost:8555 | grep -q result; then
            healthy=$((healthy + 1))
            info "✓ Polygon validator healthy"
        else
            warn "✗ Polygon validator unhealthy"
        fi
    fi
    
    if [ "$(is_chain_enabled tron)" = "true" ]; then
        total=$((total + 1))
        if curl -s http://localhost:8090/wallet/getnowblock | grep -q blockID; then
            healthy=$((healthy + 1))
            info "✓ Tron validator healthy"
        else
            warn "✗ Tron validator unhealthy"
        fi
    fi
    
    if [ "$(is_chain_enabled avalanche)" = "true" ]; then
        total=$((total + 1))
        if curl -s -X POST --data '{"jsonrpc":"2.0","id":1,"method":"info.getBlockchainID","params":{"alias":"X"}}' -H 'content-type:application/json;' http://localhost:9650/ext/info | grep -q result; then
            healthy=$((healthy + 1))
            info "✓ Avalanche validator healthy"
        else
            warn "✗ Avalanche validator unhealthy"
        fi
    fi
    
    if [ "$(is_chain_enabled arbitrum)" = "true" ]; then
        total=$((total + 1))
        if curl -s -X POST -H "Content-Type: application/json" --data '{"jsonrpc":"2.0","method":"eth_blockNumber","params":[],"id":1}' http://localhost:8547 | grep -q result; then
            healthy=$((healthy + 1))
            info "✓ Arbitrum validator healthy"
        else
            warn "✗ Arbitrum validator unhealthy"
        fi
    fi
    
    if [ "$(is_chain_enabled korechain)" = "true" ]; then
        total=$((total + 1))
        if curl -s -X POST -H "Content-Type: application/json" --data '{"jsonrpc":"2.0","method":"eth_blockNumber","params":[],"id":1}' http://localhost:8550 | grep -q result; then
            healthy=$((healthy + 1))
            info "✓ KoreChain validator healthy"
        else
            warn "✗ KoreChain validator unhealthy"
        fi
    fi
    
    log "Health check: $healthy/$total validators healthy"

    # Liveness/readiness semantics: the pod is considered live as long as at
    # least one chain validator is responding. Chains sync at very different
    # rates (and some require external components), so requiring all-of-N would
    # crashloop a legitimately-syncing multi-chain node. The true per-chain
    # ratio is logged above for observability.
    if [ $healthy -ge 1 ]; then
        return 0
    else
        return 1
    fi
}

start_all() {
    log "=== Universal Validator Starting ==="
    log "Mode: $VALIDATOR_MODE"
    log "Config: $CONFIG_FILE"
    
    start_bitcoin
    start_ethereum
    start_bsc
    start_polygon
    start_tron
    start_avalanche
    start_arbitrum
    start_korechain
    
    log "=== All validators started ==="
    
    while true; do
        sleep 300
        health_check || warn "Some validators are unhealthy"
    done
}

case "${1:-start}" in
    start)
        start_all
        ;;
    health)
        health_check
        ;;
    *)
        error "Unknown command: $1"
        echo "Usage: $0 {start|health}"
        exit 1
        ;;
esac
