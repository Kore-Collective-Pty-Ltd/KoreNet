#!/usr/bin/env bash

set -Eeuo pipefail

############################################
# KORENET CERTIFICATE INGESTION PIPELINE
# SharePoint Legal -> /opt/korenet/shared -> registry.json
# Error routing -> Azure Service Bus + optional Teams webhook
############################################

###############
# CONFIGURATION
###############
SHAREPOINT_REMOTE="${SHAREPOINT_REMOTE:-sharepoint}"
SHAREPOINT_PATH="${SHAREPOINT_PATH:-Legal}"
LOCAL_DIR="${LOCAL_DIR:-/opt/korenet/shared}"

WORK_DIR="${WORK_DIR:-/opt/korenet}"
REGISTRY_PATH="${REGISTRY_PATH:-$WORK_DIR/registry.json}"
RUN_DIR="${RUN_DIR:-$WORK_DIR/run}"
LOG_DIR="${LOG_DIR:-/var/log/korenet}"
SYNC_LOG="${SYNC_LOG:-$LOG_DIR/korenet-sync.log}"
PIPELINE_LOG="${PIPELINE_LOG:-$LOG_DIR/korenet-pipeline.log}"
FILTERS_FILE="${FILTERS_FILE:-$RUN_DIR/rclone-filters.txt}"
TMP_CERTS_JSON="${TMP_CERTS_JSON:-$RUN_DIR/certificates.jsonl}"
LOCK_FILE="${LOCK_FILE:-$RUN_DIR/korenet-pipeline.lock}"

SB_NAMESPACE="${SB_NAMESPACE:-}"
SB_AUTH_HEADER="${SB_AUTH_HEADER:-}"
SB_COMPLIANCE_TOPIC="${SB_COMPLIANCE_TOPIC:-korenet-compliance-events}"
SB_INFRA_TOPIC="${SB_INFRA_TOPIC:-korenet-infrastructure-errors}"
SB_VAULT_TOPIC="${SB_VAULT_TOPIC:-korenet-vault-errors}"

TEAMS_WEBHOOK_URL="${TEAMS_WEBHOOK_URL:-}"

PFX_PASS="${PFX_PASS:-}"

WARNING_DAYS="${WARNING_DAYS:-30}"
WARNING_SECONDS="$(( WARNING_DAYS * 86400 ))"

RCLONE_DRY_RUN="${RCLONE_DRY_RUN:-false}"
STRICT_PRIVATE_PERMS="${STRICT_PRIVATE_PERMS:-true}"

###############
# PREP
###############
mkdir -p "$WORK_DIR" "$RUN_DIR" "$LOG_DIR" "$LOCAL_DIR"
touch "$PIPELINE_LOG" "$SYNC_LOG"

exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  echo "Another pipeline instance is running. Exiting." | tee -a "$PIPELINE_LOG"
  exit 1
fi

CORRELATION_ID="$(uuidgen 2>/dev/null || cat /proc/sys/kernel/random/uuid)"

timestamp() { date -u +"%Y-%m-%dT%H:%M:%SZ"; }

log() {
  local level="$1"; shift
  local msg="$*"
  printf '%s [%s] %s\n' "$(timestamp)" "$level" "$msg" | tee -a "$PIPELINE_LOG"
}

###############
# EVENTING
###############
servicebus_post() {
  local topic="$1"
  local json="$2"

  if [[ -z "$SB_NAMESPACE" || -z "$SB_AUTH_HEADER" ]]; then
    log "ERROR" "EventBus not configured. Could not send event to topic '$topic'. Payload: $json"
    return 1
  fi

  local url="https://${SB_NAMESPACE}.servicebus.windows.net/${topic}/messages"
  local broker_props
  broker_props="$(jq -cn --arg id "$(uuidgen 2>/dev/null || cat /proc/sys/kernel/random/uuid)" \
    '{"Label":"KoreNetEvent","MessageId":$id}')"

  curl -fsS -X POST "$url" \
    -H "Authorization: ${SB_AUTH_HEADER}" \
    -H "Content-Type: application/json" \
    -H "BrokerProperties: ${broker_props}" \
    --data "$json" >/dev/null
}

teams_post() {
  local title="$1"
  local text="$2"

  [[ -z "$TEAMS_WEBHOOK_URL" ]] && return 0

  local payload
  payload="$(jq -cn --arg title "$title" --arg text "$text" \
    '{"@type":"MessageCard","@context":"http://schema.org/extensions","summary":$title,"themeColor":"d9534f","title":$title,"text":$text}')"

  curl -fsS -X POST "$TEAMS_WEBHOOK_URL" \
    -H "Content-Type: application/json" \
    --data "$payload" >/dev/null
}

