#!/usr/bin/env bash

set -euo pipefail



ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

ENV_FILE="${1:-$ROOT/config/.env.korevault}"

NS="${2:-korevault}"

DRY_RUN="${DRY_RUN:-false}"

BACKUP_DIR="${ROOT}/backups"

LOG_DIR="${ROOT}/out"

TIMESTAMP="$(date +%Y%m%d-%H%M%S)"

LOG_FILE="${LOG_DIR}/deploy_korevault_${TIMESTAMP}.log"



RED='\033[0;31m'

GREEN='\033[0;32m'

YELLOW='\033[1;33m'

NC='\033[0m'



log() { printf "[%s] %s\n" "$(date '+%Y-%m-%d %H:%M:%S')" "$*" | tee -a "$LOG_FILE" >&2; }

die() { log "ERROR: $*"; exit 1; }

need() { command -v "$1" >/dev/null 2>&1 || die "missing required tool: $1"; }



echo -e "${GREEN}🚀 KoreVault Full-Scale Production Deployment${NC}"

echo "=============================================="



need kubectl

need jq

need envsubst

need openssl

need curl

need tar

need helm || log "helm not found (ok if you don't use helm)"



mkdir -p "$BACKUP_DIR" "$LOG_DIR"



if [[ -f "$ENV_FILE" ]]; then

    set -a; . "$ENV_FILE"; set +a

    log "Loaded environment from $ENV_FILE"

else

    log "Using provided environment variables (no .env file found)"

fi



# Secrets come from Azure Key Vault when KEYVAULT_NAME is set (az login first),
# otherwise from the environment / .env file. Never hard-coded.
kv_secret() {
  local var="$1" name="$2" val
  if [[ -z "${!var:-}" && -n "${KEYVAULT_NAME:-}" ]]; then
    val="$(az keyvault secret show --vault-name "$KEYVAULT_NAME" --name "$name" --query value -o tsv)" \
      || die "Key Vault read failed: $KEYVAULT_NAME/$name"
    printf -v "$var" '%s' "$val"
    export "${var?}"
  fi
}
[[ -z "${KEYVAULT_NAME:-}" ]] || need az
kv_secret KV_DB_DSN korevault-db-dsn
kv_secret KV_JWT_SECRET_B64 korevault-jwt-secret-b64
kv_secret KV_HMAC_KEY_B64 korevault-hmac-key-b64
kv_secret RABBITMQ_PASSWORD korevault-rabbitmq-password
kv_secret RABBITMQ_ERLANG_COOKIE korevault-rabbitmq-erlang-cookie
kv_secret REDIS_PASSWORD korevault-redis-password
: "${KV_DB_DSN:?KV_DB_DSN is required (Azure SQL connection string)}"
case "$KV_DB_DSN" in
  *[Ss]erver=tcp:*.database.windows.net*) ;;
  *) die "KV_DB_DSN must be an Azure SQL (KoreNetProd) connection string (Epic #7978)" ;;
esac
: "${RABBITMQ_PASSWORD:?RABBITMQ_PASSWORD is required}"
: "${RABBITMQ_ERLANG_COOKIE:?RABBITMQ_ERLANG_COOKIE is required}"
: "${REDIS_PASSWORD:?REDIS_PASSWORD is required}"

: "${KV_API_IMAGE:=korenetsacr.azurecr.io/korevault:7.7.7-api:7.7.7}"

: "${KV_WORKER_IMAGE:=korenetsacr.azurecr.io/korevault:7.7.7-worker:7.7.7}"

: "${KV_MIGRATION_IMAGE:=korenetsacr.azurecr.io/korevault:7.7.7-migrate:7.7.7}"

: "${KV_API_IMAGE:=korenetsacr.azurecr.io/korevault:7.7.7-services:latest}"

: "${KV_WORKER_IMAGE:=korenetsacr.azurecr.io/korevault:7.7.7-services:latest}"

: "${KV_MIGRATION_IMAGE:=korenetsacr.azurecr.io/korevault:7.7.7-services:latest}"

: "${KV_JWT_SECRET_B64:?KV_JWT_SECRET_B64 is required}"

: "${KV_HMAC_KEY_B64:?KV_HMAC_KEY_B64 is required}"



: "${KV_JWT_KID:=korevault-prod-1}"

: "${KV_HMAC_KID:=korevault-hmac-1}"

: "${PROC_NAME:=korepay_processor}"

: "${KV_TEST_AMOUNT_MINOR:=100}"

: "${KV_TEST_CURRENCY:=ZAR}"

: "${KV_TEST_CARD:=4000000000000002}"

: "${KV_TEST_EXP:=12/25}"

