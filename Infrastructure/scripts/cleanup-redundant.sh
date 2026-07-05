#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

NAMESPACE="${NAMESPACE:-korenet}"
KEEP_INSTANCE="${KEEP_INSTANCE:-korenet-enterprise}"

kubectl get ns "$NAMESPACE" >/dev/null 2>&1

scale_to_zero() {
  local kind="$1"
  local name="$2"
  kubectl -n "$NAMESPACE" scale "$kind/$name" --replicas=0 --timeout=120s || true
}

delete_obj() {
  local kind="$1"
  local name="$2"
  kubectl -n "$NAMESPACE" delete "$kind/$name" --ignore-not-found --wait=false
}

for kind in deploy sts ds; do
  readarray -t ITEMS < <(kubectl -n "$NAMESPACE" get "$kind" -o json | jq -r --arg keep "$KEEP_INSTANCE" '.items[] | select(.metadata.labels["app.kubernetes.io/instance"] != $keep) | .metadata.name' )
  for n in "${ITEMS[@]}"; do
    if [[ -z "$n" ]]; then continue; fi
    scale_to_zero "$kind" "$n"
  done
done

sleep 5

for kind in deploy sts ds; do
  readarray -t ITEMS < <(kubectl -n "$NAMESPACE" get "$kind" -o json | jq -r --arg keep "$KEEP_INSTANCE" '.items[] | select(.metadata.labels["app.kubernetes.io/instance"] != $keep) | .metadata.name' )
  for n in "${ITEMS[@]}"; do
    if [[ -z "$n" ]]; then continue; fi
    delete_obj "$kind" "$n"
  done
done

echo "Scaled to 0 and deleted non-$KEEP_INSTANCE workloads in $NAMESPACE"
