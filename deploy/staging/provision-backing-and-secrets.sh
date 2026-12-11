#!/usr/bin/env bash
set -euo pipefail

# Provision REAL staging backing services (Azure SQL, Azure Service Bus,
# Azure Cache for Redis, Storage) in korenet-staging / eastus2 and write every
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

# Merge secret keys instead of replacing the whole Secret data map. A plain
# `kubectl apply` of a freshly created Secret drops unrelated pre-existing keys.
apply_secret_merge() {
  local name="$1"
  shift
  local tmp=".korenet-secret-merge.$$.json"
  kubectl --context "$CTX" create secret generic "$name" -n "$NS" "$@" \
    --dry-run=client -o json > "$tmp"
  python - "$CTX" "$NS" "$name" "$tmp" <<'PY'
import json
import subprocess
import sys

ctx, ns, name, path = sys.argv[1:]
with open(path, encoding="utf-8") as fh:
    new = json.load(fh)
get = subprocess.run(
    ["kubectl", "--context", ctx, "get", "secret", name, "-n", ns, "-o", "json"],
    capture_output=True,
)
if get.returncode != 0:
    subprocess.run(
        ["kubectl", "--context", ctx, "apply", "-f", "-"],
        input=json.dumps(new).encode(),
        check=True,
        capture_output=True,
    )
else:
    data = json.loads(get.stdout.decode()).get("data", {}) or {}
    data.update(new.get("data", {}) or {})
    patch = json.dumps({"data": data})
    subprocess.run(
        [
            "kubectl", "--context", ctx, "patch", "secret", name, "-n", ns,
            "--type=merge", "-p", patch,
        ],
        check=True,
        capture_output=True,
    )
PY
  rm -f "$tmp"
}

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
  # Reuse the password already published to the staging cluster. Rotating it on
  # every idempotent provisioning run would unnecessarily invalidate every live
  # SQL connection until all pods restart. Set ROTATE_SQL_ADMIN_PASSWORD=true to
  # force a deliberate rotation.
  SQL_ADMIN_PASSWORD="$(kubectl --context "$CTX" get secret korenet-sql-secret -n "$NS" \
    -o jsonpath='{.data.sql-admin-password}' 2>/dev/null | base64 -d 2>/dev/null || true)"
  if [ "${ROTATE_SQL_ADMIN_PASSWORD:-false}" = "true" ] || [ -z "$SQL_ADMIN_PASSWORD" ]; then
    SQL_ADMIN_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
    az sql server update -g "$RG" -n "$SQLSRV" \
      --admin-password "$SQL_ADMIN_PASSWORD" --output none
  fi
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
apply_secret_merge korenet-sql-secret \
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
  --from-literal="SQL_PASSWORD=${SQL_ADMIN_PASSWORD}"

apply_secret_merge nostro-sql-creds \
  --from-literal="host=${SQLSRV}.database.windows.net" \
  --from-literal="port=1433" \
  --from-literal="database=${SQLDB}" \
  --from-literal="username=korenetadmin" \
  --from-literal="password=${SQL_ADMIN_PASSWORD}" \
  --from-literal="url=${SQL_CS}"

apply_secret_merge korenet-servicebus-secret \
  --from-literal="SERVICEBUS_CONNECTION_STRING=${SB_CS}" \
  --from-literal="ServiceBusConnectionString=${SB_CS}" \
  --from-literal="connection-string=${SB_CS}"

echo "==> mirroring Service Bus entity topology metadata into $SB"
# The staging namespace starts empty. Mirror queue/topic/subscription metadata only
# (never messages) so consumers do not fail with MessagingEntityNotFound. Set
# MIRROR_PROD_SERVICEBUS_TOPOLOGY=false for a minimal smoke namespace.
if [ "${MIRROR_PROD_SERVICEBUS_TOPOLOGY:-true}" != "false" ]; then
  python deploy/staging/mirror-servicebus-topology.py \
    --target-resource-group "$RG" --target-namespace "$SB" || true
fi

apply_secret_merge koreconfigsa \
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
  --from-literal="ConnectionStrings__Redis=${REDIS_CS}"

apply_secret_merge korenet-storage-secret \
  --from-literal="Azure__Storage__ConnectionString=${ST_CS}" \
  --from-literal="storage-connection-string=${ST_CS}" \
  --from-literal="AZURE_BLOB_CONNECTION_STRING=${ST_CS}" \
  --from-literal="AZURE_STORAGE_CONNECTION_STRING=${ST_CS}"

# korenet-api-db-connstrings � the canonical SQL connection string under every
# alias the KoreNet API deployment mounts.
apply_secret_merge korenet-api-db-connstrings \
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
  --from-literal="ConnectionStrings__KoreNetDb=${SQL_CS}"

# pnr-ops-auth bearer tokens (generated)
apply_secret_merge pnr-ops-auth \
  --from-literal="PnrEmergencyPayroll__ApiBearer=$(head -c24 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
  --from-literal="SENTINEL_BEARER=$(head -c24 /dev/urandom | od -An -tx1 | tr -d ' \n')"

