#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

NAMESPACE="${NAMESPACE:-korenet}"
API_TLS_SECRET="${API_TLS_SECRET:-wildcardcloudcert-fullchain}"
VIP_TLS_SECRET="${VIP_TLS_SECRET:-korenet-vip-tls}"

kubectl get ns "$NAMESPACE" >/dev/null 2>&1

PATCH_COUNT=0
readarray -t INGS < <(kubectl -n "$NAMESPACE" get ing -o json | jq -r '.items[].metadata.name')
for ing in "${INGS[@]}"; do
  HOSTS_JSON="$(kubectl -n "$NAMESPACE" get ing "$ing" -o json | jq -c '[.spec.rules[].host] // []')" || HOSTS_JSON="[]"
  HOSTS="$(jq -r '.[]' <<<"$HOSTS_JSON" 2>/dev/null || true)"

  if [[ -z "$HOSTS" ]]; then
    continue
  fi

  TARGET_SECRET="$API_TLS_SECRET"
  while IFS= read -r host; do
    if [[ "$host" == *".korenet.vip" ]]; then
      TARGET_SECRET="$VIP_TLS_SECRET"
      break
    fi
  done <<< "$HOSTS"

  CURRENT_SECRETS="$(kubectl -n "$NAMESPACE" get ing "$ing" -o json | jq -r '[.spec.tls[].secretName] // [] | unique | join(",")')"
  if [[ -z "$CURRENT_SECRETS" || "$CURRENT_SECRETS" != "$TARGET_SECRET" ]]; then
    TLS_BLOCK="$(jq -n --arg sec "$TARGET_SECRET" --argjson hosts "$HOSTS_JSON" '[{secretName:$sec, hosts:$hosts}]')"
    kubectl -n "$NAMESPACE" patch ing "$ing" --type merge -p "{\"spec\":{\"tls\": ${TLS_BLOCK}}}"
    PATCH_COUNT=$((PATCH_COUNT+1))
  fi
done

echo "Patched $PATCH_COUNT ingress resources in namespace $NAMESPACE"
