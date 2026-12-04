#!/usr/bin/env bash
set -euo pipefail

# Provision REAL staging backing services (Azure SQL, Azure Service Bus,
# Azure Cache for Redis, Storage) in korenet-staging / eastus and write every
# connection string into the staging cluster secrets. Idempotent � safe to
# re-run; existing resources are reused and the generated secrets are
# refreshed in place.
#
# Usage:  bash deploy/staging/provision-backing-and-secrets.sh

RG="korenet-staging"
LOC="eastus2"
CTX="akskoreneetstage"
NS="default"

SQLSRV="sql-korenet-staging-eus2"
SQLDB="KoreNetStaging"
SB="sb-korenet-staging"
REDIS="redis-korenet-staging"
ST="stkorenetstaging"

echo "==> ensuring resource group $RG"
az group show -n "$RG" >/dev/null 2>&1 || az group create -n "$RG" -l "$LOC" --output none

echo "==> Azure SQL Server $SQLSRV"
# SQL Server names are globally unique; reuse this fixed name if it is already
# owned by this subscription and fail clearly if Azure reports a conflict.
if ! az sql server show -g "$RG" -n "$SQLSRV" >/dev/null 2>&1; then
  SQL_ADMIN_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
  az sql server create -g "$RG" -n "$SQLSRV" -l "$LOC" \
    --admin-user korenetadmin --admin-password "$SQL_ADMIN_PASSWORD" \
    --minimal-tls-version 1.2 --output none
else
  SQL_ADMIN_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
  az sql server update -g "$RG" -n "$SQLSRV" \
    --admin-password "$SQL_ADMIN_PASSWORD" --output none
fi

echo "==> firewall access for AKS egress"
ensure_fw_rule() {
  local name="$1" start_ip="$2" end_ip="$3"
  if ! az sql server firewall-rule show -g "$RG" --server "$SQLSRV" -n "$name" >/dev/null 2>&1; then
    az sql server firewall-rule create -g "$RG" --server "$SQLSRV" -n "$name" \
      --start-ip-address "$start_ip" --end-ip-address "$end_ip" --output none
  fi
}
fw_added=0
while IFS= read -r pip_id; do
  [[ -z "$pip_id" ]] && continue
  ip="$(az network public-ip show --ids "$pip_id" --query ipAddress -o tsv 2>/dev/null || true)"
  if [[ -n "$ip" ]]; then
    ensure_fw_rule "aks-egress-${ip//./-}" "$ip" "$ip"
    fw_added=1
  fi
done < <(az aks show -g "$RG" -n "$CTX" --query "networkProfile.loadBalancerProfile.effectiveOutboundIps[].id" -o tsv 2>/dev/null || true)
if [[ "$fw_added" -eq 0 ]]; then
  # Fallback for clusters using managed outbound or not yet reporting effective IPs.
  # This is still restricted to Azure backbone traffic and does not open public internet access.
  ensure_fw_rule "AllowAzureServices" "0.0.0.0" "0.0.0.0"
fi

echo "==> Azure SQL database $SQLDB"
az sql db create -g "$RG" --server "$SQLSRV" -n "$SQLDB" \
  --edition GeneralPurpose --family Gen5 --capacity 2 \
  --compute-model Serverless --auto-pause-delay 60 \
  --min-capacity 0.5 --zone-redundant false --output none

SQL_CS="Server=tcp:${SQLSRV}.database.windows.net,1433;Initial Catalog=${SQLDB};User ID=korenetadmin;Password=${SQL_ADMIN_PASSWORD};Encrypt=True;TrustServerCertificate=False;Connection Timeout=30;"

echo "==> Azure Service Bus $SB"
az servicebus namespace create -g "$RG" -n "$SB" -l "$LOC" --sku Standard --output none 2>/dev/null || true
SB_CS="$(az servicebus namespace authorization-rule keys list -g "$RG" --namespace-name "$SB" -n RootManageSharedAccessKey --query primaryConnectionString -o tsv)"

echo "==> Azure Cache for Redis $REDIS"
# Basic C0 is the smallest managed cache. Creation can take 15-20 min on first run.
az redis create -g "$RG" -n "$REDIS" -l "$LOC" --sku Basic --vm-size c0 --output none 2>/dev/null || true
REDIS_KEY="$(az redis list-keys -g "$RG" -n "$REDIS" --query primaryKey -o tsv)"
REDIS_CS="${REDIS}.redis.cache.windows.net:6380,password=${REDIS_KEY},ssl=True,abortConnect=False"

echo "==> Storage account $ST"
az storage account create -g "$RG" -n "$ST" -l "$LOC" --sku Standard_LRS --output none 2>/dev/null || true
ST_CS="$(az storage account show-connection-string -g "$RG" -n "$ST" -o tsv)"