# Structured event emission: always includes correlationId + severity + timestamp + source.
# No silent failures — if Service Bus is unreachable the error is logged.
emit_event() {
  local severity="$1"   # INFO | WARNING | HIGH | CRITICAL
  local category="$2"   # compliance | vault | infrastructure
  local event_type="$3"
  local details="$4"    # valid JSON object string

  local topic
  case "$category" in
    compliance)    topic="$SB_COMPLIANCE_TOPIC" ;;
    vault)         topic="$SB_VAULT_TOPIC" ;;
    infrastructure) topic="$SB_INFRA_TOPIC" ;;
    *)             topic="$SB_INFRA_TOPIC" ;;
  esac

  local payload
  payload="$(jq -cn \
    --arg correlationId "$CORRELATION_ID" \
    --arg severity "$severity" \
    --arg source "korenet-cert-pipeline" \
    --arg timestamp "$(timestamp)" \
    --arg eventType "$event_type" \
    --argjson details "$details" \
    '{correlationId:$correlationId,severity:$severity,source:$source,timestamp:$timestamp,eventType:$eventType,details:$details}')"

  log "$severity" "[$event_type] $details"
  servicebus_post "$topic" "$payload" || true
}

emit_error() {
  local category="$1"
  local code="$2"
  local message="$3"
  local extra="${4:-{}}"

  local details
  details="$(jq -cn \
    --arg code "$code" \
    --arg message "$message" \
    --argjson extra "$extra" \
    '{code:$code,message:$message} + $extra')"

  emit_event "HIGH" "$category" "cert.pipeline.error" "$details"
  teams_post "KoreNet Cert Pipeline Error [$code]" "$message" || true
}

###############
# RCLONE FILTER
###############
write_filters() {
  cat > "$FILTERS_FILE" <<'FILTERS'
+ *.pem
+ *.crt
+ *.cer
+ *.pfx
+ *.p12
+ *.der
+ *.key
- *
FILTERS
  log "INFO" "rclone filter written to $FILTERS_FILE"
}

###############
# RCLONE SYNC
###############
rclone_sync() {
  write_filters

  local rclone_flags=(
    "--filter-from=$FILTERS_FILE"
    "--log-file=$SYNC_LOG"
    "--log-level=INFO"
    "--stats=0"
    "--no-traverse"
  )

  [[ "$RCLONE_DRY_RUN" == "true" ]] && rclone_flags+=("--dry-run")
  [[ "$STRICT_PRIVATE_PERMS" == "true" ]] && rclone_flags+=("--no-update-dir-modtime")

  log "INFO" "Starting rclone sync: ${SHAREPOINT_REMOTE}:${SHAREPOINT_PATH} -> $LOCAL_DIR"

  if ! rclone sync "${SHAREPOINT_REMOTE}:${SHAREPOINT_PATH}" "$LOCAL_DIR" \
      "${rclone_flags[@]}" 2>>"$SYNC_LOG"; then
    emit_error "infrastructure" "RCLONE_SYNC_FAILED" \
      "rclone sync from ${SHAREPOINT_REMOTE}:${SHAREPOINT_PATH} failed — check $SYNC_LOG" \
      "$(jq -cn --arg log "$SYNC_LOG" '{sync_log:$log}')"
    return 1
  fi

  log "INFO" "rclone sync completed"

  # Enforce strict permissions on private key files
  if [[ "$STRICT_PRIVATE_PERMS" == "true" ]]; then
    find "$LOCAL_DIR" -name "*.key" -exec chmod 600 {} \;
    find "$LOCAL_DIR" -name "*.pfx" -exec chmod 600 {} \;
    find "$LOCAL_DIR" -name "*.p12" -exec chmod 600 {} \;
  fi
}

###############
# CERT PARSING
###############

# Returns 0 if openssl is available, 1 otherwise
require_openssl() {
  command -v openssl >/dev/null 2>&1 || {
    emit_error "infrastructure" "OPENSSL_MISSING" "openssl not found — cannot parse certificates"
    return 1
  }
}