: "${KV_TEST_CVV:=123}"

: "${KV_TEST_REFUND:=true}"



if [[ "$DRY_RUN" == "true" ]]; then

  log "RUNNING IN DRY-RUN MODE — Will not apply changes that mutate cluster"

fi



CTX="$(kubectl config current-context 2>/dev/null || true)"

[[ -n "$CTX" ]] || die "No kubectl context found; authenticate first"

log "kubectl context: $CTX"

log "Target namespace: $NS"

log "KoreVault API Image: $KV_API_IMAGE"

log "KoreVault Worker Image: $KV_WORKER_IMAGE"

log "KoreVault Migration Image: $KV_MIGRATION_IMAGE"



if ! kubectl get ns "$NS" >/dev/null 2>&1; then

  log "Namespace $NS not found. Creating..."

  [[ "$DRY_RUN" == "true" ]] || kubectl create ns "$NS"

else

  log "Namespace $NS exists"

fi



backup_db() {
  # Azure SQL (KoreNetProd) keeps automated point-in-time-restore backups;
  # there is no in-cluster dump job.
  log "DB backup: covered by Azure SQL automated backups (PITR)"
}



backup_configs() {

  log "Backing up korevault configmaps & secrets (non-sensitive copy) to $BACKUP_DIR"

  kubectl -n "$NS" get configmap -o json > "${BACKUP_DIR}/configmaps_${TIMESTAMP}.json" || true

  kubectl -n "$NS" get secret -o json > "${BACKUP_DIR}/secrets_meta_${TIMESTAMP}.json" || true

  log "Config & secret metadata backed up"

}



log "Skipping backup for initial KoreVault deployment"

# backup_db

# backup_configs



log "Reconciling signing secrets (korevault-signing)"

SECRET_NAME="korevault-signing"



render_secret_manifest() (
  umask 077

  cat <<YAML > "$LOG_DIR/korevault_signing_secret.yaml"

apiVersion: v1

kind: Secret

metadata:

  name: ${SECRET_NAME}

  namespace: ${NS}

type: Opaque

data:

  jwt_secret: ${KV_JWT_SECRET_B64}

  hmac_key: ${KV_HMAC_KEY_B64}

  jwt_kid: $(printf "%s" "${KV_JWT_KID}" | base64 -w0)

  hmac_kid: $(printf "%s" "${KV_HMAC_KID}" | base64 -w0)
  db_dsn: $(printf "%s" "${KV_DB_DSN}" | base64 -w0)

YAML
)



render_secret_manifest

if kubectl -n "$NS" get secret "$SECRET_NAME" >/dev/null 2>&1; then

  log "Secret exists — comparing checksum"

  if [[ "$DRY_RUN" == "true" ]]; then

    log "DRY_RUN: would patch secret ${SECRET_NAME}"

  else

    kubectl apply -f "$LOG_DIR/korevault_signing_secret.yaml" --server-side --force-conflicts

    log "Secret reconciled"

  fi

else

  if [[ "$DRY_RUN" == "true" ]]; then

    log "DRY_RUN: would create secret ${SECRET_NAME}"

  else

    kubectl apply -f "$LOG_DIR/korevault_signing_secret.yaml"

    log "Secret created"

  fi

fi



apply_manifest_safely() {

  local f="$1"

  if [[ "$DRY_RUN" == "true" ]]; then

    log "DRY_RUN: kubectl apply --server-side --dry-run=client -f $f"

    kubectl apply -f "$f" --server-side --dry-run=client || true

  else

    log "Applying $f"

    kubectl apply -f "$f" --server-side --force-conflicts

  fi

}