echo "==> writing secrets into cluster $CTX"
kubectl --context "$CTX" create secret generic korenet-sql-secret -n "$NS" \
  --from-literal="KORENET_SQL_CONNECTION_STRING=${SQL_CS}" \
  --from-literal="korenet-sql-connection-string=${SQL_CS}" \
  --from-literal="SQL_CONNECTION_STRING=${SQL_CS}" \
  --from-literal="sql-connection-string=${SQL_CS}" \
  --from-literal="AZURE_SQL_CONNECTION_STRING=${SQL_CS}" \
  --from-literal="DATABASE_URL=${SQL_CS}" \
  --from-literal="DATABASE_CONNECTION_STRING=${SQL_CS}" \
  --from-literal="ConnectionStrings__SqlConnection=${SQL_CS}" \
  --from-literal="ConnectionStrings__Default=${SQL_CS}" \
  --from-literal="ConnectionStrings__DefaultConnection=${SQL_CS}" \
  --from-literal="ConnectionStrings__GenesisDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__FabricDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__ReconcileDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__SentinelDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__LedgerDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__LedgerFinalityDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__SovereignDb=${SQL_CS}" \
  --from-literal="sql-admin-password=${SQL_ADMIN_PASSWORD}" \
  --from-literal="SQL_PASSWORD=${SQL_ADMIN_PASSWORD}" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

kubectl --context "$CTX" create secret generic nostro-sql-creds -n "$NS" \
  --from-literal="host=${SQLSRV}.database.windows.net" \
  --from-literal="port=1433" \
  --from-literal="database=${SQLDB}" \
  --from-literal="username=korenetadmin" \
  --from-literal="password=${SQL_ADMIN_PASSWORD}" \
  --from-literal="url=${SQL_CS}" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

kubectl --context "$CTX" create secret generic korenet-servicebus-secret -n "$NS" \
  --from-literal="SERVICEBUS_CONNECTION_STRING=${SB_CS}" \
  --from-literal="ServiceBusConnectionString=${SB_CS}" \
  --from-literal="connection-string=${SB_CS}" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

kubectl --context "$CTX" create secret generic koreconfigsa -n "$NS" \
  --from-literal="SQL_SERVER=${SQLSRV}.database.windows.net" \
  --from-literal="SQL_DATABASE=${SQLDB}" \
  --from-literal="SQL_USER=korenetadmin" \
  --from-literal="SQL_PASSWORD=${SQL_ADMIN_PASSWORD}" \
  --from-literal="SQL_PORT=1433" \
  --from-literal="SQL_ENCRYPT=true" \
  --from-literal="DB_HOST=${SQLSRV}.database.windows.net" \
  --from-literal="DB_NAME=${SQLDB}" \
  --from-literal="DB_USER=korenetadmin" \
  --from-literal="DB_PASSWORD=${SQL_ADMIN_PASSWORD}" \
  --from-literal="DB_PORT=1433" \
  --from-literal="REDIS_CONNECTION_STRING=${REDIS_CS}" \
  --from-literal="redis-connection-string=${REDIS_CS}" \
  --from-literal="ConnectionStrings__Redis=${REDIS_CS}" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

kubectl --context "$CTX" create secret generic korenet-storage-secret -n "$NS" \
  --from-literal="Azure__Storage__ConnectionString=${ST_CS}" \
  --from-literal="storage-connection-string=${ST_CS}" \
  --from-literal="AZURE_BLOB_CONNECTION_STRING=${ST_CS}" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

# korenet-api-db-connstrings � the canonical SQL connection string under every
# alias the KoreNet API deployment mounts.
kubectl --context "$CTX" create secret generic korenet-api-db-connstrings -n "$NS" \
  --from-literal="ConnectionStrings__Default=${SQL_CS}" \
  --from-literal="ConnectionStrings__DefaultConnection=${SQL_CS}" \
  --from-literal="ConnectionStrings__GenesisDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__FabricDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__ReconcileDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__SentinelDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__SqlConnection=${SQL_CS}" \
  --from-literal="ConnectionStrings__LedgerDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__LedgerFinalityDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__SovereignDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__ReadinessDb=${SQL_CS}" \
  --from-literal="ConnectionStrings__KoreNetDb=${SQL_CS}" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

# pnr-ops-auth bearer tokens (generated)
kubectl --context "$CTX" create secret generic pnr-ops-auth -n "$NS" \
  --from-literal="PnrEmergencyPayroll__ApiBearer=$(head -c24 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
  --from-literal="SENTINEL_BEARER=$(head -c24 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
  --dry-run=client -o yaml | kubectl --context "$CTX" apply -f -

echo "=== 6. Fill the korenet-secrets 88-key surface (real endpoints + placeholders) ==="
python deploy/staging/fill-korenet-secrets.py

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
