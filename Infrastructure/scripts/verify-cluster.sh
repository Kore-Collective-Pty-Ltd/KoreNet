#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

NS="${NAMESPACE:-korenet}"
REQ_TAG="${REQUIRED_TAG:-4.5.1}"

echo "== ctx ==" && kubectl config current-context
echo "== nodes ==" && kubectl get nodes -o wide
echo "== ing (name,bp,http2,tls,hosts) =="
kubectl -n "$NS" get ing -o json | jq -r '.items[] | "\(.metadata.name)\t\(.metadata.annotations["nginx.ingress.kubernetes.io/backend-protocol"] // "-")\t\(.metadata.annotations["nginx.ingress.kubernetes.io/proxy-http-version"] // "-")\t\((.spec.tls[]?.secretName) // "-")\t\([.spec.rules[].host] | join(","))"' || true
echo "== svc grpc ports (name,port,name,appProtocol) =="
kubectl -n "$NS" get svc -o json | jq -r '.items[] | .metadata.name as $n | (.spec.ports // [])[] | select(.port==50051 or .port==50052) | "\($n)\t\(.port)\t\(.name // "-")\t\(.appProtocol // "-")"' || true
echo "== deploy env flags (name,kestrelProto,http2flag,urls) =="
kubectl -n "$NS" get deploy -o json | jq -r '
.items[] | .metadata.name as $n |
  (.spec.template.spec.containers[]? | (.env // [])) as $e |
  [$n,
   (($e[]? | select(.name=="ASPNETCORE_Kestrel__Endpoints__Grpc__Protocols") | .value) // "-"),
   (($e[]? | select(.name=="DOTNET_SYSTEM_NET_HTTP_SOCKETSHTTPHANDLER_HTTP2SUPPORT") | .value) // "-"),
   (($e[]? | select(.name=="ASPNETCORE_URLS") | .value) // "-")
  ] | @tsv' || true
echo "== btc pvc (phase,class,capacity) =="
kubectl -n "$NS" get pvc -o json | jq -r '.items[] | select(.metadata.name|test("bitcoin|btc")) | "\(.metadata.name)\t\(.status.phase // "-")\t\(.spec.storageClassName // "-")\t\(.status.capacity.storage // "-")"' || true
echo "== storageclasses ==" && kubectl get storageclass || true
echo "== images not required tag =="
kubectl -n "$NS" get deploy -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.template.spec.containers[*].image}{"\n"}{end}' | awk -v t="$REQ_TAG" '{ok=0; for(i=2;i<=NF;i++){ if($i~t){ok=1}} if(ok==0){print $0}}' | sort -u || true
echo "== pods unhealthy =="
kubectl -n "$NS" get po | egrep -i "Pending|ImagePullBackOff|CrashLoopBackOff" || true
