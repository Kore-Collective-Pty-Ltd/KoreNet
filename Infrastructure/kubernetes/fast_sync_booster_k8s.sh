#!/usr/bin/env bash

set -euo pipefail
IFS=$'\n\t'

usage() {
  cat <<EOF
Usage: $0 --pod POD_NAME --namespace NAMESPACE --remote user@host --remote-data-dir /var/lib/bitcoin [--ssh-key /path/to/key] [--dry-run]
EOF
  exit 1
}

SSH_KEY=""
DRY_RUN=0
POD_DATA_DIR="/data"

# W26 credential scrub: Bitcoin RPC credentials must come from the
# environment — never inline. Fail closed when unset.
BITCOIN_RPC_USER="${BITCOIN_RPC_USERNAME:?BITCOIN_RPC_USERNAME env var is required (W26 — no hardcoded fallback)}"
BITCOIN_RPC_PASSWORD="${BITCOIN_RPC_PASSWORD:?BITCOIN_RPC_PASSWORD env var is required (W26 — no hardcoded fallback)}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --pod) POD="$2"; shift 2;;
    --namespace) NAMESPACE="$2"; shift 2;;
    --remote) REMOTE="$2"; shift 2;;
    --remote-data-dir) REMOTE_DATA_DIR="$2"; shift 2;;
    --ssh-key) SSH_KEY="$2"; shift 2;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage ;;
    *) echo "Unknown arg: $1"; usage ;;
  esac
done

[[ -n "${POD-}" ]] || usage
[[ -n "${NAMESPACE-}" ]] || usage
[[ -n "${REMOTE-}" ]] || usage
[[ -n "${REMOTE_DATA_DIR-}" ]] || usage

echo "[*] Bitcoin Core Pod: $POD"
echo "[*] Namespace: $NAMESPACE"
echo "[*] Remote: $REMOTE"
echo "[*] Remote data dir: $REMOTE_DATA_DIR"
echo "[*] Pod data dir: $POD_DATA_DIR"
echo "[*] Dry-run: $DRY_RUN"

echo "[*] Checking pod exists..."
if ! kubectl get pod -n "$NAMESPACE" "$POD" &>/dev/null; then
  echo "[!] Pod $POD not found in namespace $NAMESPACE" >&2
  exit 2
fi

echo "[*] Checking remote connectivity from local machine..."
SSH_OPTS="-o StrictHostKeyChecking=no -o Compression=yes -o ServerAliveInterval=60"
if [[ -n "$SSH_KEY" ]]; then
  SSH_CMD="ssh -i $SSH_KEY $SSH_OPTS"
else
  SSH_CMD="ssh $SSH_OPTS"
fi

if ! $SSH_CMD "$REMOTE" "echo 2>/dev/null" &>/dev/null; then
  echo "[!] Cannot SSH to $REMOTE. Provide valid credentials or check network." >&2
  exit 3
fi

echo "[*] Stopping bitcoind in pod..."
kubectl exec -n "$NAMESPACE" "$POD" -- /bin/sh -c "bitcoin-cli -rpcuser='$BITCOIN_RPC_USER' -rpcpassword='$BITCOIN_RPC_PASSWORD' stop || true" || true
sleep 10

BACKUP_TIMESTAMP=$(date +%F-%H%M%S)
echo "[*] Creating backup of existing chainstate in pod..."
kubectl exec -n "$NAMESPACE" "$POD" -- /bin/sh -c "
  mkdir -p /data/backup_$BACKUP_TIMESTAMP
  if [ -d /data/chainstate ]; then
    cp -a /data/chainstate /data/backup_$BACKUP_TIMESTAMP/ 2>/dev/null || true
  fi
  if [ -d /data/wallets ]; then
    cp -a /data/wallets /data/backup_$BACKUP_TIMESTAMP/ 2>/dev/null || true
  fi
" || echo "[!] Backup creation had issues, continuing..."

if [[ $DRY_RUN -eq 1 ]]; then
  echo "[*] DRY RUN: Would rsync chainstate and blocks from $REMOTE"
  echo "[*] Dry run complete."
  exit 0
fi

echo "[*] Ensuring rsync is available in pod..."
kubectl exec -n "$NAMESPACE" "$POD" -- /bin/sh -c "
  if ! command -v rsync &>/dev/null; then
    apt-get update -qq && apt-get install -y rsync openssh-client
  fi
" || echo "[!] Could not install rsync in pod"

if [[ -n "$SSH_KEY" ]]; then
  echo "[*] Copying SSH key to pod..."
  kubectl cp "$SSH_KEY" "$NAMESPACE/$POD:/tmp/sync_key"
  kubectl exec -n "$NAMESPACE" "$POD" -- chmod 600 /tmp/sync_key
  RSYNC_SSH_OPTS="-e 'ssh -i /tmp/sync_key $SSH_OPTS'"
else
  RSYNC_SSH_OPTS="-e 'ssh $SSH_OPTS'"
fi

echo "[*] Rsyncing chainstate from remote to pod..."
kubectl exec -n "$NAMESPACE" "$POD" -- /bin/sh -c "
  rsync -avh --progress --inplace --partial --compress \
    --exclude='*.lock' --delete \
    $RSYNC_SSH_OPTS \
    $REMOTE:$REMOTE_DATA_DIR/chainstate/ \
    $POD_DATA_DIR/chainstate/
" || echo "[!] Chainstate rsync had issues"

echo "[*] Rsyncing blocks from remote to pod (this may take time)..."
kubectl exec -n "$NAMESPACE" "$POD" -- /bin/sh -c "
  rsync -avh --progress --inplace --partial --compress \
    --exclude='*.lock' --delete \
    $RSYNC_SSH_OPTS \
    $REMOTE:$REMOTE_DATA_DIR/blocks/ \
    $POD_DATA_DIR/blocks/
" || echo "[!] Blocks rsync had issues"

echo "[*] Starting bitcoind in pod..."
kubectl exec -n "$NAMESPACE" "$POD" -- /bin/sh -c "
  bitcoind -daemon \
    -rpcuser="$BITCOIN_RPC_USER" \
    -rpcpassword="$BITCOIN_RPC_PASSWORD" \
    -rpcallowip=0.0.0.0/0 \
    -rpcbind=0.0.0.0 \
    -datadir=/data \
    -dbcache=4096 \
    -maxmempool=2048
"

sleep 15
echo "[*] Checking blockchain info after fast sync..."
kubectl exec -n "$NAMESPACE" "$POD" -- bitcoin-cli -rpcuser="$BITCOIN_RPC_USER" -rpcpassword="$BITCOIN_RPC_PASSWORD" getblockchaininfo

echo "[✅] Fast sync booster completed!"
echo "[!] Monitor verificationprogress until it reaches 1.0"
echo "[!] Backup available in pod at: /data/backup_$BACKUP_TIMESTAMP"
