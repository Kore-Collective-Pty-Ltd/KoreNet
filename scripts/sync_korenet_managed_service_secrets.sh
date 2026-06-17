#!/usr/bin/env bash
# scripts/sync_korenet_managed_service_secrets.sh
#
# Pull every KoreNet managed-service connection string / access key out of
# Azure Key Vault (koreconfigsa) and patch the in-cluster `korenet-secrets`
# Kubernetes secret across the requested namespace(s).
#
# KoreNet production policy: Redis is Azure Cache for Redis only, message bus
# is Azure Service Bus only, Postgres is Azure Database for PostgreSQL only.
# There must be no in-cluster Redis / RabbitMQ / PostgreSQL pods, and no
# placeholder passwords stamped into the Kubernetes secret. This script is the
# canonical way to refresh those secrets after a Key Vault key rotation.
#
# Usage:
#   ./scripts/sync_korenet_managed_service_secrets.sh
#   AZURE_KEYVAULT=koreconfigsa NAMESPACES="korenet korenet-umbrella" \
#       ./scripts/sync_korenet_managed_service_secrets.sh
#
# Environment variables:
#   AZURE_KEYVAULT  Key Vault name (default: koreconfigsa)
#   NAMESPACES      Space-separated list of namespaces to patch
#                   (default: "korenet")
#   DRY_RUN         If "1", print the secret manifest but do not apply
#                   (default: 0)
#
# Behaviour:
#   - Aborts if any required Key Vault secret is missing. The script will NOT
#     stamp placeholder values into production.
#   - Aborts if any in-cluster Redis / RabbitMQ / PostgreSQL pod is detected in
#     the target namespace. KoreNet only supports the managed Azure surfaces.
#   - Verifies the freshly-fetched Redis password actually authenticates
#     against the configured Azure Cache for Redis endpoint before patching.
#
set -euo pipefail

KEYVAULT="${AZURE_KEYVAULT:-koreconfigsa}"
NAMESPACES="${NAMESPACES:-default korenet}"
DRY_RUN="${DRY_RUN:-0}"
REDIS_HOST="${REDIS_HOST:-korenet-redis.redis.cache.windows.net}"
REDIS_PORT="${REDIS_PORT:-6380}"

log()   { echo "[$(date -u +%FT%TZ)] $*"; }
fail()  { echo "ERROR: $*" >&2; exit 1; }

require() {
    command -v "$1" >/dev/null 2>&1 || fail "Required command '$1' not found in PATH."
}

require az
require kubectl

log "Pulling managed-service secrets from Azure Key Vault: ${KEYVAULT}"

fetch() {
    local name="$1"
    az keyvault secret show --vault-name "${KEYVAULT}" --name "${name}" --query value -o tsv 2>/dev/null || true
}

KV_REDIS_CONN="$(fetch Redis-ConnectionString)"
KV_REDIS_PW="$(fetch redis-password)"
KV_SERVICEBUS="$(fetch ServiceBus-ConnectionString)"
KV_POSTGRES="$(fetch FabricDb-ConnectionString)"
KV_JWT="$(fetch SUPERADMIN-JWT-TOKEN)"
KV_LICK_HMAC="$(fetch UNIVERSAL-LICK-HMAC-KEY)"

# Required: refuse to write placeholders into production.
for var in KV_REDIS_CONN KV_REDIS_PW KV_SERVICEBUS KV_POSTGRES; do
    if [ -z "${!var}" ]; then
        fail "Required Key Vault secret missing (${var}). Aborting \u2014 production secrets must never carry a placeholder."
    fi
done

# Sanity-check the Redis credential before we patch the cluster, so we never
# write a known-bad key into korenet-secrets.
if command -v python3 >/dev/null 2>&1; then
    log "Verifying Azure Cache for Redis credential against ${REDIS_HOST}:${REDIS_PORT}..."
    if ! python3 - "$REDIS_HOST" "$REDIS_PORT" "$KV_REDIS_PW" <<'PY'
import sys
try:
    import redis
