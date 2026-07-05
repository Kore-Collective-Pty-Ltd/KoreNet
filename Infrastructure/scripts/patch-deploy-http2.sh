#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

NAMESPACE="${NAMESPACE:-korenet}"

kubectl get ns "$NAMESPACE" >/dev/null 2>&1

PATCHED=0
readarray -t DEPLOYS < <(kubectl -n "$NAMESPACE" get deploy -o json | jq -c '.items[]')
for dep_json in "${DEPLOYS[@]}"; do
  name="$(jq -r '.metadata.name' <<<"$dep_json")"
  containers_len="$(jq -r '.spec.template.spec.containers | length' <<<"$dep_json")"
  if [[ "$containers_len" -eq 0 ]]; then
    continue
  fi

  need_patch=false
  patched_json="$dep_json"

  for idx in $(seq 0 $((containers_len-1))); do
    env_path=".spec.template.spec.containers[$idx].env"
    has_env="$(jq -r "$env_path | type" <<<"$patched_json" 2>/dev/null || echo "null")"
    if [[ "$has_env" == "null" ]]; then
      patched_json="$(jq "$env_path = []" <<<"$patched_json")"
    fi

    has_kestrel_proto="$(jq -r "$env_path[]? | select(.name==\"ASPNETCORE_Kestrel__Endpoints__Grpc__Protocols\") | .value" <<<"$patched_json" 2>/dev/null || true)"
    has_http2_flag="$(jq -r "$env_path[]? | select(.name==\"DOTNET_SYSTEM_NET_HTTP_SOCKETSHTTPHANDLER_HTTP2SUPPORT\") | .value" <<<"$patched_json" 2>/dev/null || true)"
    has_urls="$(jq -r "$env_path[]? | select(.name==\"ASPNETCORE_URLS\") | .value" <<<"$patched_json" 2>/dev/null || true)"

    if [[ "$has_kestrel_proto" != "Http2" || "$has_http2_flag" != "true" || -z "$has_urls" ]]; then
      need_patch=true
      patched_json="$(
        jq "$env_path += [
            {\"name\":\"ASPNETCORE_URLS\",\"value\":\"http://0.0.0.0:80;https://0.0.0.0:443\"},
            {\"name\":\"ASPNETCORE_Kestrel__Endpoints__Grpc__Url\",\"value\":\"https://0.0.0.0:443\"},
            {\"name\":\"ASPNETCORE_Kestrel__Endpoints__Grpc__Protocols\",\"value\":\"Http2\"},
            {\"name\":\"ASPNETCORE_Kestrel__Endpoints__Http__Url\",\"value\":\"http://0.0.0.0:80\"},
            {\"name\":\"DOTNET_SYSTEM_NET_HTTP_SOCKETSHTTPHANDLER_HTTP2SUPPORT\",\"value\":\"true\"}
          ]" <<<"$patched_json"
      )"
    fi
  done

  if [[ "$need_patch" == "true" ]]; then
    patch="$(jq '{spec:{template:{spec:{containers: .spec.template.spec.containers | map({name:.name, env:(.env // [])})}}}}' <<<"$patched_json")"
    kubectl -n "$NAMESPACE" patch deploy "$name" --type merge -p "$patch"
    PATCHED=$((PATCHED+1))
  fi
done

echo "Patched $PATCHED deployments in namespace $NAMESPACE to enforce HTTP/2-ready Kestrel environment"
