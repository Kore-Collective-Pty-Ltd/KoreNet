#!/usr/bin/env bash
# Apply ExternalName bridge from default-namespace ingress to a Container App FQDN.
# nginx ingress requires HTTPS backend annotations when targeting *.azurecontainerapps.io.
set -euo pipefail

FQDN="${1:?Container App FQDN required (e.g. app.region.azurecontainerapps.io)}"
NAMESPACE="${NAMESPACE:-default}"
SERVICE_NAME="${SERVICE_NAME:-korenet-infrastructure-fastapi}"

BRIDGE_FILE="$(mktemp)"
cat > "${BRIDGE_FILE}" <<EOF
apiVersion: v1
kind: Service
metadata:
  name: ${SERVICE_NAME}
  namespace: ${NAMESPACE}
  labels:
    app: korenet-infrastructure-fastapi
    app.kubernetes.io/component: fastapi-gateway
    app.kubernetes.io/part-of: korenet-api
    korenet.cloud/bridge: containerapp-externalname
  annotations:
    nginx.ingress.kubernetes.io/backend-protocol: "HTTPS"
    nginx.ingress.kubernetes.io/upstream-vhost: "${FQDN}"
spec:
  type: ExternalName
  externalName: ${FQDN}
  ports:
    - name: https
      port: 443
      protocol: TCP
      targetPort: 443
EOF

kubectl delete endpoints "${SERVICE_NAME}" -n "${NAMESPACE}" --ignore-not-found
kubectl apply -f "${BRIDGE_FILE}"
rm -f "${BRIDGE_FILE}"

echo "ExternalName bridge applied: ${SERVICE_NAME}.${NAMESPACE} -> ${FQDN}:443"

patch_ingress() {
  local ing="$1"
  kubectl get ingress "${ing}" -n "${NAMESPACE}" -o json | FQDN="${FQDN}" python3 -c "
import json, os, sys
doc = json.load(sys.stdin)
fqdn = os.environ['FQDN']
changed = False
ann = doc.setdefault('metadata', {}).setdefault('annotations', {})
has_fastapi_backend = False
for rule in doc.get('spec', {}).get('rules', []):
    for path in rule.get('http', {}).get('paths', []):
        backend = path.get('backend', {}).get('service', {})
        if backend.get('name') != 'korenet-infrastructure-fastapi':
            continue
        has_fastapi_backend = True
        port = backend.setdefault('port', {})
        if port.get('number') != 443:
            port['number'] = 443
            port.pop('name', None)
            changed = True
if has_fastapi_backend:
    if ann.get('nginx.ingress.kubernetes.io/backend-protocol') != 'HTTPS':
        ann['nginx.ingress.kubernetes.io/backend-protocol'] = 'HTTPS'
        changed = True
    if ann.get('nginx.ingress.kubernetes.io/upstream-vhost') != fqdn:
        ann['nginx.ingress.kubernetes.io/upstream-vhost'] = fqdn
        changed = True
if changed:
    json.dump(doc, sys.stdout)
else:
    sys.exit(2)
" | kubectl apply -f - && echo "Patched ingress ${ing} FastAPI backend to HTTPS :443" || true
}

for ing in \
  korenet-api-bank-doc-fastapi \
  korenet-api-operator-onboarding \
  korenet-api-visibility-routes \
  korenet-api-health-fastapi \
  korenet-api-health-alias \
  bankconnector-fastapi \
  orchestrator-wave1-fastapi; do
  if kubectl get ingress "${ing}" -n "${NAMESPACE}" >/dev/null 2>&1; then
    patch_ingress "${ing}"
  fi
done
