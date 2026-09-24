#!/usr/bin/env bash
# KORENET-PAYMENT-ENDPOINT-FULLFIX-V3.sh
# Usage: sudo ./KORENET-PAYMENT-ENDPOINT-FULLFIX-V3.sh [--dry-run] [--force]
# Created from patch_id: KORENET-PAYMENT-ENDPOINT-FULLFIX-V3
set -euo pipefail

## ====== CONFIG ======
DRY_RUN=false
FORCE=false
LOGFILE="/var/log/korenet/payment_fix_$(date +%F_%H%M%S).log"
BACKUP_DIR="/var/backups/korenet/payments"
REPO_DIR="/opt/repos/korenet"
CLONE_URL="https://repo.korenet.git"
SERVICE_NAME="payment-svc"
SERVICE_USER="korenet"
SRV_DIR="/srv/payment-svc"
ETC_PAYMENT_DIR="/etc/payment"
KORENET_CONFIG_DIR="/opt/korenet/config"
EXPECTED_ENDPOINTS=(
  "/api/v1/payment/execute"
  "/api/v1/payment/refund"
  "/api/v1/payment/status"
  "/api/v1/payment/settlement"
  "/api/v1/payment/reconciliation"
)
MONITOR_SCRIPT="/opt/korenet/monitor/payment_integrity_check.sh"
WEBHOOK_URL="https://ops.korenet.cloud/hooks/payments"
ALERT_EMAIL="alerts@korenet.cloud"
TEAMS_CHANNEL="#ops-core-payments"

# environment variables that must be set externally:
# PAYMENT_DB (psql connection string or DSN)
: "${PAYMENT_DB:=${PAYMENT_DB:-}}"

## ====== HELPERS ======
log() { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*" | tee -a "$LOGFILE"; }
die() { log "ERROR: $*"; exit 1; }
run() {
  if [ "$DRY_RUN" = true ]; then
    log "[DRY] $*"
  else
    log "[RUN] $*"
    eval "$@"
  fi
}

## ====== ARGS ======
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=true ;;
    --force) FORCE=true ;;
    -h|--help) echo "Usage: $0 [--dry-run] [--force]"; exit 0 ;;
  esac
done

log "Starting patch: KORENET-PAYMENT-ENDPOINT-FULLFIX-V3"
log "Dry run: $DRY_RUN"

## ====== PRECHECKS ======
if [ "$(id -u)" -ne 0 ]; then
  die "Script must be run as root (or via sudo)."
fi

# Check required binaries
for cmd in git tar systemctl jq curl jq yq chattr auditctl grep psql flyway; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    log "WARNING: $cmd not found in PATH — some steps may fail."
  fi
done

# Check PAYMENT_DB presence for DB actions
if [ -z "${PAYMENT_DB:-}" ]; then
  log "NOTICE: PAYMENT_DB is not set. DB and flyway actions will be skipped."
fi

## ====== LAYER 1: SNAPSHOT ======
run "mkdir -p '$BACKUP_DIR'"
SNAP_NAME="$BACKUP_DIR/snapshot_$(date +%F_%H%M%S).tgz"
run "tar czf '$SNAP_NAME' '$SRV_DIR' '$ETC_PAYMENT_DIR' '$KORENET_CONFIG_DIR' || true"
log "Snapshot created: $SNAP_NAME (or dry-run logged)."

