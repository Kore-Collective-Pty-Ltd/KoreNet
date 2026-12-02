#!/usr/bin/env bash
# =============================================================================
# KoreNet Staging — Provision Backing Services + Bring Up .NET Core
#
# Provisions the REAL Azure backing services the fail-closed .NET services
# (korenet-api, atomic-settlement) require, wires their connection strings into
# staging-scoped secrets, and brings those services up. All values are staging
# scoped; nothing is copied from production.
#
# Prereqs: run deploy/staging/bringup-core.sh first (parks the herd, brings up
# the Python core). Requires: az logged in, kubectl context akskoreneetstage.
#
# NOTE: this creates PAID Azure resources (Service Bus Standard ~$10/mo,
# Azure Cache for Redis Basic C0 ~$16/mo, Storage LRS ~pennies). Delete the
# korenet-staging RG resources to stop billing.
#
# Database: Azure SQL is the system of record (PostgreSQL is retired). The
# staging Azure SQL database is operator-provisioned; its ADO.NET connection
# string is supplied via STAGING_SQL_CONNECTION_STRING (fetch it from Key Vault
# at run time; never commit it) and is wired into korenet-secrets as
# sql-connection-string / KORENET_SQL_CONNECTION_STRING (KoreDb convention).
# The legacy Postgres Flexible Server step only runs when explicitly opted in
# with STAGING_PROVISION_LEGACY_PG=1 (IaC removal candidate; off by default).
#
# Backing services are Azure-managed ONLY: no in-cluster RabbitMQ, database or
# Redis. Messaging is Azure Service Bus.
# KoreNet.API rejects anything else at startup (Program.cs PRODUCTION-ENFORCEMENT).
#
# Usage:
#   export STAGING_SQL_CONNECTION_STRING='<from Key Vault>'   # never commit this
#   bash deploy/staging/provision-backing-and-secrets.sh
# =============================================================================
set -euo pipefail

RG="korenet-staging"
LOC="eastus"
CTX="akskoreneetstage"
NS="default"
SB_NS="sb-korenet-staging"
PG="pg-korenet-staging"
SA="stkorenetstaging"
REDIS="redis-korenet-staging"

: "${STAGING_SQL_CONNECTION_STRING:?Set STAGING_SQL_CONNECTION_STRING (staging Azure SQL ADO.NET connection string, from Key Vault) before running}"
SQL_CS="$STAGING_SQL_CONNECTION_STRING"

# cs_field <key-alternatives>: value of the first matching key (case-insensitive)
# in the ADO.NET connection string held in SQL_CS. Local parsing only.
cs_field() {
  printf '%s' "$SQL_CS" | tr ';' '\n' | awk -v k="$1" '
    { key = $0; sub(/=.*/, "", key); gsub(/^[ \t]+|[ \t]+$/, "", key)
      if (index($0, "=") && tolower(key) ~ ("^(" k ")$")) { sub(/^[^=]*=/, ""); print; exit } }'
}

echo "=== 1. Service Bus (Standard — topics need Standard) ==="
az servicebus namespace create -g "$RG" -n "$SB_NS" -l "$LOC" --sku Standard -o none
for t in korenet-payment-errors korenet-settlement-errors korenet-compliance-errors \
         korenet-infrastructure-errors korenet-vault-errors sentinel-events \
         korenet-github-events korenet-graph-events; do
  az servicebus topic create -g "$RG" --namespace-name "$SB_NS" -n "$t" -o none
done
SB_CS="$(az servicebus namespace authorization-rule keys list -g "$RG" \
  --namespace-name "$SB_NS" -n RootManageSharedAccessKey \
  --query primaryConnectionString -o tsv)"

echo "=== 2. Azure SQL (operator-provisioned; STAGING_SQL_CONNECTION_STRING) ==="
SQL_SERVER="$(cs_field 'server|data source|address|addr|network address')"
SQL_HOST="${SQL_SERVER#tcp:}"
SQL_PORT="1433"
if [[ "$SQL_HOST" == *,* ]]; then
  SQL_PORT="${SQL_HOST##*,}"
  SQL_HOST="${SQL_HOST%%,*}"
fi
SQL_DB="$(cs_field 'database|initial catalog')"
SQL_USER="$(cs_field 'user id|uid|user|username')"
SQL_PASSWORD="$(cs_field 'password|pwd')"   # empty when using Entra ID auth
if [[ -z "$SQL_HOST" || -z "$SQL_DB" ]]; then
  echo "STAGING_SQL_CONNECTION_STRING must contain Server= and Database= (ADO.NET form)" >&2
  exit 1
fi
echo "  Azure SQL: ${SQL_HOST},${SQL_PORT} / ${SQL_DB}"

