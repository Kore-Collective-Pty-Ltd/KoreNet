#!/usr/bin/env bash
# Scripts/sync_korenet_managed_service_secrets.sh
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
#   ./Scripts/sync_korenet_managed_service_secrets.sh
#   AZURE_KEYVAULT=koreconfigsa NAMESPACES="korenet korenet-umbrella" \
#       ./Scripts/sync_korenet_managed_service_secrets.sh
#
# Environment variables:
#   AZURE_KEYVAULT  Key Vault name (default: koreconfigsa)
#   NAMESPACES      Space-separated list of namespaces to patch
#                   (default: "korenet")
#   DRY_RUN         If "1", print key names only but do not apply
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
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MERGE_SCRIPT="${REPO_ROOT}/Scripts/deploy/merge-korenet-secret.sh"

log()   { echo "[$(date -u +%FT%TZ)] $*"; }
fail()  { echo "ERROR: $*" >&2; exit 1; }

require() {
    command -v "$1" >/dev/null 2>&1 || fail "Required command '$1' not found in PATH."
}

require az
require kubectl
require python3
python3 -c 'import redis' >/dev/null 2>&1 || fail "Python redis package is required for credential verification."
[ -x "${MERGE_SCRIPT}" ] || fail "Missing merge helper: ${MERGE_SCRIPT}"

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
KV_STORAGE="$(fetch Storage-ConnectionString)"
[ -z "${KV_STORAGE}" ] && KV_STORAGE="$(fetch storage-connection-string)"
[ -z "${KV_STORAGE}" ] && KV_STORAGE="$(fetch STORAGE-CONNECTION-STRING)"
KV_ENCRYPTION="$(fetch Encryption-Key)"
[ -z "${KV_ENCRYPTION}" ] && KV_ENCRYPTION="$(fetch ENCRYPTION-KEY)"
[ -z "${KV_ENCRYPTION}" ] && KV_ENCRYPTION="$(fetch encryption-key)"

[ -z "${KV_ENCRYPTION}" ] && KV_ENCRYPTION="$(fetch encryption-key)"

declare -a OPTIONAL_KV_PAIRS=(
    "OVEX-JWT-TOKEN:OVEX_JWT_TOKEN"
    "KRAKEN-API-KEY:KRAKEN_API_KEY"
    "KRAKEN-API-SECRET:KRAKEN_API_SECRET"
    "INFURA-API-KEY:INFURA_API_KEY"
    "ETHEREUM-PRIVATE-KEY:ETHEREUM_PRIVATE_KEY"
    "azure-tenant-id:azure-tenant-id"
    "azure-client-id:azure-client-id"
    "azure-client-secret:azure-client-secret"
    # SA bank-rail connector credentials. RailDispatcher resolves these
    # per-BIC envs (SA_BANK_ENV_PREFIX) ahead of the generic KORENET_CLIENT_*
    # pair, so each rail authenticates with its own bank-issued client creds.
    "client-id:KORENET_CLIENT_ID"
    "client-secret:KORENET_CLIENT_SECRET"
    "ABSA-CLIENT-ID:ABSA_CLIENT_ID"
    "ABSA-CLIENT-SECRET:ABSA_CLIENT_SECRET"
    "FNB-CLIENT-ID:FNB_CLIENT_ID"
    "FNB-CLIENT-SECRET:FNB_CLIENT_SECRET"
    "CAPITEC-CLIENT-ID:CAPITEC_CLIENT_ID"
    "CAPITEC-CLIENT-SECRET:CAPITEC_CLIENT_SECRET"
    "STANDARD-BANK-CLIENT-ID:STANDARD_BANK_CLIENT_ID"
    "STANDARD-BANK-CLIENT-SECRET:STANDARD_BANK_CLIENT_SECRET"
    "STANDARD-BANK-API-KEY:STANDARD_BANK_API_KEY"
    "STANDARD-BANK-API-BASE-URL:STANDARD_BANK_API_BASE_URL"
    "NEDBANK-CLIENT-ID:NEDBANK_CLIENT_ID"
    "NEDBANK-CLIENT-SECRET:NEDBANK_CLIENT_SECRET"
    "investec-client-id:INVESTEC_CLIENT_ID"
    "investec-client-secret:INVESTEC_CLIENT_SECRET"
    "TYME-BANK-CLIENT-ID:TYME_BANK_CLIENT_ID"
    "TYME-BANK-CLIENT-SECRET:TYME_BANK_CLIENT_SECRET"
    "BANK-ZERO-CLIENT-ID:BANK_ZERO_CLIENT_ID"
    "BANK-ZERO-CLIENT-SECRET:BANK_ZERO_CLIENT_SECRET"
)

# Required: refuse to write placeholders into production.
for var in KV_REDIS_CONN KV_REDIS_PW KV_SERVICEBUS KV_POSTGRES; do
    if [ -z "${!var}" ]; then
        fail "Required Key Vault secret missing (${var}). Aborting \u2014 production secrets must never carry a placeholder."
    fi
done