# Parse a single PEM/DER/CRT/CER file.
# Outputs a JSON object on stdout with cert metadata, or empty string on failure.
parse_pem_cert() {
  local path="$1"
  local now_epoch
  now_epoch="$(date -u +%s)"

  # Try to read as PEM first, fall back to DER
  local text
  if ! text="$(openssl x509 -in "$path" -noout -text 2>/dev/null)"; then
    if ! text="$(openssl x509 -in "$path" -inform DER -noout -text 2>/dev/null)"; then
      return 1
    fi
  fi

  local subject issuer not_before not_after serial_hex fingerprint
  subject="$(openssl x509 -in "$path" -noout -subject 2>/dev/null | sed 's/^subject=//')"
  issuer="$(openssl x509 -in "$path" -noout -issuer 2>/dev/null | sed 's/^issuer=//')"
  not_before="$(openssl x509 -in "$path" -noout -startdate 2>/dev/null | sed 's/^notBefore=//')"
  not_after="$(openssl x509 -in "$path" -noout -enddate 2>/dev/null | sed 's/^notAfter=//')"
  serial_hex="$(openssl x509 -in "$path" -noout -serial 2>/dev/null | sed 's/^serial=//')"
  fingerprint="$(openssl x509 -in "$path" -noout -fingerprint -sha256 2>/dev/null | sed 's/^SHA256 Fingerprint=//')"

  local expiry_epoch
  expiry_epoch="$(date -u -d "$not_after" +%s 2>/dev/null || date -u -j -f "%b %e %H:%M:%S %Y %Z" "$not_after" +%s 2>/dev/null || echo 0)"

  local seconds_until_expiry status
  seconds_until_expiry=$(( expiry_epoch - now_epoch ))

  if (( expiry_epoch == 0 )); then
    status="PARSE_ERROR"
  elif (( seconds_until_expiry < 0 )); then
    status="EXPIRED"
  elif (( seconds_until_expiry < WARNING_SECONDS )); then
    status="EXPIRING_SOON"
  else
    status="VALID"
  fi

  jq -cn \
    --arg path "$path" \
    --arg subject "$subject" \
    --arg issuer "$issuer" \
    --arg not_before "$not_before" \
    --arg not_after "$not_after" \
    --arg serial "$serial_hex" \
    --arg fingerprint "$fingerprint" \
    --arg status "$status" \
    --argjson seconds_until_expiry "$seconds_until_expiry" \
    '{
      path: $path,
      subject: $subject,
      issuer: $issuer,
      not_before: $not_before,
      not_after: $not_after,
      serial: $serial,
      fingerprint: $fingerprint,
      status: $status,
      seconds_until_expiry: $seconds_until_expiry
    }'
}

# Extract certs from a PFX/P12 bundle.
# Writes extracted PEM to a temp file; returns path on stdout.
extract_pfx_certs() {
  local pfx_path="$1"
  local out_pem="${RUN_DIR}/$(basename "$pfx_path").extracted.pem"
  local pass_arg=()

  if [[ -n "$PFX_PASS" ]]; then
    pass_arg=(-passin "pass:${PFX_PASS}")
  else
    pass_arg=(-passin "pass:")
  fi

  # Extract certs only (no private key in output — fail-closed on key exposure)
  if openssl pkcs12 -in "$pfx_path" -nokeys -clcerts \
      "${pass_arg[@]}" -out "$out_pem" 2>/dev/null; then
    echo "$out_pem"
  else
    return 1
  fi
}

###############
# CERT SCAN
###############
scan_certificates() {
  require_openssl || return 1

  : > "$TMP_CERTS_JSON"   # truncate

  local found=0 errors=0

  while IFS= read -r -d '' cert_file; do
    local ext="${cert_file##*.}"
    local record=""

    case "$ext" in
      pem|crt|cer)
        record="$(parse_pem_cert "$cert_file" 2>/dev/null || true)"
        ;;
      der)
        # Rename to force DER decode path in parse_pem_cert
        record="$(parse_pem_cert "$cert_file" 2>/dev/null || true)"
        ;;
      pfx|p12)
        local extracted
        if extracted="$(extract_pfx_certs "$cert_file" 2>/dev/null)"; then
          record="$(parse_pem_cert "$extracted" 2>/dev/null || true)"
          # Enrich with original pfx path
          if [[ -n "$record" ]]; then
            record="$(echo "$record" | jq --arg orig "$cert_file" '. + {source_pfx: $orig}')"
          fi
          rm -f "$extracted"
        else
          record="$(jq -cn --arg path "$cert_file" \
            '{path:$path,status:"PENDING_PFX_PASSWORD",subject:null,issuer:null,not_before:null,not_after:null,serial:null,fingerprint:null,seconds_until_expiry:null}')"
          emit_error "vault" "PFX_PARSE_FAILED" \
            "Could not extract certs from $cert_file — check PFX_PASS or file integrity" \
            "$(jq -cn --arg f "$cert_file" '{file:$f}')"
          (( errors++ )) || true
        fi
        ;;
      key)
        # Private key — inventory presence but do not parse content
        record="$(jq -cn --arg path "$cert_file" \
          '{path:$path,status:"PRIVATE_KEY",subject:null,issuer:null,not_before:null,not_after:null,serial:null,fingerprint:null,seconds_until_expiry:null}')"
        ;;
    esac

    if [[ -n "$record" ]]; then
      echo "$record" >> "$TMP_CERTS_JSON"
      (( found++ )) || true

      # Emit compliance events for expiring/expired certs
      local status
      status="$(echo "$record" | jq -r '.status')"
      case "$status" in
        EXPIRED)
          emit_event "CRITICAL" "compliance" "cert.expired" \
            "$(echo "$record" | jq '{path,subject,not_after,fingerprint}')" ;;
        EXPIRING_SOON)
          emit_event "HIGH" "compliance" "cert.expiring_soon" \
            "$(echo "$record" | jq --argjson days "$WARNING_DAYS" \
               '{path,subject,not_after,fingerprint,warning_days:$days}')" ;;
      esac
    fi

  done < <(find "$LOCAL_DIR" \( \
    -name "*.pem" -o -name "*.crt" -o -name "*.cer" \
    -o -name "*.pfx" -o -name "*.p12" \
    -o -name "*.der" -o -name "*.key" \
  \) -print0 2>/dev/null)

  log "INFO" "Certificate scan complete: found=$found errors=$errors"
  echo "$found"
}

