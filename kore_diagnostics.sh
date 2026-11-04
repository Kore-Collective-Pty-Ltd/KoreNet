#!/usr/bin/env bash
set -euo pipefail
OUTDIR="./kore_diagnostics_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUTDIR"

# --- Edit these to match your environment BEFORE running ---
# comma-separated lists (no spaces): e.g. "node1,node2"
DOCKER_HOSTS="gpu-node-01,gpu-node-02"   # hosts reachable by ssh
# space-separated namespaces to deep-dive (describe + logs)
KUBE_NS="korenet-validators korechain-mainnet bitcoin-core bitcoin-supersonic ethereum-core korenet-bridges"
INDEXER_SERVICE="kore-indexer"           # systemd/journal service name if different
# Provide tx hashes you want checked (comma-separated):
EVM_TXS=""    # e.g. "0xabc...,0xdef..."
BTC_TXS=""    # e.g. "txid1,txid2"
SOL_TXS=""    # e.g. "solSig1,solSig2"
# RPC endpoint for EVM tx checks
EVM_RPC="http://127.0.0.1:8545"
SSH_OPTS="-o BatchMode=yes -o ConnectTimeout=5"
# pod name pattern treated as "validator-ish" for log capture
VAL_PATTERN='validator|indexer|ethereum-core|bitcoin'
# -------------------------------

echo "Output directory: $OUTDIR"

echo "=== kubectl pod status (all namespaces) ===" > "$OUTDIR/kubectl_get_pods.txt"
kubectl get pods -A -o wide >> "$OUTDIR/kubectl_get_pods.txt" 2>&1 || true

echo "=== kubectl validator pods ===" > "$OUTDIR/kubectl_validators.txt"
for ns in $KUBE_NS; do
  echo "----- namespace: $ns -----" >> "$OUTDIR/kubectl_validators.txt"
  kubectl get pods -n "$ns" -o wide --no-headers 2>/dev/null \
    | grep -iE "$VAL_PATTERN" >> "$OUTDIR/kubectl_validators.txt" || true
done

