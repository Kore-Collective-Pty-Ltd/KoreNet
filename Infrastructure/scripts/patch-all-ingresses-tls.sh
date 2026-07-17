#!/usr/bin/env bash
# Patch every Ingress TLS block on *.korenet.cloud to wildcardcloudcert-fullchain (GoDaddy full chain).
# *.korenet.vip keeps wildcardvipcert. Idempotent.
set -euo pipefail

TARGET_CLOUD="${TLS_CLOUD_SECRET:-wildcardcloudcert-fullchain}"
TARGET_VIP="${TLS_VIP_SECRET:-wildcardvipcert}"

LEGACY_RE='^(wildcardcloudcert|wildcard-korenet-cloud-tls|korenet-wildcard-cloud-tls|korenet-api-tls|korenet-api-wildcard-tls|korenet-v13-api-tls|korenetcloud|korenetcloud-tls|korenet-cloud-wildcard|korevault-tls|treasury-tls|koretreasury-tls|cryptohost-korenet-tls|wildcardcloudcert-nfw7x|teams-korenet-cloud-tls|teams-bot-korenet-cloud-tls|koreops-korenet-cloud-tls|korechain-besu-tls|btc-rpc-korenet-cloud-tls|database-service-tls|crm-portal-tls|ncd-portal-tls|auth-dashboard-tls)$'

DRY_RUN="${DRY_RUN:-0}"
NS_FILTER="${NAMESPACE:-}"

if ! command -v kubectl >/dev/null 2>&1; then
  echo "kubectl required" >&2
  exit 1
fi
if ! kubectl cluster-info >/dev/null 2>&1; then
  echo "kubectl not connected to a cluster" >&2
  exit 1
fi

patch_ingress() {
  local ns="$1" name="$2" idx="$3" target="$4"
  local patch
  patch=$(jq -n --arg op replace --arg path "/spec/tls/${idx}/secretName" --arg val "$target" \
    '[{op: $op, path: $path, value: $val}]')
  if [[ "$DRY_RUN" == "1" ]]; then
    echo "[dry-run] patch $ns/$name tls[$idx] -> $target"
    return 0
  fi
  kubectl patch ingress "$name" -n "$ns" --type=json -p "$patch"
}

kubectl get ingress -A -o json | jq -c '
  .items[]
  | select(.spec.tls != null)
  | {ns: .metadata.namespace, name: .metadata.name, tls: .spec.tls}
' | while read -r row; do
  ns=$(echo "$row" | jq -r .ns)
  name=$(echo "$row" | jq -r .name)
  if [[ -n "$NS_FILTER" && "$ns" != "$NS_FILTER" ]]; then
    continue
  fi
  count=$(echo "$row" | jq '.tls | length')
  for ((i = 0; i < count; i++)); do
    current=$(echo "$row" | jq -r ".tls[$i].secretName // empty")
    [[ -z "$current" ]] && continue
    if [[ "$current" == "$TARGET_CLOUD" || "$current" == "$TARGET_VIP" ]]; then
      continue
    fi
    hosts=$(echo "$row" | jq -r ".tls[$i].hosts[]? // empty")
    target="$TARGET_CLOUD"
    while IFS= read -r h; do
      [[ -z "$h" ]] && continue
      if [[ "$h" == *.korenet.vip || "$h" == korenet.vip ]]; then
        target="$TARGET_VIP"
        break
      fi
    done <<< "$hosts"
    if [[ "$current" =~ $LEGACY_RE ]]; then
      patch_ingress "$ns" "$name" "$i" "$target"
      echo "[patched] $ns/$name tls[$i]: $current -> $target"
    else
      echo "[warn] $ns/$name tls[$i]: unknown secret '$current' (not in legacy list)" >&2
    fi
  done
done

echo "Done."