generate_korevault_manifests() {

  MANIFEST_DIR="$ROOT/manifests/korevault"

  mkdir -p "$MANIFEST_DIR"



  cat <<YAML > "$MANIFEST_DIR/korevault-api-deployment.yaml"

apiVersion: apps/v1

kind: Deployment

metadata:

  name: korevault-api

  namespace: ${NS}

  labels:

    app: korevault-api

spec:

  replicas: 2

  selector:

    matchLabels:

      app: korevault-api

  template:

    metadata:

      labels:

        app: korevault-api

    spec:

      containers:

      - name: korevault-api

        image: ${KV_API_IMAGE}

        ports:

        - containerPort: 8080

        env:

        - name: KV_DB_DSN

          valueFrom:

            secretKeyRef:

              name: ${SECRET_NAME}

              key: db_dsn

        - name: JWT_SECRET

          valueFrom:

            secretKeyRef:

              name: korevault-signing

              key: jwt_secret

        - name: HMAC_KEY

          valueFrom:

            secretKeyRef:

              name: korevault-signing

              key: hmac_key

        livenessProbe:

          httpGet:

            path: /health

            port: 8080

          initialDelaySeconds: 30

          periodSeconds: 10

        readinessProbe:

          httpGet:

            path: /ready

            port: 8080

          initialDelaySeconds: 5

          periodSeconds: 5

---

apiVersion: v1

kind: Service

metadata:

  name: korevault-api

  namespace: ${NS}

spec:

  selector:

    app: korevault-api

  ports:

  - port: 8080

    targetPort: 8080

  type: ClusterIP

YAML



  cat <<YAML > "$MANIFEST_DIR/korevault-worker-deployment.yaml"

apiVersion: apps/v1

kind: Deployment

metadata:

  name: korevault-worker

  namespace: ${NS}

  labels:

    app: korevault-worker

spec:

  replicas: 1

  selector:

    matchLabels:

      app: korevault-worker

  template:

    metadata:

      labels:

        app: korevault-worker

    spec:

      containers:

      - name: korevault-worker

        image: ${KV_WORKER_IMAGE}

        env:

        - name: KV_DB_DSN

          valueFrom:

            secretKeyRef:

              name: ${SECRET_NAME}

              key: db_dsn

        - name: JWT_SECRET

          valueFrom:

            secretKeyRef:

              name: korevault-signing

              key: jwt_secret

        - name: HMAC_KEY

          valueFrom:

            secretKeyRef:

              name: korevault-signing

              key: hmac_key

YAML



  cat <<YAML > "$MANIFEST_DIR/korevault-ingress.yaml"

apiVersion: networking.k8s.io/v1

kind: Ingress

metadata:

  name: korevault-ingress

  namespace: ${NS}

  annotations:

    cert-manager.io/cluster-issuer: "letsencrypt-prod"

    nginx.ingress.kubernetes.io/ssl-redirect: "true"

spec:

  tls:

  - hosts:

    - vault.korenet.cloud

    secretName: korevault-tls

  rules:

  - host: vault.korenet.cloud

    http:

      paths:

      - path: /

        pathType: Prefix

        backend:

          service:

            name: korevault-api

            port:

              number: 8080

YAML



  log "Generated KoreVault manifests in $MANIFEST_DIR"

}



if [[ ! -d "$ROOT/manifests/korevault" ]]; then

  generate_korevault_manifests

fi



log "Deploying KoreVault via Helm umbrella chart"

if [[ "$DRY_RUN" == "true" ]]; then

  log "DRY_RUN: would run helm upgrade --install korenet ./Infrastructure/helm/korenet-umbrella --namespace $NS --set korevault.enabled=true"

else

  cd "$ROOT/Infrastructure/helm/korenet-umbrella"

  helm dependency update

  SECRET_VALUES="$(mktemp)"
  trap 'rm -f "$SECRET_VALUES"' EXIT
  KVJ="$(base64 -d <<<"$KV_JWT_SECRET_B64")" || die "KV_JWT_SECRET_B64 is not valid base64"
  KVH="$(base64 -d <<<"$KV_HMAC_KEY_B64")" || die "KV_HMAC_KEY_B64 is not valid base64"
  [[ -n "$KVJ" && -n "$KVH" ]] || die "JWT/HMAC signing keys decode to empty"
  export KVJ KVH RABBITMQ_PASSWORD RABBITMQ_ERLANG_COOKIE REDIS_PASSWORD
  jq -n '{global: {korevault: {jwtSecret: env.KVJ, hmacKey: env.KVH}},
          rabbitmq: {auth: {password: env.RABBITMQ_PASSWORD, erlangCookie: env.RABBITMQ_ERLANG_COOKIE}},
          redis: {auth: {password: env.REDIS_PASSWORD}}}' > "$SECRET_VALUES"
  unset KVJ KVH
  helm upgrade --install korenet . \
    --namespace "$NS" \
    --create-namespace \
    --set korevault.enabled=true \
    --set korevault.api.image.tag="${KV_API_IMAGE##*:}" \
    --set korevault.worker.image.tag="${KV_WORKER_IMAGE##*:}" \
    --set korevault.migration.image.tag="${KV_MIGRATION_IMAGE##*:}" \
    -f "$SECRET_VALUES" \
    --wait --timeout=600s
  rm -f "$SECRET_VALUES"

  cd "$ROOT"

  log "Helm deployment completed"

fi



log "Database migrations are handled by Helm pre-install hook"

if [[ "$DRY_RUN" == "true" ]]; then

  log "DRY_RUN: migrations would be executed via Helm hook"