###############
# REGISTRY UPDATE
###############
update_registry() {
  local cert_count="$1"
  local tmp_registry="${REGISTRY_PATH}.tmp.$$"

  # Build registry from scanned certs JSONL
  jq -sn \
    --arg updated_at "$(timestamp)" \
    --arg correlation_id "$CORRELATION_ID" \
    --argjson cert_count "$cert_count" \
    '[inputs] as $certs |
    {
      schema_version: 1,
      updated_at: $updated_at,
      correlation_id: $correlation_id,
      cert_count: $cert_count,
      certificates: $certs,
      summary: {
        valid:           ($certs | map(select(.status == "VALID")) | length),
        expiring_soon:   ($certs | map(select(.status == "EXPIRING_SOON")) | length),
        expired:         ($certs | map(select(.status == "EXPIRED")) | length),
        private_keys:    ($certs | map(select(.status == "PRIVATE_KEY")) | length),
        pending_pfx:     ($certs | map(select(.status == "PENDING_PFX_PASSWORD")) | length),
        parse_errors:    ($certs | map(select(.status == "PARSE_ERROR")) | length)
      }
    }' < "$TMP_CERTS_JSON" > "$tmp_registry"

  # Atomic replace
  mv "$tmp_registry" "$REGISTRY_PATH"
  log "INFO" "Registry written to $REGISTRY_PATH ($(jq -r '.summary | to_entries | map("\(.key)=\(.value)") | join(", ")' "$REGISTRY_PATH"))"

  emit_event "INFO" "compliance" "cert.registry.updated" \
    "$(jq -cn \
        --arg path "$REGISTRY_PATH" \
        --argjson summary "$(jq '.summary' "$REGISTRY_PATH")" \
        '{registry_path:$path,summary:$summary}')"
}

###############
# HEALTHCHECK EMIT
###############
emit_pipeline_result() {
  local exit_code="$1"
  if (( exit_code == 0 )); then
    emit_event "INFO" "infrastructure" "cert.pipeline.completed" \
      "$(jq -cn --arg registry "$REGISTRY_PATH" '{registry_path:$registry}')"
    log "INFO" "Pipeline completed successfully (correlationId=$CORRELATION_ID)"
  else
    emit_error "infrastructure" "PIPELINE_FAILED" \
      "Certificate ingestion pipeline exited with code $exit_code" \
      "$(jq -cn --argjson code "$exit_code" '{exit_code:$code}')"
    log "ERROR" "Pipeline FAILED (exit=$exit_code correlationId=$CORRELATION_ID)"
  fi
}

###############
# CLEANUP
###############
cleanup() {
  local exit_code=$?
  rm -f "$TMP_CERTS_JSON" "${RUN_DIR}"/*.extracted.pem 2>/dev/null || true
  emit_pipeline_result "$exit_code"
  flock -u 9 2>/dev/null || true
  exit "$exit_code"
}
trap cleanup EXIT INT TERM

###############
# MAIN
###############
log "INFO" "=== KoreNet Certificate Ingestion Pipeline START (correlationId=$CORRELATION_ID) ==="

# 1. Sync from SharePoint
rclone_sync

# 2. Scan and parse certificates
cert_count="$(scan_certificates)"

# 3. Update registry.json
if (( cert_count > 0 )); then
  update_registry "$cert_count"
else
  log "WARNING" "No certificates found under $LOCAL_DIR after sync"
  emit_event "WARNING" "compliance" "cert.pipeline.no_certs_found" \
    "$(jq -cn --arg dir "$LOCAL_DIR" '{local_dir:$dir}')"
fi

log "INFO" "=== KoreNet Certificate Ingestion Pipeline DONE ==="
