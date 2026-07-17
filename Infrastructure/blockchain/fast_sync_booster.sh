#!/usr/bin/env bash

set -euo pipefail
IFS=$'\n\t'

usage() {
  cat <<EOF
Usage: sudo $0 --remote user@host --remote-data-dir /var/lib/bitcoin --local-data-dir /var/lib/bitcoin [--ssh-key /root/.ssh/id_rsa] [--dry-run]
EOF
  exit 1
}

SSH_KEY=""
DRY_RUN=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --remote) REMOTE="$2"; shift 2;;
    --remote-data-dir) REMOTE_DATA_DIR="$2"; shift 2;;
    --local-data-dir) LOCAL_DATA_DIR="$2"; shift 2;;
    --ssh-key) SSH_KEY="$2"; shift 2;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage ;;
    *) echo "Unknown arg: $1"; usage ;;
  esac
done

[[ -n "${REMOTE-""}" ]] || usage
[[ -n "${REMOTE_DATA_DIR-""}" ]] || usage
[[ -n "${LOCAL_DATA_DIR-""}" ]] || usage

RSYNC_OPTS="-avh --progress --inplace --partial --compress --exclude='*.lock' --delete"
SSH_OPTS="-o StrictHostKeyChecking=ask -o Compression=yes -o ServerAliveInterval=60"

if [[ -n "$SSH_KEY" ]]; then
  SSH_CMD="ssh -i $SSH_KEY $SSH_OPTS"
  RSYNC_SSH="rsync -e \"ssh -i $SSH_KEY $SSH_OPTS\" $RSYNC_OPTS"
else
  SSH_CMD="ssh $SSH_OPTS"
  RSYNC_SSH="rsync -e \"ssh $SSH_OPTS\" $RSYNC_OPTS"
fi

echo "[*] Remote: $REMOTE"
echo "[*] Remote data dir: $REMOTE_DATA_DIR"
echo "[*] Local data dir : $LOCAL_DATA_DIR"
echo "[*] Dry-run: $DRY_RUN"

if [[ $(id -u) -ne 0 ]]; then
  echo "[!] This script must be run as root (sudo)." >&2
  exit 2
fi

echo "[*] Checking remote connectivity..."
if ! $SSH_CMD "$REMOTE" "echo 2>/dev/null"; then
  echo "[!] Cannot SSH to $REMOTE. Check network/credentials." >&2
  exit 3
fi

echo "[*] Stopping local bitcoind..."
if systemctl is-active --quiet bitcoind; then
  systemctl stop bitcoind
  sleep 5
fi

if [[ $DRY_RUN -eq 1 ]]; then
  echo "[*] DRY RUN: Showing rsync plan for chainstate"
  eval "$RSYNC_SSH $REMOTE:$REMOTE_DATA_DIR/chainstate/ $LOCAL_DATA_DIR/chainstate/" --dry-run
  echo "[*] DRY RUN: Showing rsync plan for blocks"
  eval "$RSYNC_SSH $REMOTE:$REMOTE_DATA_DIR/blocks/ $LOCAL_DATA_DIR/blocks/" --dry-run
  echo "[*] Dry run complete. Exit."
  exit 0
fi

BACKUP_DIR="/root/bitcoin_fast_sync_backup_$(date +%F-%H%M%S)"
mkdir -p "$BACKUP_DIR"
echo "[*] Backing up local wallet/chainstate to $BACKUP_DIR"
if [[ -d "$LOCAL_DATA_DIR/wallets" ]]; then
  cp -a "$LOCAL_DATA_DIR/wallets" "$BACKUP_DIR/" || true
fi
if [[ -d "$LOCAL_DATA_DIR/chainstate" ]]; then
  cp -a "$LOCAL_DATA_DIR/chainstate" "$BACKUP_DIR/" || true
fi

echo "[*] Rsyncing chainstate (this syncs DB state)..."
eval "$RSYNC_SSH $REMOTE:$REMOTE_DATA_DIR/chainstate/ $LOCAL_DATA_DIR/chainstate/"

echo "[*] Rsyncing blocks (this may take time depending on size/network)..."
eval "$RSYNC_SSH $REMOTE:$REMOTE_DATA_DIR/blocks/ $LOCAL_DATA_DIR/blocks/"

echo "[*] Setting ownership to bitcoin:bitcoin for $LOCAL_DATA_DIR"
chown -R bitcoin:bitcoin "$LOCAL_DATA_DIR"

echo "[*] Starting bitcoind..."
systemctl start bitcoind || service bitcoind start || echo "[!] Could not start bitcoind automatically."

sleep 10
echo "[*] Post-start blockchaininfo:"
bitcoin-cli getblockchaininfo

echo "[✅] Fast sync booster completed. Monitor node until verificationprogress reaches near 1.0."
echo "[!] CLEANUP: If everything is OK and you've verified wallet integrity, you can remove backup: $BACKUP_DIR (store/invalidate securely)"