# Sanity-check the Redis credential before we patch the cluster, so we never
# write a known-bad key into korenet-secrets.
log "Verifying Azure Cache for Redis credential against ${REDIS_HOST}:${REDIS_PORT}..."
if ! KORENET_REDIS_VERIFY_PASSWORD="$KV_REDIS_PW" python3 - "$REDIS_HOST" "$REDIS_PORT" <<'PY'
import os
import sys
try:
    import redis
except Exception:
    print("Redis verification dependency unavailable.", file=sys.stderr)
    sys.exit(1)
try:
    host, port = sys.argv[1], int(sys.argv[2])
    password = os.environ.pop("KORENET_REDIS_VERIFY_PASSWORD")
    with redis.Redis(
        host=host, port=port, password=password, ssl=True,
        ssl_cert_reqs="required", ssl_check_hostname=True,
        socket_connect_timeout=10, socket_timeout=10,
    ) as client:
        if client.ping() is not True:
            print("Redis verification returned no successful PING.", file=sys.stderr)
            sys.exit(2)
except Exception:
    print("Redis verification failed; no secrets were synchronized.", file=sys.stderr)
    sys.exit(3)
PY
then
    fail "Redis verification failed. Diagnose dependency, TLS, connectivity and authentication before retrying."
fi
log "Redis credential verified against ${REDIS_HOST}:${REDIS_PORT}."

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

    MERGE_ARGS=(
        "DATABASE_CONNECTION_STRING=${KV_POSTGRES}"
        "database-connection-string=${KV_POSTGRES}"
        "KORENET_PG_CONNECTION_STRING=${KV_POSTGRES}"
        "postgres-connection-string=${KV_POSTGRES}"
        "POSTGRES_PASSWORD=${KV_POSTGRES_PW}"
        "REDIS_PASSWORD=${KV_REDIS_PW}"
        "REDIS_CONNECTION_STRING=${KV_REDIS_CONN}"
        "redis-connection-string=${KV_REDIS_CONN}"
        "KORENET_REDIS_URL=${KV_REDIS_CONN}"
        "ConnectionStrings__ServiceBus=${KV_SERVICEBUS}"
        "SERVICE_BUS_CONNECTION_STRING=${KV_SERVICEBUS}"
        "servicebus-connection-string=${KV_SERVICEBUS}"
        "azure-servicebus-connection-string=${KV_SERVICEBUS}"
    )
    if [ -n "${KV_JWT}" ]; then
        MERGE_ARGS+=(
            "JWT_SECRET_KEY=${KV_JWT}"
            "jwt-secret=${KV_JWT}"
            "JWT__SecretKey=${KV_JWT}"
            "jwt-secret-key=${KV_JWT}"
        )
    fi
    if [ -n "${KV_LICK_HMAC}" ]; then
        MERGE_ARGS+=(
            "UNIVERSAL_LICK_HMAC_KEY=${KV_LICK_HMAC}"
            "KORE_LICK_HMAC_KEY=${KV_LICK_HMAC}"
            "LICK_HMAC_KEY=${KV_LICK_HMAC}"
        )
    fi
    if [ -n "${KV_STORAGE}" ]; then
        MERGE_ARGS+=(
            "storage-connection-string=${KV_STORAGE}"
            "Azure__Storage__ConnectionString=${KV_STORAGE}"
        )
    fi
    if [ -n "${KV_ENCRYPTION}" ]; then
        MERGE_ARGS+=(
            "encryption-key=${KV_ENCRYPTION}"
            "ENCRYPTION_KEY=${KV_ENCRYPTION}"
        )
    fi
    for pair in "${OPTIONAL_KV_PAIRS[@]}"; do
        kv_name="${pair%%:*}"
        k8s_key="${pair#*:}"
        kv_value="$(fetch "${kv_name}")"
        if [ -n "${kv_value}" ]; then
            MERGE_ARGS+=("${k8s_key}=${kv_value}")
        fi
    done

    if [ "${DRY_RUN}" = "1" ]; then
        log "DRY_RUN=1, would merge ${#MERGE_ARGS[@]} keys into ${ns}/korenet-secrets (preserving existing keys):"
        for entry in "${MERGE_ARGS[@]}"; do
            printf '    %s\n' "${entry%%=*}"
        done
    else
        REPLICATE_ARGS=()
        if [ "${ns}" != "default" ] && kubectl get secret korenet-secrets -n default >/dev/null 2>&1; then
            REPLICATE_ARGS=(--replicate-from default)
        fi
        "${MERGE_SCRIPT}" "${ns}" "${REPLICATE_ARGS[@]}" "${MERGE_ARGS[@]}"
        log "  merged korenet-secrets in namespace ${ns} (${#MERGE_ARGS[@]} keys updated, existing keys preserved)"
    fi
done

log "Sync complete. Restart KoreNet pods that cache the secret at startup:"
log "  kubectl -n default rollout restart deployment/korenet-api"
log "  kubectl -n default rollout restart deployment/common-fabric"
log "  kubectl -n default rollout restart deployment/korenet-infrastructure-fastapi"
