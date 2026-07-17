#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

NAMESPACE="${NAMESPACE:-korenet}"

kubectl get ns "$NAMESPACE" >/dev/null 2>&1

PATCHED=0
readarray -t SVCS < <(kubectl -n "$NAMESPACE" get svc -o json | jq -c '.items[]')
for svc_json in "${SVCS[@]}"; do
  name="$(jq -r '.metadata.name' <<<"$svc_json")"
  ports_len="$(jq -r '.spec.ports | length' <<<"$svc_json" 2>/dev/null || echo 0)"
  if [[ "$ports_len" -eq 0 ]]; then
    continue
  fi

  need_patch=false
  new_ports="$(jq -c '
    .spec.ports
    | map(
        if (.port==50051 or .port==50052) then
          .name = (if (.name|length==0) then "grpc" else .name end)
          | .appProtocol = "grpc"
        else
          .
        end
      )
  ' <<<"$svc_json")"

  orig_ports="$(jq -c '.spec.ports' <<<"$svc_json")"
  if [[ "$new_ports" != "$orig_ports" ]]; then
    need_patch=true
  fi

  if [[ "$need_patch" == "true" ]]; then
    kubectl -n "$NAMESPACE" patch svc "$name" --type merge -p "{\"spec\":{\"ports\":$new_ports}}"
    PATCHED=$((PATCHED+1))
  fi
done

echo "Patched $PATCHED services in namespace $NAMESPACE to set appProtocol/name for gRPC ports"