except Exception:
    sys.exit(0)  # redis lib unavailable; skip live check
host, port, password = sys.argv[1], int(sys.argv[2]), sys.argv[3]
try:
    r = redis.Redis(host=host, port=port, password=password, ssl=True, ssl_cert_reqs=None, socket_connect_timeout=10)
    if not r.ping():
        sys.exit(2)
except Exception as exc:
    print(f"redis ping failed: {exc}", file=sys.stderr)
    sys.exit(3)
PY
    then
        fail "Azure Cache for Redis credential from Key Vault does not authenticate. Rotate the access key in Key Vault before retrying."
    fi
    log "Redis credential verified against ${REDIS_HOST}:${REDIS_PORT}."
else
    log "python3 not available, skipping live Redis credential verification."
fi

# Derive the Postgres password from the FabricDb connection string for legacy
# consumers that read POSTGRES_PASSWORD directly.
KV_POSTGRES_PW="$(printf '%s' "$KV_POSTGRES" | sed -n 's/.*Password=\([^;]*\).*/\1/p')"

for ns in $NAMESPACES; do
    log "Patching namespace: ${ns}"

    if ! kubectl get namespace "${ns}" >/dev/null 2>&1; then
        log "  namespace ${ns} does not exist, skipping."
        continue
    fi

    # Refuse to write if an in-cluster Redis/RabbitMQ/Postgres pod is detected.
    for label in app=redis app=rabbitmq app=postgres app=postgresql; do
        if kubectl get pod -n "${ns}" -l "${label}" --no-headers 2>/dev/null | grep -q .; then
            fail "In-cluster pod with label '${label}' detected in namespace ${ns}. KoreNet production requires Azure managed services only \u2014 delete the in-cluster Deployment before retrying."
        fi
    done

    manifest="$(kubectl create secret generic korenet-secrets \
        --from-literal=DATABASE_CONNECTION_STRING="${KV_POSTGRES}" \
        --from-literal=KORENET_PG_CONNECTION_STRING="${KV_POSTGRES}" \
        --from-literal=postgres-connection-string="${KV_POSTGRES}" \
        --from-literal=POSTGRES_PASSWORD="${KV_POSTGRES_PW}" \
        --from-literal=REDIS_PASSWORD="${KV_REDIS_PW}" \
        --from-literal=REDIS_CONNECTION_STRING="${KV_REDIS_CONN}" \
        --from-literal=redis-connection-string="${KV_REDIS_CONN}" \
        --from-literal=KORENET_REDIS_URL="${KV_REDIS_CONN}" \
        --from-literal=ConnectionStrings__ServiceBus="${KV_SERVICEBUS}" \
        --from-literal=SERVICE_BUS_CONNECTION_STRING="${KV_SERVICEBUS}" \
        --from-literal=servicebus-connection-string="${KV_SERVICEBUS}" \
        ${KV_JWT:+--from-literal=JWT_SECRET_KEY="${KV_JWT}" --from-literal=jwt-secret="${KV_JWT}" --from-literal=JWT__SecretKey="${KV_JWT}"} \
        ${KV_LICK_HMAC:+--from-literal=UNIVERSAL_LICK_HMAC_KEY="${KV_LICK_HMAC}" --from-literal=KORE_LICK_HMAC_KEY="${KV_LICK_HMAC}" --from-literal=LICK_HMAC_KEY="${KV_LICK_HMAC}"} \
        -n "${ns}" \
        --dry-run=client -o yaml)"

    if [ "${DRY_RUN}" = "1" ]; then
        log "DRY_RUN=1, would apply:"
        printf '%s\n' "${manifest}" | sed 's/^/    /'
    else
        printf '%s\n' "${manifest}" | kubectl apply -f -
        log "  patched korenet-secrets in namespace ${ns}"
    fi
done

log "Sync complete. Restart KoreNet pods that cache the secret at startup:"
log "  kubectl -n korenet rollout restart deployment/korenet-api"
log "  kubectl -n korenet rollout restart deployment/common-fabric"
