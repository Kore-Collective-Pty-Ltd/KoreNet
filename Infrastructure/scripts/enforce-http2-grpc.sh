#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

NAMESPACE="${NAMESPACE:-korenet}"

kubectl get ns "$NAMESPACE" >/dev/null 2>&1

PATCHED=0
readarray -t INGS < <(kubectl -n "$NAMESPACE" get ing -o json | jq -c '.items[]')
for ing_json in "${INGS[@]}"; do
  name="$(jq -r '.metadata.name' <<<"$ing_json")"
  ann="$(jq -c '.metadata.annotations // {}' <<<"$ing_json")"

  svc_ports=()
  mapfile -t svc_ports < <(jq -r '[.spec.rules[].http.paths[].backend.service.port.number] | unique[]?' <<<"$ing_json" 2>/dev/null || true)

  want_grpc=false
  for p in "${svc_ports[@]:-}"; do
    if [[ "$p" == "50051" || "$p" == "50052" || "$p" == "443" ]]; then
      want_grpc=true
      break
    fi
  done

  new_annotations="$(jq -n '{
    "nginx.ingress.kubernetes.io/ssl-redirect":"true"
  }')"

  if [[ "$want_grpc" == "true" ]]; then
    new_annotations="$(jq -c '. + {"nginx.ingress.kubernetes.io/backend-protocol":"GRPC"}' <<<"$new_annotations")"
  else
    new_annotations="$(jq -c '. + {"nginx.ingress.kubernetes.io/proxy-http-version":"2"}' <<<"$new_annotations")"
  fi

  merged="$(jq -c --argjson a "$ann" --argjson b "$new_annotations" '$a + $b')"

  current_bp="$(jq -r -e '.["nginx.ingress.kubernetes.io/backend-protocol"] // ""' <<<"$ann" 2>/dev/null || true)"
  current_phv="$(jq -r -e '.["nginx.ingress.kubernetes.io/proxy-http-version"] // ""' <<<"$ann" 2>/dev/null || true)"
  current_ssl="$(jq -r -e '.["nginx.ingress.kubernetes.io/ssl-redirect"] // ""' <<<"$ann" 2>/dev/null || true)"

  need_patch=false
  if [[ "$want_grpc" == "true" ]]; then
    [[ "$current_bp" != "GRPC" ]] && need_patch=true
  else
    [[ "$current_phv" != "2" ]] && need_patch=true
  fi
  [[ "$current_ssl" != "true" ]] && need_patch=true

  if [[ "$need_patch" == "true" ]]; then
    kubectl -n "$NAMESPACE" patch ing "$name" --type merge -p "{\"metadata\":{\"annotations\":$merged}}"
    PATCHED=$((PATCHED+1))
  fi
done

echo "Patched $PATCHED ingress resources in namespace $NAMESPACE to enforce HTTP/2 and gRPC where applicable"