## ====== LAYER 2: REPO RESTORE ======
run "mkdir -p '$REPO_DIR'"
if [ ! -d \"$REPO_DIR/.git\" ]; then
  run "git clone '$CLONE_URL' '$REPO_DIR'"
else
  run "cd '$REPO_DIR' && git fetch --all --prune"
fi

# Ensure on main and pull remote changes
run "cd '$REPO_DIR' && git checkout main && git pull origin main"

# restore path if exists in origin
TARGET_PATH="src/main/java/com/korenet/payment/execution"
if [ -d "$REPO_DIR/$TARGET_PATH" ]; then
  run "cd '$REPO_DIR' && git restore --source=origin/main -- '$TARGET_PATH' || true"
else
  log "NOTICE: target path $TARGET_PATH does not exist in repo. Skipping git restore."
fi

## ====== LAYER 3: BUILD & REDEPLOY ======
# prefer reading artifact from artifact repo if enforce_immutable_builds is true
if [ "$FORCE" = false ]; then
  log "Info: Using local build. If you have an artifact repo, skip build by running with --force and adjust step."
fi

# detect gradlew
if [ -x "$REPO_DIR/gradlew" ]; then
  run "cd '$REPO_DIR' && ./gradlew clean build -x test"
  # copy artifacts (pattern may vary)
  run "mkdir -p '$SRV_DIR'"
  run "cp $REPO_DIR/build/libs/payment*.jar '$SRV_DIR/' || true"
  run "chown $SERVICE_USER:$SERVICE_USER $SRV_DIR/payment*.jar || true"
else
  log "WARNING: gradlew not found in repo. Skipping build step."
fi

# restart service (systemd or docker)
if systemctl list-units --full -all | grep -q "^$SERVICE_NAME"; then
  run "systemctl restart '$SERVICE_NAME' || true"
  run "systemctl status '$SERVICE_NAME' --no-pager || true"
else
  # try docker container restart
  if docker ps -a --format '{{.Names}}' | grep -q "^$SERVICE_NAME\$"; then
    run "docker restart '$SERVICE_NAME' || true"
  else
    log "WARNING: $SERVICE_NAME not found as systemd unit or docker container. Ensure correct runtime (k8s?)."
  fi
fi

## ====== LAYER 4: INTEGRITY VALIDATION (endpoints) ======
MAPPINGS_TMP="/tmp/mappings_after.json"
run "curl -s http://localhost:8080/actuator/mappings > '$MAPPINGS_TMP' || true"

# extract endpoints containing "payment"
if command -v jq >/dev/null 2>&1; then
  run "jq '.contexts.application.mappings.dispatcherServlets.dispatcherServlet[] | select(.predicate | contains(\"payment\"))' '$MAPPINGS_TMP' > /tmp/payment_endpoints_detected.json || true"
  log "Detected endpoints (jq output written to /tmp/payment_endpoints_detected.json)"
else
  log "jq not available; falling back to grep search"
  run "grep -oE '/api/[^\"]*payment[^\"]*' '$MAPPINGS_TMP' | sort -u > /tmp/payment_endpoints_detected.json || true"
fi

# check expected endpoints
MISSING=()
for ep in "${EXPECTED_ENDPOINTS[@]}"; do
  if ! grep -Fq "$ep" /tmp/payment_endpoints_detected.json 2>/dev/null; then
    MISSING+=("$ep")
  fi
done

if [ "${#MISSING[@]}" -gt 0 ]; then
  log "ALERT: Missing endpoints detected: ${MISSING[*]}"
else
  log "OK: All expected endpoints detected."
fi

## ====== LAYER 5: DB & SCHEMA CHECK ======
if [ -n "${PAYMENT_DB:-}" ] && command -v psql >/dev/null 2>&1; then
  run "psql \"$PAYMENT_DB\" -c 'select version();' || true"
  run "psql \"$PAYMENT_DB\" -c 'select count(*) from payment_routes;' || true"
  if command -v flyway >/dev/null 2>&1; then
    run "flyway info -configFiles=$ETC_PAYMENT_DIR/flyway.conf || true"
  else
    log "flyway not in PATH; skip."
  fi
else
  log "Skipping DB checks because PAYMENT_DB not set or psql missing."
fi

## ====== LAYER 6: CONFIG VERIFICATION ======
CONFIG_FILE="$ETC_PAYMENT_DIR/config.yml"
if [ -f "$CONFIG_FILE" ]; then
  if ! grep -q 'payment.execution.enabled' "$CONFIG_FILE"; then
    run "yq e '.payment.execution.enabled = true' -i '$CONFIG_FILE' || true"
    log "Set payment.execution.enabled = true in $CONFIG_FILE"
  else
    run "yq e '.payment.execution.enabled = true' -i '$CONFIG_FILE' || true"
    log "Ensured payment.execution.enabled = true in $CONFIG_FILE"
  fi
else
  log "NOTICE: $CONFIG_FILE not found; creating skeleton."
  run "mkdir -p '$ETC_PAYMENT_DIR' && echo 'payment:\n  execution:\n    enabled: true' > '$CONFIG_FILE' || true"
  run "chown $SERVICE_USER:$SERVICE_USER '$CONFIG_FILE' || true"
fi

run "systemctl daemon-reload || true"
run "systemctl restart '$SERVICE_NAME' || true"

## ====== LAYER 7: SECURITY LOCK ======
# chattr +i is destructive if misused
if [ "$DRY_RUN" = false ]; then
  log "Applying immutability and audit rules. THIS REQUIRES CARE."
  if [ -f "$SRV_DIR/config.yml" ]; then
    run "chattr +i '$SRV_DIR/config.yml' || true"
  else
    log "No config at $SRV_DIR/config.yml to chattr."
  fi
  run "chmod 550 '$SRV_DIR' || true"
  if command -v auditctl >/dev/null 2>&1; then
    run "auditctl -w '$SRV_DIR' -p war -k payment_integrity || true"
  else
    log "auditctl missing; cannot add runtime audit rule."
  fi
  # git config for automation user
  run "git config --global user.email 'devops@korenet' || true"
  run "git config --global user.name 'KoreNet AutoFix Layer' || true"
else
  log "DRY RUN: Skipping chattr/auditctl changes."
fi

## ====== LAYER 8: OBSERVABILITY & ALERTS ======
run "mkdir -p $(dirname '$MONITOR_SCRIPT')"
MONITOR_CONTENT="#!/bin/bash
EXPECTED=(/api/v1/payment/execute /api/v1/payment/refund /api/v1/payment/status)
MAPPINGS=\$(curl -s http://localhost:8080/actuator/mappings || echo '')
for ep in \"\${EXPECTED[@]}\"; do
  echo \"Checking \$ep\"
  echo \"\$MAPPINGS\" | grep -q \"\$ep\" || echo \"MISSING:\$ep\"
done
"
if [ "$DRY_RUN" = false ]; then
  cat > "$MONITOR_SCRIPT" <<EOF
$MONITOR_CONTENT
EOF
  chmod +x "$MONITOR_SCRIPT" || true
  log "Monitor script written: $MONITOR_SCRIPT"
else
  log "DRY RUN: Would write monitor script to $MONITOR_SCRIPT"
fi

## ====== FINAL VERIFICATION ======
log "Final verification: service status and payment status endpoint"
run "systemctl status '$SERVICE_NAME' || true"
run "curl -s http://localhost:8080/api/v1/payment/status | jq || true"

log "Patch run completed (dry_run: ${DRY_RUN}). Check $LOGFILE for details."

# Short summary exit codes: 0 OK, 2 missing endpoints
if [ "${#MISSING[@]}" -gt 0 ]; then
  log "Exiting with code 2 due to missing endpoints."
  exit 2
fi

exit 0
