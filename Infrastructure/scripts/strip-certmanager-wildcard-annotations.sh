#!/usr/bin/env bash
# Remove cert-manager annotations from ingresses using GoDaddy wildcard TLS secrets.
# cert-manager overwrites shared secret names with LE/single-host certs and breaks trust.
set -euo pipefail

WILDCARD_SECRETS='wildcardcloudcert-fullchain|wildcardcloudcert|wildcard-korenet-cloud-tls|wildcardvipcert|korenetcloud'
ANNOTATIONS=(
  cert-manager.io/cluster-issuer
  cert-manager.io/issuer
  cert-manager.io/acme-challenge-type
)

kubectl get ingress -A -o json | jq -r --arg re "$WILDCARD_SECRETS" '
  .items[]
  | select([.spec.tls[]?.secretName] | any(test($re)))
  | "\(.metadata.namespace) \(.metadata.name)"
' | while read -r ns name; do
  [[ -z "$ns" ]] && continue
  for ann in "${ANNOTATIONS[@]}"; do
    if kubectl get ingress "$name" -n "$ns" -o json | jq -e ".metadata.annotations[\"$ann\"]" >/dev/null 2>&1; then
      kubectl annotate ingress "$name" -n "$ns" "${ann}-" --overwrite
      echo "stripped $ann from $ns/$name"
    fi
  done
done