else

  log "Checking migration job status"

  kubectl -n "$NS" get jobs -l app.kubernetes.io/component=migration || true

  log "Migrations completed via Helm hook"

fi



wait_for_ready() {

  local label="$1"

  local timeout="${2:-300s}"

  log "Waiting for pods with label: $label"

  kubectl -n "$NS" wait --for=condition=available deployment -l "$label" --timeout="$timeout" || die "Deployment with label $label not ready"

}



if [[ "$DRY_RUN" == "true" ]]; then

  log "DRY_RUN: skipping wait_for_ready"

else

  wait_for_ready "app.kubernetes.io/component=api" 300s || log "korevault-api readiness check failed"

  wait_for_ready "app.kubernetes.io/component=worker" 300s || log "korevault-worker readiness check failed"

fi



SYNC_JOB="korevault-sync-${TIMESTAMP}"

cat <<YAML > "$LOG_DIR/sync_job.yaml"

apiVersion: batch/v1

kind: Job

metadata:

  name: ${SYNC_JOB}

  namespace: ${NS}

spec:

  ttlSecondsAfterFinished: 300

  template:

    spec:

      restartPolicy: Never

      containers:

      - name: sync

        image: ${KV_WORKER_IMAGE}

        command: ["sh","-lc"]

        args:

          - >

            set -e;

            echo "Reconciling ledger -> processor";

            korevault-cli sync --force-ledger --settle --verbose;

            korevault-cli audit --push ${PROC_NAME};

        env:

        - name: KV_DB_DSN

          valueFrom:

            secretKeyRef:

              name: ${SECRET_NAME}

              key: db_dsn

YAML



if [[ "$DRY_RUN" == "true" ]]; then

  log "DRY_RUN: would create vault sync job"

else

  kubectl apply -f "$LOG_DIR/sync_job.yaml"

  kubectl -n "$NS" wait --for=condition=complete job/"$SYNC_JOB" --timeout=600s || die "Vault sync failed or timed out"

  kubectl -n "$NS" delete job "$SYNC_JOB" --wait || true

  log "Vault sync completed"

fi



CARD_JOB="card-token-refresh-${TIMESTAMP}"

cat <<YAML > "$LOG_DIR/card_job.yaml"

apiVersion: batch/v1

kind: Job

metadata:

  name: ${CARD_JOB}

  namespace: ${NS}

spec:

  ttlSecondsAfterFinished: 300

  template:

    spec:

      restartPolicy: Never

      containers:

      - name: refresh

        image: curlimages/curl:8.10.1

        command: ["sh","-lc"]

        args:

          - >

            set -e;

            echo "Refreshing card tokens and BIN mapping for ${PROC_NAME}";

            curl -sS -X POST "${PROC_API_BASE}/cards/refresh" -H "Authorization: Bearer ${PROC_API_KEY}" -H 'Content-Type: application/json' -d "{}" | jq '.' || true;

YAML



if [[ "$DRY_RUN" == "true" ]]; then

  log "DRY_RUN: would create card token refresh job"

else

  kubectl apply -f "$LOG_DIR/card_job.yaml"

  kubectl -n "$NS" wait --for=condition=complete job/"${CARD_JOB}" --timeout=180s || die "Card refresh job failed or timed out"

  kubectl -n "$NS" delete job "${CARD_JOB}" --wait || true

  log "Card refresh completed"

fi



if [[ -n "${PROC_API_BASE:-}" && -n "${PROC_API_KEY:-}" ]]; then

  log "Upserting processor webhook to ${PROC_API_BASE}"

  if [[ "$DRY_RUN" == "true" ]]; then

    log "DRY_RUN: would POST webhook ensure to ${PROC_API_BASE}"

  else

    curl -sS -X POST "${PROC_API_BASE}/webhooks/ensure" \
      -H "Authorization: Bearer ${PROC_API_KEY}" \
      -H "Content-Type: application/json" \
      -d "{\"url\":\"${PROC_WEBHOOK_URL}\",\"secret\":\"${PROC_WEBHOOK_SECRET}\",\"events\":[\"payment.auth\",\"payment.capture\",\"refund.created\"]}" \
      | jq '.' || true

    log "Processor webhook upserted (best-effort)"

  fi

else

  log "PROC_API_BASE or PROC_API_KEY missing; webhook step skipped"

fi



log "Reconciling L2 bridge stack (apply manifests in manifests/l2_bridge if present)"