echo "=== 6. Staging workload identity for korenet-api ==="
WI_NAME="${STAGING_WORKLOAD_IDENTITY_NAME:-id-korenet-api-staging}"
if ! az identity show -g "$RG" -n "$WI_NAME" >/dev/null 2>&1; then
  az identity create -g "$RG" -n "$WI_NAME" -l "$LOC" --output none
fi
WI_CLIENT_ID="$(az identity show -g "$RG" -n "$WI_NAME" --query clientId -o tsv)"
OIDC_ISSUER="$(az aks show -g "$RG" -n "$CTX" --query oidcIssuerProfile.issuerUrl -o tsv)"
if ! az identity federated-credential show --name fc-korenet-api-staging \
    --identity-name "$WI_NAME" --resource-group "$RG" >/dev/null 2>&1; then
  az identity federated-credential create --name fc-korenet-api-staging \
    --identity-name "$WI_NAME" --resource-group "$RG" \
    --issuer "$OIDC_ISSUER" \
    --subject "system:serviceaccount:${NS}:korenet-deploy" \
    --audiences api://AzureADTokenExchange --output none
fi
export STAGING_WORKLOAD_IDENTITY_CLIENT_ID="$WI_CLIENT_ID"

echo "=== 7. Fill the korenet-secrets 88-key surface (real endpoints + placeholders) ==="
python deploy/staging/fill-korenet-secrets.py

# Ensure the canonical Azure SQL keys in korenet-secrets are authoritative after
# the filler merges its broader key surface. The patch body is passed via a
# process-substitution file so the value is not exposed in the process list.
SQL_CS_B64="$(printf '%s' "$SQL_CS" | base64 | tr -d '
')"
kubectl --context "$CTX" patch secret korenet-secrets -n "$NS" --type=merge   --patch-file <(printf '{"data":{"sql-connection-string":"%s","KORENET_SQL_CONNECTION_STRING":"%s"}}'     "$SQL_CS_B64" "$SQL_CS_B64")

echo "=== 7b. Purge copied production backing endpoints and repair secret drift ==="
python deploy/staging/remediate-backing-secret-drift.py

echo "=== 7c. Apply idempotent staging SQL compatibility migrations ==="
python deploy/staging/apply-staging-sql-migrations.py ||   echo "WARNING: SQL compatibility migrations could not be applied from this host; apply them before workload validation"

echo "=== 8. Create korenet-deploy SA + placeholder fleet manifest configmaps ==="
kubectl --context "$CTX" create serviceaccount korenet-deploy -n "$NS" 2>/dev/null || true
kubectl --context "$CTX" annotate serviceaccount korenet-deploy -n "$NS" \
  azure.workload.identity/client-id="$WI_CLIENT_ID" --overwrite
for i in 1 2 3 4 5; do
  kubectl --context "$CTX" create configmap "fleet-agent-manifests-$i" -n "$NS" \
    --from-literal="placeholder=staging" --dry-run=client -o yaml \
    | kubectl --context "$CTX" apply -f -
done

echo "=== 9. Scale up the .NET core ==="
for d in korenet-api atomic-settlement; do
  kubectl --context "$CTX" scale deploy "$d" -n "$NS" --replicas=1 || true
done
kubectl --context "$CTX" patch deploy korenet-api -n "$NS" --type=strategic \
  --patch '{"spec":{"template":{"metadata":{"labels":{"azure.workload.identity/use":"true"}}}}}' || true

echo "=== 9. auth: staging runtime correction ==="
# The staging auth image is flattened at /app and already carries gunicorn.
# Launching it from /app/services/auth-dashboard fails before Flask starts; the
# deployment also needs the shared portal session secret or korenet_auth correctly
# refuses to start. Keep the broken african-ai sidecar neutralised in staging.
cat > /tmp/auth_staging_patch.json <<'JSON'
{"spec":{"template":{"spec":{"containers":[
 {"name":"auth","command":["sh","-c","cd /app && exec python -m gunicorn --bind 0.0.0.0:8080 --workers 2 --timeout 60 --access-logfile - app:app"],"envFrom":[{"secretRef":{"name":"korenet-servicebus-secret"}},{"secretRef":{"name":"korenet-portal-auth"}}]},
 {"name":"african-ai-sidecar","command":["sh","-c","echo sidecar-image-broken-in-staging; sleep infinity"],"readinessProbe":null,"livenessProbe":null,"startupProbe":null}
]}}}}
JSON
kubectl --context "$CTX" patch deploy auth -n "$NS" --type=strategic --patch-file /tmp/auth_staging_patch.json || true
kubectl --context "$CTX" scale deploy auth -n "$NS" --replicas=1 || true

echo ""
echo "Done. Verify:"
echo "  kubectl --context $CTX get pods -n $NS | grep -E 'korenet-api|atomic-settlement|settlement|ull|benjii-prime|fastapi|auth'"
echo ""
echo "NOTE: the auth step above is a STAGING RUNTIME CORRECTION for the flattened"
echo "auth image layout and required shared session-secret injection. The african-ai"
echo "sidecar remains neutralised because that separate image is not functional in staging."
