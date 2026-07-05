#!/usr/bin/env bash
set -euo pipefail
IFS=$'\n\t'

NS="${NAMESPACE:-korenet}"
ACR_SERVER="${ACR:-korenetsacr.azurecr.io}"
ACR_USER="${ACR_USER:-korenetsacr}"
KEYVAULT_NAME="${KEYVAULT_NAME:-koreconfigsa}"
REQUIRED_TAG="${REQUIRED_TAG:-4.5.1}"
WAIT_MINUTES="${WAIT_MINUTES:-45}"
SLEEP_SECONDS="${SLEEP_SECONDS:-30}"

echo "== Azure login via Service Principal =="
if [[ -z "${Azure_Service_Principal:-}" ]]; then
  echo "Azure_Service_Principal env not set"
  exit 1
fi
python3 - <<'PY'
import os, json, subprocess, sys
creds=json.loads(os.environ["Azure_Service_Principal"])
subprocess.run([
  "az","login","--service-principal",
  "-u",creds["clientId"],"-p",creds["clientSecret"],
  "--tenant",creds["tenantId"]
], check=True)
if creds.get("subscriptionId"):
  subprocess.run(["az","account","set","--subscription",creds["subscriptionId"]], check=False)
print("az login OK")
PY

echo "== Fetch ACR password from Key Vault and docker login =="
ACR_PASS="$(az keyvault secret show -n "$ACR_USER" --vault-name "$KEYVAULT_NAME" --query value -o tsv)"
echo "$ACR_PASS" | docker login "$ACR_SERVER" -u "$ACR_USER" --password-stdin >/dev/null
echo "Logged into $ACR_SERVER"

echo "== Waiting for key images tag ${REQUIRED_TAG} to be available in ACR =="
deadline=$(( $(date +%s) + WAIT_MINUTES*60 ))
check_repo_tag() {
  local repo="$1" tag="$2"
  az acr repository show-tags -n "${ACR_SERVER%%.*}" --repository "$repo" -o tsv 2>/dev/null | awk -v t="$tag" '$0==t{found=1} END{exit found?0:1}'
}
needed_ok=0
while [[ $(date +%s) -lt $deadline ]]; do
  ok=1
  for r in \
    "korenet/api" \
    "korenet/korevault" \
    "korenet/stripehook" \
    "korenet/korebridge" \
    "korenet/bitcoin-service" \
    "korenet/treasury" \
    "korenet/charts" \
    "korenet/docs" \
    "korenet/card" \
    "korenet/morrison" \
    "korenet/kraken" \
    "korenet/binance" \
    "korenet/okx" \
    "korenet/coinbase" \
    "korenet/ovex" \
    "korenet/yellowcard" \
    "korenet/benjii" \
    ; do
    if ! check_repo_tag "$r" "$REQUIRED_TAG"; then
      ok=0
      echo "missing: $r:$REQUIRED_TAG"
    fi
  done
  if [[ $ok -eq 1 ]]; then
    needed_ok=1
    break
  fi
  sleep "$SLEEP_SECONDS"
done

if [[ $needed_ok -ne 1 ]]; then
  echo "Timed out waiting for required images at tag $REQUIRED_TAG"
  exit 1
fi
echo "All required images present."

echo "== Deploy korenet-enterprise $REQUIRED_TAG =="
TLS_PFX_PASSWORD="${TLS_PFX_PASSWORD:-}" NAMESPACE="$NS" bash "$(dirname "$0")/deploy-4.5.1.sh"

echo "== Ensure korevault SA exists =="
NAMESPACE="$NS" bash "$(dirname "$0")/fix-korevault-sa.sh" || true

echo "== Enforce TLS and HTTP/2/gRPC =="
NAMESPACE="$NS" bash "$(dirname "$0")/enforce-tls-secrets.sh" || true
NAMESPACE="$NS" bash "$(dirname "$0")/enforce-http2-grpc.sh" || true
NAMESPACE="$NS" bash "$(dirname "$0")/enforce-svc-grpc.sh" || true
NAMESPACE="$NS" bash "$(dirname "$0")/patch-deploy-http2.sh" || true

echo "== Recreate/verify BTC PVC (16TB managed-csi-premium) =="
NAMESPACE="$NS" STORAGE_CLASS="managed-csi-premium" PVC_SIZE="16384Gi" STS_NAME="bitcoin-node" bash "$(dirname "$0")/btc-recreate-pvc.sh" || true

echo "== Cleanup redundant workloads =="
NAMESPACE="$NS" KEEP_INSTANCE="korenet-enterprise" bash "$(dirname "$0")/cleanup-redundant.sh" || true

echo "== Final cluster verification =="
NAMESPACE="$NS" REQUIRED_TAG="$REQUIRED_TAG" bash "$(dirname "$0")/verify-cluster.sh" || true

echo "== Summary =="
helm -n "$NS" status korenet-enterprise || true
kubectl -n "$NS" get po -o wide | egrep -i "Pending|ImagePullBackOff|CrashLoopBackOff" || true
kubectl -n "$NS" get pvc | egrep -i "bitcoin|btc" || true
kubectl -n "$NS" get ing -o json | jq -r '.items[] | "\(.metadata.name)\t\((.spec.tls[]?.secretName)//"-")\t\(.metadata.annotations["nginx.ingress.kubernetes.io/backend-protocol"]//"-")\t\(.metadata.annotations["nginx.ingress.kubernetes.io/proxy-http-version"]//"-")"' || true