# IAC-REMOVAL-CANDIDATE: legacy PostgreSQL Flexible Server (retired; Azure SQL is
# the system of record). Kept for owner review only; runs solely when explicitly
# opted in with STAGING_PROVISION_LEGACY_PG=1.
if [[ "${STAGING_PROVISION_LEGACY_PG:-0}" == "1" ]]; then
  : "${STAGING_PG_ADMIN_PASSWORD:?Set STAGING_PG_ADMIN_PASSWORD when STAGING_PROVISION_LEGACY_PG=1}"
  echo "=== 2b. [LEGACY, opt-in] Postgres Flexible Server (Burstable B1ms) + databases ==="
  az postgres flexible-server create -g "$RG" -n "$PG" -l "$LOC" \
    --tier Burstable --sku-name Standard_B1ms --storage-size 32 --version 16 \
    --admin-user koreadmin --admin-password "$STAGING_PG_ADMIN_PASSWORD" \
    --public-access 0.0.0.0-255.255.255.255 --yes -o none
  for db in korenet korenet_persistence; do
    az postgres flexible-server db create -g "$RG" -s "$PG" -n "$db" -o none || true
  done
  PG_HOST="${PG}.postgres.database.azure.com"
  PG_CS="Host=${PG_HOST};Port=5432;Database=korenet;Username=koreadmin;Password=${STAGING_PG_ADMIN_PASSWORD};SslMode=Require;Trust Server Certificate=true"
fi

echo "=== 3. Storage account ==="
az storage account create -g "$RG" -n "$SA" -l "$LOC" --sku Standard_LRS --kind StorageV2 -o none
ST_CS="$(az storage account show-connection-string -g "$RG" -n "$SA" --query connectionString -o tsv)"

echo "=== 4. Azure Cache for Redis (Basic C0, TLS only) ==="
# Must be classic *.redis.cache.windows.net: RedisManagedServicePolicy rejects
# every other host, including Azure Managed Redis (*.redis.azure.net).
az redis create -g "$RG" -n "$REDIS" -l "$LOC" --sku Basic --vm-size c0 \
  --minimum-tls-version 1.2 -o none
REDIS_HOST="$(az redis show -g "$RG" -n "$REDIS" --query hostName -o tsv)"
REDIS_KEY="$(az redis list-keys -g "$RG" -n "$REDIS" --query primaryKey -o tsv)"
# StackExchange form: .NET reads it as-is; Python normalize_redis_url -> rediss://
REDIS_CS="${REDIS_HOST}:6380,password=${REDIS_KEY},ssl=True,abortConnect=False"
export REDIS_CS

echo "=== 5. Wire real connection strings into staging secrets ==="
kubectl --context "$CTX" create secret generic korenet-servicebus-secret -n "$NS" \
  --from-literal="SERVICEBUS_CONNECTION_STRING=$SB_CS" \
  --from-literal="ServiceBusConnectionString=$SB_CS" \
  --from-literal="connection-string=$SB_CS" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

# IAC-REMOVAL-CANDIDATE: legacy Postgres secret, only with STAGING_PROVISION_LEGACY_PG=1.
if [[ "${STAGING_PROVISION_LEGACY_PG:-0}" == "1" ]]; then
  kubectl --context "$CTX" create secret generic korenet-postgres-secret -n "$NS" \
    --from-literal="ConnectionStrings__PostgresConnection=$PG_CS" \
    --from-literal="POSTGRES_CONNECTION_STRING=$PG_CS" \
    --from-literal="KORENET_PG_CONNECTION_STRING=$PG_CS" \
    --from-literal="ConnectionStrings__KoreNetDb=$PG_CS" \
    --from-literal="ConnectionStrings__FabricDb=$PG_CS" \
    --from-literal="DB_CONNECTION_STRING=$PG_CS" \
    --from-literal="FABRIC_DB_CONNECTION_STRING=$PG_CS" \
    --from-literal="AZURE_POSTGRESQL_CONNECTION_STRING=$PG_CS" \
    --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -
fi

kubectl --context "$CTX" create secret generic korenet-storage-secret -n "$NS" \
  --from-literal="Azure__Storage__ConnectionString=$ST_CS" \
  --from-literal="AZURE_STORAGE_CONNECTION_STRING=$ST_CS" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

# ConnectionStrings__PostgresConnection is a legacy key NAME still secretKeyRef'd by
# a prod-deploy.yaml workload; it now carries the Azure SQL connection string.
kubectl --context "$CTX" create secret generic korenet-api-db-connstrings -n "$NS" \
  --from-literal="ConnectionStrings__Default=$SQL_CS" \
  --from-literal="ConnectionStrings__DefaultConnection=$SQL_CS" \
  --from-literal="ConnectionStrings__FabricDb=$SQL_CS" \
  --from-literal="ConnectionStrings__FabricSqlDb=$SQL_CS" \
  --from-literal="ConnectionStrings__GenesisDb=$SQL_CS" \
  --from-literal="ConnectionStrings__PostgresConnection=$SQL_CS" \
  --from-literal="ConnectionStrings__ReconcileDb=$SQL_CS" \
  --from-literal="ConnectionStrings__SentinelDb=$SQL_CS" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

