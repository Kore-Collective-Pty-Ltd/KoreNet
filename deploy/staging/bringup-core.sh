#!/usr/bin/env bash
# =============================================================================
# KoreNet Staging — Core Bring-Up (right-sized)
#
# The staging cluster (akskoreneetstage) is a 3-node smoke-test cluster
# (Standard_D2_v3, ~1900m CPU/node, ~330-pod ceiling). A full 1:1 prod clone
# (500+ deployments / 800+ pods) CANNOT be scheduled on it. This script
# right-sizes staging to a runnable CORE and parks everything else at 0.
#
# It provisions STAGING-SCOPED DEV secrets (generated at runtime, never copied
# from prod) so the Python / diagnostic core comes up. Redis keys are left EMPTY
# (Python core falls back to in-memory) until provision-backing-and-secrets.sh
# wires Azure Cache for Redis; no in-cluster Redis/RabbitMQ/SQL backing server is deployed.
# It does NOT fabricate a
# real Azure Service Bus / Azure SQL, so the fail-closed .NET services
# (atomic-settlement, auth, korenet-api) remain down BY DESIGN until a real
# staging Service Bus + Azure SQL are provisioned and wired in.
#
# Usage:
#   bash deploy/staging/bringup-core.sh
# =============================================================================
set -euo pipefail

CTX="akskoreneetstage"
NS="default"

# Runnable core (Python / diagnostic services with in-memory fallback).
CORE=(
  "korenet-infrastructure-fastapi"
  "benjii-prime"
  "settlement"
  "ull"
)

# Fail-closed .NET services — require a REAL staging Service Bus + Azure SQL.
# Left parked until those backing resources exist (operator / cost decision).
FAIL_CLOSED=(
  "atomic-settlement"
  "auth"
  "korenet-api"
)

rand() { head -c "${1:-32}" /dev/urandom | od -An -tx1 | tr -d ' \n'; }

echo "=== 1. Park the full prod-clone herd (deployments + statefulsets) ==="
for ns in default korenet korenet-copilot lick sentinel korenet-umbrella korenation; do
  kubectl --context "${CTX}" scale deploy --all --replicas=0 -n "${ns}" >/dev/null 2>&1 || true
  kubectl --context "${CTX}" scale statefulset --all --replicas=0 -n "${ns}" >/dev/null 2>&1 || true
  echo "  parked ${ns}"
done

echo "=== 2. Provision staging-scoped DEV secrets (generated; NON-PROD) ==="
JWT="$(rand 48)"; SIGN="$(rand 32)"; LICK="$(rand 32)"; ENC="$(rand 32)"
SVC="$(rand 32)"; SESS="$(rand 32)"

kubectl --context "${CTX}" create secret generic korenet-secrets -n "${NS}" \
  --from-literal="KORENET_JWT_SECRET=${JWT}" \
  --from-literal="JWT__SecretKey=${JWT}" \
  --from-literal="KORENET_SIGNING_KEY=${SIGN}" \
  --from-literal="KORENET_LICK_KEY=${LICK}" \
  --from-literal="KORE_LICK_HMAC_KEY=${LICK}" \
  --from-literal="LICK_HMAC_KEY=${LICK}" \
  --from-literal="KORENET_ADMIN_PASSWORD=admin" \
  --from-literal="redis-connection-string=" \
  --from-literal="REDIS_CONNECTION_STRING=" \
  --from-literal="KORENET_SQL_CONNECTION_STRING=" \
  --from-literal="SQL_CONNECTION_STRING=" \
  --from-literal="KORENET_PRODUCTION=" \
  --dry-run=client -o yaml | kubectl --context "${CTX}" apply -f -

kubectl --context "${CTX}" create secret generic korenet-portal-auth -n "${NS}" \
  --from-literal="KORENET_SERVICE_SECRET=${SVC}" \
  --from-literal="AUTH_SESSION_SECRET=${SESS}" \
  --from-literal="AZURE_CLIENT_ID=staging-dev-client-id" \
  --from-literal="AZURE_CLIENT_SECRET=staging-dev-client-secret" \
  --from-literal="AZURE_TENANT_ID=staging-dev-tenant-id" \
  --dry-run=client -o yaml | kubectl --context "${CTX}" apply -f -

kubectl --context "${CTX}" create secret generic superadmin-credentials -n "${NS}" \
  --from-literal="SUPERADMIN_PASSWORD=admin" \
  --from-literal="SUPERADMIN_USERNAME=superadmin" \
  --dry-run=client -o yaml | kubectl --context "${CTX}" apply -f -

kubectl --context "${CTX}" create secret generic kore-security-secrets -n "${NS}" \
  --from-literal="ENCRYPTION_KEY=${ENC}" \
  --dry-run=client -o yaml | kubectl --context "${CTX}" apply -f -

# Placeholder Service Bus secret — lets manifests mount, but the .NET services
# still fail-closed at runtime (PRODUCTION-ENFORCEMENT) without a REAL endpoint.
kubectl --context "${CTX}" create secret generic korenet-servicebus-secret -n "${NS}" \
  --from-literal="ServiceBusConnectionString=Endpoint=sb://staging-dev.servicebus.windows.net/;SharedAccessKeyName=dev;SharedAccessKey=$(rand 22)" \
  --from-literal="connection-string=Endpoint=sb://staging-dev.servicebus.windows.net/;SharedAccessKeyName=dev;SharedAccessKey=$(rand 22)" \
  --dry-run=client -o yaml | kubectl --context "${CTX}" apply -f -

echo "=== 3. Ensure benjii-prime durable PVC (Azure Files RWX) ==="
cat <<'YAML' | kubectl --context "${CTX}" apply -f -
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: benjii-prime-korechain
  namespace: default
spec:
  accessModes: [ReadWriteMany]
  storageClassName: azurefile-csi
  resources:
    requests:
      storage: 5Gi
YAML

echo "=== 4. Scale the runnable core to 1 ==="
for d in "${CORE[@]}"; do
  kubectl --context "${CTX}" scale deploy "${d}" -n "${NS}" --replicas=1 >/dev/null 2>&1 || true
  echo "  scaled ${d}"
done

echo "=== 5. Fail-closed .NET services (left parked; need REAL Service Bus + Azure SQL) ==="
for d in "${FAIL_CLOSED[@]}"; do
  echo "  parked (by design): ${d}"
done

echo ""
echo "=== Done. Verify: ==="
echo "  kubectl --context ${CTX} get pods -n ${NS} | grep -E 'fastapi|benjii-prime|settlement|ull'"
echo ""
echo "To bring up the fail-closed .NET services, provision a REAL staging"
echo "Service Bus + Azure SQL and set their connection strings in korenet-secrets"
echo "/ korenet-servicebus-secret, then scale them to 1."