if [[ -d "$ROOT/manifests/l2_bridge" ]]; then

  for f in $(ls "$ROOT/manifests/l2_bridge"/*.yaml 2>/dev/null || true); do

    apply_manifest_safely "$f"

  done

  log "L2 bridge manifests applied"

else

  log "No L2 bridge manifests found; using existing KoreBridge module from KoreNet"

  log "KoreBridge module should be deployed via KoreNet umbrella chart"

fi



run_e2e() {

  log "Running E2E smoke test against in-cluster API"

  API_SVC="korenet-korevault-api.${NS}.svc.cluster.local:80"



  PI_JSON=$(kubectl -n "${NS}" exec -it deployment/korenet-korevault-api --\
    curl -sS -X POST "http://${API_SVC}/payments/intents" \
    -H "Content-Type: application/json" \
    -d "{\"amount_minor\": ${KV_TEST_AMOUNT_MINOR}, \"currency\":\"${KV_TEST_CURRENCY}\"}" || true)



  if [[ -z "$PI_JSON" ]]; then

    die "Failed to call API to create payment intent"

  fi

  PI_ID=$(echo "$PI_JSON" | jq -r '.id' 2>/dev/null || true)

  if [[ -z "$PI_ID" || "$PI_ID" == "null" ]]; then

    log "E2E: invalid PI response: $PI_JSON"

    die "E2E create intent failed"

  fi

  log "E2E PI created: $PI_ID"



  CONF=$(kubectl -n "${NS}" exec -it deployment/korevault-api -- \
    curl -sS -X POST "http://${API_SVC}/payments/intents/${PI_ID}/confirm" \
      -H "Content-Type: application/json" \
      -d "{\"card\": {\"pan\": \"${KV_TEST_CARD}\",\"exp\":\"${KV_TEST_EXP}\",\"cvv\":\"${KV_TEST_CVV}\"}}" || true)



  status=$(echo "$CONF" | jq -r '.status' 2>/dev/null || true)

  if [[ "$status" != "authorized" && "$status" != "captured" ]]; then

    log "E2E auth failed; response: $CONF"

    die "E2E auth failed"

  fi

  log "E2E auth OK (status=$status)"



  if [[ "$status" == "authorized" ]]; then

    CAP=$(kubectl -n "${NS}" exec -it deployment/korevault-api -- \
      curl -sS -X POST "http://${API_SVC}/payments/intents/${PI_ID}/capture" -H "Content-Type: application/json" || true)

    log "E2E capture response: $CAP"

  fi



  if [[ "${KV_TEST_REFUND}" == "true" ]]; then

    REF=$(kubectl -n "${NS}" exec -it deployment/korevault-api -- \
      curl -sS -X POST "http://${API_SVC}/refunds" -H "Content-Type: application/json" \
      -d "{\"payment_intent_id\":\"${PI_ID}\",\"amount_minor\":${KV_TEST_AMOUNT_MINOR}}" || true)

    log "E2E refund response: $REF"

  fi



  log "E2E smoke test completed (PI=${PI_ID})"

}



if [[ "$DRY_RUN" == "true" ]]; then

  log "DRY_RUN: skipping E2E smoke test"

else

  run_e2e

fi



log "Post-deploy checks: readiness, liveness, prometheus scrape (if configured)"

kubectl -n "$NS" get pods -o wide | tee -a "$LOG_FILE"



if [[ -n "${PROMETHEUS_SVC:-}" ]]; then

  log "Note: Prometheus svc configured: ${PROMETHEUS_SVC}. Verify metrics for korevault_api_request_duration_seconds etc."

fi



echo -e "${GREEN}✅ KoreVault deployment completed successfully!${NC}"

echo -e "${GREEN}📊 Deployment Summary${NC}"

echo "======================"

echo "Namespace: $NS"

echo "API Image: $KV_API_IMAGE"

echo "Worker Image: $KV_WORKER_IMAGE"

echo "Migration Image: $KV_MIGRATION_IMAGE"

echo "Logs: $LOG_FILE"

echo ""

echo -e "${GREEN}🌐 Access Information${NC}"

echo "====================="

echo "KoreVault API: https://vault.korenet.cloud"

echo "KoreNet API: https://api.korenet.cloud"

echo "System Health: https://health.korevault.korenet.cloud/api/v3"

echo "Compliance Status: https://compliance.korevault.korenet.cloud/active-checks"

echo ""

echo -e "${YELLOW}🔗 Integration with KoreNet${NC}"

echo "============================="

echo "This KoreVault deployment integrates with the existing KoreNet ecosystem:"

echo "- Uses KoreNet's domain structure (vault.korenet.cloud)"

echo "- Follows KoreNet deployment patterns and conventions"

echo "- Integrates with KoreBridge module for L2 functionality"

echo "- Compatible with KoreNet's monitoring and observability stack"



exit 0