# koreconfigsa (Azure SQL DB components + Redis + Bitcoin RPC placeholders).
# DATABASE_URL is still secretKeyRef'd by prod-deploy.yaml workloads; it now
# carries the Azure SQL ADO.NET connection string.
kubectl --context "$CTX" create secret generic koreconfigsa -n "$NS" \
  --from-literal="DB_HOST=$SQL_HOST" --from-literal="DB_PORT=$SQL_PORT" \
  --from-literal="DB_NAME=$SQL_DB" --from-literal="DB_USER=$SQL_USER" \
  --from-literal="DB_PASSWORD=$SQL_PASSWORD" \
  --from-literal="DATABASE_URL=$SQL_CS" \
  --from-literal="REDIS_CONNECTION_STRING=$REDIS_CS" \
  --from-literal="BITCOIN_RPC_USERNAME=staging-btc" \
  --from-literal="BITCOIN_RPC_PASSWORD=staging-btc-$(head -c8 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

# pnr-ops-auth bearer tokens (generated)
kubectl --context "$CTX" create secret generic pnr-ops-auth -n "$NS" \
  --from-literal="PnrEmergencyPayroll__ApiBearer=$(head -c24 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
  --from-literal="SENTINEL_BEARER=$(head -c24 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

echo "=== 6. Fill the korenet-secrets 88-key surface (real endpoints + placeholders) ==="
python deploy/staging/fill-korenet-secrets.py

echo "=== 6b. Wire Azure SQL into korenet-secrets (sql-connection-string / KORENET_SQL_CONNECTION_STRING) ==="
# Runs AFTER the filler so the Azure SQL value is authoritative. The patch body is
# passed via a process-substitution file (not argv) so the value is not exposed
# in the process list.
SQL_CS_B64="$(printf '%s' "$SQL_CS" | base64 | tr -d '\n')"
kubectl --context "$CTX" patch secret korenet-secrets -n "$NS" --type=merge \
  --patch-file <(printf '{"data":{"sql-connection-string":"%s","KORENET_SQL_CONNECTION_STRING":"%s"}}' \
    "$SQL_CS_B64" "$SQL_CS_B64")

echo "=== 7. Create korenet-deploy SA + placeholder fleet manifest configmaps ==="
kubectl --context "$CTX" create serviceaccount korenet-deploy -n "$NS" 2>/dev/null || true
for i in 1 2 3 4 5; do
  kubectl --context "$CTX" create configmap "fleet-agent-manifests-$i" -n "$NS" \
    --from-literal="placeholder=staging" --dry-run=client -o yaml \
    | kubectl --context "$CTX" apply -f -
done

echo "=== 8. Scale up the .NET core ==="
for d in korenet-api atomic-settlement; do
  kubectl --context "$CTX" scale deploy "$d" -n "$NS" --replicas=1 || true
done

echo "=== 9. auth: staging workaround for the broken image (gunicorn not installed) ==="
# The auth:7.7.7 image entrypoint calls 'gunicorn' which is NOT installed, and the
# WSGI app (app:app) lives under /app/services/auth-dashboard (not the / WORKDIR).
# The african-ai-engine:2.0.3 sidecar image is broken the same way. Staging fix
# (no image rebuild): pip install gunicorn at runtime and launch via
# 'python -m gunicorn' (PATH-independent — container runs as non-root appuser) from
# the correct dir; neutralise the sidecar + drop its probes so the pod is Ready.
cat > /tmp/auth_staging_patch.json <<'JSON'
{"spec":{"template":{"spec":{"containers":[
 {"name":"auth","command":["sh","-c","pip install --quiet --disable-pip-version-check --user gunicorn 2>/dev/null || pip install --quiet --disable-pip-version-check gunicorn 2>/dev/null; cd /app/services/auth-dashboard && exec python -m gunicorn --bind 0.0.0.0:8080 --workers 2 --timeout 60 --access-logfile - app:app"]},
 {"name":"african-ai-sidecar","command":["sh","-c","echo sidecar-image-broken-in-staging; sleep infinity"],"readinessProbe":null,"livenessProbe":null,"startupProbe":null}
]}}}}
JSON
kubectl --context "$CTX" patch deploy auth -n "$NS" --type=strategic --patch-file /tmp/auth_staging_patch.json || true
kubectl --context "$CTX" scale deploy auth -n "$NS" --replicas=1 || true

echo ""
echo "Done. Verify:"
echo "  kubectl --context $CTX get pods -n $NS | grep -E 'korenet-api|atomic-settlement|settlement|ull|benjii-prime|fastapi|auth'"
echo ""
echo "NOTE: the auth step above is a STAGING RUNTIME WORKAROUND for a pre-existing"
echo "image-build defect (auth:7.7.7 / african-ai-engine:2.0.3 call 'gunicorn' which"
echo "is not installed). The durable fix is to rebuild those images with gunicorn"
echo "installed and the correct WORKDIR/entrypoint; then this step is unnecessary."
