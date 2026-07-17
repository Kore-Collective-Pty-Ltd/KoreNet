#!/usr/bin/env bash
set -euo pipefail


EP="${KORE_ENDPOINT:-fabric.korenet.cloud:443}"
PLAINTEXT="${KORE_PLAINTEXT:-0}"

if ! command -v grpcurl >/dev/null 2>&1; then
  echo "grpcurl is required" >&2
  exit 1
fi

OPTS=()
if [ "$PLAINTEXT" = "1" ]; then
  OPTS+=("-plaintext")
fi

echo "Listing all services on ${EP} ..."
grpcurl -vv "${OPTS[@]}" "$EP" list || true

CANDIDATES=(
  "fabric.payments.v1.Payments"
  "kore.fabric.payments.v1.Payments"
  "fabric.transfer.v1.Transfer"
  "kore.fabric.transfer.v1.Transfer"
  "fabric.wire.v1.Wire"
  "kore.fabric.wire.v1.Wire"
)
for svc in "${CANDIDATES[@]}"; do
  echo "----"
  echo "Trying: $svc"
  grpcurl -vv "${OPTS[@]}" "$EP" list "$svc" || true
  for m in ExecuteUsdTransfer ExecuteWireUsd ExecuteVaultToBankUsd ExecuteUsdWire; do
    echo "Describe $svc.$m"
    grpcurl -vv "${OPTS[@]}" "$EP" describe "$svc.$m" || true
  done
done

echo "Done."