echo "=== kubectl describe: all pods in scoped namespaces ===" > "$OUTDIR/kubectl_describe.txt"
for ns in $KUBE_NS; do
  for p in $(kubectl get pods -n "$ns" -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' 2>/dev/null); do
    echo "----- $ns/$p -----" >> "$OUTDIR/kubectl_describe.txt"
    kubectl describe pod "$p" -n "$ns" >> "$OUTDIR/kubectl_describe.txt" 2>&1 || true
  done
done

echo "=== kubectl describe: unhealthy pods cluster-wide (not Running/Completed or 0/N ready) ===" >> "$OUTDIR/kubectl_describe.txt"
kubectl get pods -A --no-headers 2>/dev/null \
  | awk '$4 !~ /Running|Completed/ || $3 ~ /^0\// {print $1, $2}' \
  | head -40 \
  | while read -r ns p; do
      echo "----- $ns/$p -----" >> "$OUTDIR/kubectl_describe.txt"
      kubectl describe pod "$p" -n "$ns" >> "$OUTDIR/kubectl_describe.txt" 2>&1 || true
    done

echo "=== kubectl pod logs (validator-ish pods) last 500 lines ===" > "$OUTDIR/kubectl_validator_logs.txt"
for ns in $KUBE_NS; do
  for p in $(kubectl get pods -n "$ns" --no-headers -o custom-columns=NAME:.metadata.name 2>/dev/null | grep -iE "$VAL_PATTERN" || true); do
    echo "----- $ns/$p -----" >> "$OUTDIR/kubectl_validator_logs.txt"
    kubectl logs "$p" -n "$ns" --tail=500 --all-containers >> "$OUTDIR/kubectl_validator_logs.txt" 2>&1 || true
    restarts=$(kubectl get pod "$p" -n "$ns" -o jsonpath='{.status.containerStatuses[0].restartCount}' 2>/dev/null || echo 0)
    if [ "${restarts:-0}" -gt 0 ] 2>/dev/null; then
      echo "----- $ns/$p (previous container logs, restarts=$restarts) -----" >> "$OUTDIR/kubectl_validator_logs.txt"
      kubectl logs "$p" -n "$ns" --tail=200 --previous >> "$OUTDIR/kubectl_validator_logs.txt" 2>&1 || true
    fi
  done
done

echo "=== docker ps on docker hosts ===" > "$OUTDIR/docker_ps_all.txt"
IFS=',' read -r -a hosts <<< "$DOCKER_HOSTS"
for h in "${hosts[@]}"; do
  echo "----- $h -----" >> "$OUTDIR/docker_ps_all.txt"
  ssh $SSH_OPTS "$h" "docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}' --no-trunc" >> "$OUTDIR/docker_ps_all.txt" 2>&1 || echo "ssh to $h failed" >> "$OUTDIR/docker_ps_all.txt"
done

echo "=== docker container logs (tail 300) for containers named validator or kore-indexer ===" > "$OUTDIR/docker_logs_tail.txt"
for h in "${hosts[@]}"; do
  echo "----- $h -----" >> "$OUTDIR/docker_logs_tail.txt"
  ssh $SSH_OPTS "$h" "for c in \$(docker ps --filter 'name=validator' --filter 'name=kore-indexer' --format '{{.Names}}'); do echo \"==== \$c ==== \" ; docker logs --tail 300 \"\$c\" || true ; done" >> "$OUTDIR/docker_logs_tail.txt" 2>&1 || echo "ssh to $h failed" >> "$OUTDIR/docker_logs_tail.txt"
done

echo "=== nvidia-smi outputs ===" > "$OUTDIR/nvidia_smi.txt"
for h in "${hosts[@]}"; do
  echo "----- $h -----" >> "$OUTDIR/nvidia_smi.txt"
  ssh $SSH_OPTS "$h" "nvidia-smi --query-gpu=index,name,utilization.gpu,utilization.memory,driver_version --format=csv,noheader || nvidia-smi" >> "$OUTDIR/nvidia_smi.txt" 2>&1 || echo "ssh to $h failed or nvidia-smi not available" >> "$OUTDIR/nvidia_smi.txt"
done

echo "=== journalctl for indexer/service ===" > "$OUTDIR/journal_indexer.txt"
for h in "${hosts[@]}"; do
  echo "----- $h -----" >> "$OUTDIR/journal_indexer.txt"
  ssh $SSH_OPTS "$h" "sudo journalctl -u $INDEXER_SERVICE -n 500 --no-pager" >> "$OUTDIR/journal_indexer.txt" 2>&1 || echo "journalctl fetch failed on $h" >> "$OUTDIR/journal_indexer.txt"
done

# --- Chain tx checks (RPC endpoints assumed localhost; edit if needed) ---
echo "=== EVM tx checks ===" > "$OUTDIR/evm_tx_checks.txt"
if [ -n "$EVM_TXS" ]; then
  IFS=',' read -r -a evms <<< "$EVM_TXS"
  for tx in "${evms[@]}"; do
    echo "---- $tx ----" >> "$OUTDIR/evm_tx_checks.txt"
    curl -s -X POST -H 'Content-Type: application/json' --data "{\"jsonrpc\":\"2.0\",\"method\":\"eth_getTransactionByHash\",\"params\":[\"$tx\"],\"id\":1}" "$EVM_RPC" >> "$OUTDIR/evm_tx_checks.txt" 2>&1 || echo "rpc failed" >> "$OUTDIR/evm_tx_checks.txt"
    curl -s -X POST -H 'Content-Type: application/json' --data "{\"jsonrpc\":\"2.0\",\"method\":\"eth_getTransactionReceipt\",\"params\":[\"$tx\"],\"id\":1}" "$EVM_RPC" >> "$OUTDIR/evm_tx_checks.txt" 2>&1 || true
  done
fi

echo "=== BTC tx checks ===" > "$OUTDIR/btc_tx_checks.txt"
if [ -n "$BTC_TXS" ]; then
  IFS=',' read -r -a btcs <<< "$BTC_TXS"
  for tx in "${btcs[@]}"; do
    echo "---- $tx ----" >> "$OUTDIR/btc_tx_checks.txt"
    bitcoin-cli getrawtransaction "$tx" 1 >> "$OUTDIR/btc_tx_checks.txt" 2>&1 || echo "bitcoin-cli getrawtransaction failed or tx not found" >> "$OUTDIR/btc_tx_checks.txt"
    bitcoin-cli getmempoolentry "$tx" >> "$OUTDIR/btc_tx_checks.txt" 2>&1 || echo "mempool entry not found" >> "$OUTDIR/btc_tx_checks.txt"
  done
fi

echo "=== SOL tx checks (if solana-cli present and SOL_TXS provided) ===" > "$OUTDIR/sol_tx_checks.txt"
if [ -n "$SOL_TXS" ]; then
  IFS=',' read -r -a sols <<< "$SOL_TXS"
  for s in "${sols[@]}"; do
    echo "---- $s ----" >> "$OUTDIR/sol_tx_checks.txt"
    solana confirm "$s" --url http://127.0.0.1:8899 >> "$OUTDIR/sol_tx_checks.txt" 2>&1 || echo "solana confirm failed" >> "$OUTDIR/sol_tx_checks.txt"
  done
fi

# compress results
tar -czf "${OUTDIR}.tar.gz" "$OUTDIR"
echo "Diagnostics written to ${OUTDIR}.tar.gz and folder ${OUTDIR}."
echo "Upload or paste the contents of the files (especially: kubectl_validator_logs.txt, docker_logs_tail.txt, nvidia_smi.txt, journal_indexer.txt, evm_tx_checks.txt, btc_tx_checks.txt)."
