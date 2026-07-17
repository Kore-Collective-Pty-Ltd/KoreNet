#!/usr/bin/env bash
set -euo pipefail

SP_JSON="${Azure_Service_Principal:-}"
SUBSCRIPTION="${AZURE_SUBSCRIPTION_ID:-}"
RESOURCE_GROUP="${AKS_RESOURCE_GROUP:-korenetprod}"
CLUSTER_NAME="${AKS_CLUSTER_NAME:-akskoreneet}"
NAMESPACE="${KORENET_API_NAMESPACE:-korenet}"
ISSUER_KIND="${CERT_ISSUER_KIND:-ClusterIssuer}"
ISSUER_NAME="${CERT_ISSUER_NAME:-letsencrypt-prod}"
TLS_SECRET="${KORENET_API_TLS_SECRET:-korenet-api-tls}"
HOSTNAME="${KORENET_API_HOST:-api.korenet.cloud}"

if [[ "${HOSTNAME}" == "api.korenet.cloud" ]] || [[ "${HOSTNAME}" == hooks.*.korenet.cloud ]]; then
  echo "Skipping TLS/Ingress binding for ${HOSTNAME} by policy. api.korenet.cloud and hooks.* are not served by AKS."
  exit 0
fi

if [[ -z "${SP_JSON}" ]]; then
  echo "Missing Azure_Service_Principal secret in environment"
  exit 1
fi

if ! command -v az >/dev/null 2>&1; then
  curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash
fi

python3 - "$SP_JSON" <<'PY'
import json, sys, subprocess, os, base64
raw = sys.argv[1]
def parse_sp(val: str):
    try:
        return json.loads(val)
    except Exception:
        pass
    kv = {}
    for line in val.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        kv[k.strip()] = v.strip()
    if kv:
        return {
            "clientId": kv.get("clientId") or kv.get("appId") or kv.get("AZURE_CLIENT_ID"),
            "tenantId": kv.get("tenantId") or kv.get("AZURE_TENANT_ID"),
            "clientSecret": kv.get("clientSecret") or kv.get("password") or kv.get("AZURE_CLIENT_SECRET"),
            "subscriptionId": kv.get("subscriptionId") or kv.get("AZURE_SUBSCRIPTION_ID"),
        }
    return None
data = parse_sp(raw)
if not isinstance(data, dict):
    try:
        decoded = base64.b64decode(raw).decode("utf-8", "ignore")
        data = parse_sp(decoded)
    except Exception:
        data = None
if not isinstance(data, dict):
    print("ERROR: Azure service principal not JSON, key=value, or base64-encoded JSON", file=sys.stderr); sys.exit(1)
app = data.get("clientId") or data.get("appId") or data.get("AZURE_CLIENT_ID")
tenant = data.get("tenantId") or data.get("AZURE_TENANT_ID")
secret = data.get("clientSecret") or data.get("password") or data.get("AZURE_CLIENT_SECRET")
sub = data.get("subscriptionId") or data.get("AZURE_SUBSCRIPTION_ID") or os.environ.get("AZURE_SUBSCRIPTION_ID")
if not all([app, tenant, secret, sub]):
    print("ERROR: Missing fields for Azure SP login", file=sys.stderr); sys.exit(1)
subprocess.check_call(["az","login","--service-principal","-u",app,"-p",secret,"--tenant",tenant,"--output","none"])
subprocess.check_call(["az","account","set","--subscription",sub,"--output","none"])
PY

az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER_NAME}" --overwrite-existing

mkdir -p k8s/certificates k8s/ingress

cat > "k8s/certificates/korenet-api-certificate.yaml" <<EOF
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: ${TLS_SECRET}
  namespace: ${NAMESPACE}
spec:
  secretName: ${TLS_SECRET}
  issuerRef:
    kind: ${ISSUER_KIND}
    name: ${ISSUER_NAME}
  dnsNames:
  - ${HOSTNAME}
EOF

kubectl apply -f "k8s/certificates/korenet-api-certificate.yaml"

cat > "k8s/ingress/patch_api_ingress.yaml" <<EOF
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: korenet-api
  namespace: ${NAMESPACE}
  annotations:
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    nginx.ingress.kubernetes.io/backend-protocol: "HTTPS"
    nginx.ingress.kubernetes.io/ssl-passthrough: "true"
spec:
  tls:
  - hosts:
    - ${HOSTNAME}
    secretName: ${TLS_SECRET}
EOF

if kubectl get ingress -n "${NAMESPACE}" korenet-api >/dev/null 2>&1; then
  kubectl apply -f "k8s/ingress/patch_api_ingress.yaml"
else
  echo "Ingress korenet-api not found in ${NAMESPACE}, skipping ingress patch"
fi

echo "Waiting for certificate to be Ready..."
for i in {1..40}; do
  cond=$(kubectl get certificate -n "${NAMESPACE}" "${TLS_SECRET}" -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null || true)
  if [[ "${cond}" == "True" ]]; then
    echo "Certificate ready"
    break
  fi
  sleep 5
done

echo "Done"
