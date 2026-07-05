#!/usr/bin/env bash
set -euo pipefail

RG="${RG:-korenetprod}"
CLUSTER="${CLUSTER:-akskoreneet}"

if ! command -v az >/dev/null 2>&1; then
  echo "Installing Azure CLI..."
  sudo apt-get update -y
  sudo apt-get install -y ca-certificates curl apt-transport-https lsb-release gnupg
  curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash
fi

if [[ -n "${Azure_Service_Principal:-}" ]]; then
  echo "Logging in with service principal from Azure_Service_Principal..."
  python3 - "$Azure_Service_Principal" <<'PY'
import os, sys, json, subprocess
cfg=json.loads(sys.argv[1])
subprocess.run(["az","login","--service-principal","-u",cfg["clientId"],"-p",cfg["clientSecret"],"--tenant",cfg["tenantId"]], check=True)
PY
elif [[ -n "${AZURE_CLIENT_ID:-}" && -n "${AZURE_TENANT_ID:-}" && -n "${AZURE_CLIENT_SECRET:-}" ]]; then
  echo "Logging in with AZURE_* env vars..."
  az login --service-principal -u "$AZURE_CLIENT_ID" -p "$AZURE_CLIENT_SECRET" --tenant "$AZURE_TENANT_ID"
elif [[ -n "${KORENET_USERNAME:-}" && -n "${KORENET_PASSWORD:-}" ]]; then
  echo "Logging in with provided username/password..."
  az login -u "$KORENET_USERNAME" -p "$KORENET_PASSWORD"
else
  echo "ERROR: No Azure credentials provided. Set Azure_Service_Principal or AZURE_* or KORENET_USERNAME/PASSWORD" >&2
  exit 3
fi

echo "Getting AKS credentials for $RG/$CLUSTER ..."
az aks get-credentials -g "$RG" -n "$CLUSTER" --overwrite-existing

echo "Cluster nodes:"
kubectl get nodes -o wide || true

echo "Vault-related services:"
kubectl get svc -A | grep -i -E "vault|korenet|api" || true

echo "Dumping possible vault data endpoints..."
for ns in default korenetprod sahara; do
  for svc in korenet-api korevault vault-api; do
    if kubectl -n "$ns" get svc "$svc" >/dev/null 2>&1; then
      echo "Found service $ns/$svc"
      kubectl -n "$ns" port-forward "svc/$svc" 18080:80 >/tmp/pf_${ns}_${svc}.log 2>&1 &
      PF_PID=$!
      sleep 2
      echo "Probing http://127.0.0.1:18080/api/vault/all ..."
      curl -sS "http://127.0.0.1:18080/api/vault/all" -o "/tmp/${ns}_${svc}_vault_all.json" || true
      kill $PF_PID || true
      sleep 1
      echo "Saved: /tmp/${ns}_${svc}_vault_all.json"
    fi
  done
done

echo "Done. Check /tmp/*_vault_all.json files for USD/ZAR holdings."
