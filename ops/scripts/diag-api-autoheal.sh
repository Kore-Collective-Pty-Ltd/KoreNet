#!/bin/bash
set -euo pipefail


LOG_FILE="/var/log/korenet/diag-cert-autoheal.log"
CERT_DIR="/etc/ssl/certs"
LOCAL_CA="/usr/local/share/ca-certificates"
REMOTE_CA_URL="https://korenet.global/ca/korenet-root-ca.pem"
TARGET_API="https://diag-api.korenet.local/health"
ROLLBACK_SCRIPT="/home/ubuntu/repos/KoreNet/ops/scripts/rollback-api.sh"
DOCKER_COMPOSE="/home/ubuntu/repos/KoreNet/ops/docker-compose.yml"

mkdir -p "$(dirname "$LOG_FILE")"

log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') | $1" | tee -a "$LOG_FILE"
}

log "🛠 Starting KoreNet Auto-Healing Certificate Monitor..."

log "📋 Refreshing system CA certificates..."
sudo update-ca-certificates --fresh || sudo update-ca-trust extract || true

log "🔍 Scanning for malformed certificates..."
MALFORMED_COUNT=0
for cert in "$CERT_DIR"/*.pem "$CERT_DIR"/*.crt; do
    [[ -e "$cert" ]] || continue
    
    if ! openssl x509 -in "$cert" -noout &>/dev/null; then
        log "⚠ Invalid certificate detected: $cert"
        ((MALFORMED_COUNT++))
        sudo mv "$cert" "$cert.bak.$(date +%s)"
        log "✓ Backed up and removed: $cert"
    fi
done

if [[ $MALFORMED_COUNT -gt 0 ]]; then
    log "🔧 Removed $MALFORMED_COUNT malformed certificate(s)"
else
    log "✓ No malformed certificates found"
fi

log "🔐 Checking KoreNet Root CA installation..."
if [[ ! -f "$LOCAL_CA/korenet-root-ca.crt" && ! -f "$CERT_DIR/korenet-root-ca.pem" ]]; then
    log "📥 Installing KoreNet Root CA from remote source..."
    sudo mkdir -p "$LOCAL_CA"
    
    if sudo curl -fsSL "$REMOTE_CA_URL" -o "$LOCAL_CA/korenet-root-ca.crt"; then
        log "✓ KoreNet Root CA downloaded successfully"
        sudo update-ca-certificates
        log "✓ CA certificates updated"
    else
        log "❌ Failed to download KoreNet Root CA"
    fi
else
    log "✓ KoreNet Root CA already installed"
fi

log "🔍 Verifying KoreNet CA integrity..."
KORE_CA_PATH=$(find "$CERT_DIR" -name "korenet-root-ca*.pem" 2>/dev/null | head -n 1)

if [[ -z "$KORE_CA_PATH" ]]; then
    log "⚠ KoreNet CA not found in cert directory, installing..."
    sudo curl -fsSL "$REMOTE_CA_URL" -o "$CERT_DIR/korenet-root-ca.pem"
    sudo update-ca-certificates
    KORE_CA_PATH="$CERT_DIR/korenet-root-ca.pem"
fi

if ! openssl x509 -in "$KORE_CA_PATH" -noout &>/dev/null; then
    log "❌ KoreNet CA is corrupted, re-downloading..."
    sudo rm -f "$KORE_CA_PATH"
    sudo curl -fsSL "$REMOTE_CA_URL" -o "$KORE_CA_PATH"
    sudo update-ca-certificates
else
    log "✓ KoreNet CA is valid"
fi

log "🌐 Testing SSL connectivity to $TARGET_API..."
if ! curl -fsSL --cacert "$KORE_CA_PATH" "$TARGET_API" -o /dev/null 2>&1; then
    log "❌ SSL connectivity check failed, initiating rollback..."
    
    if [[ -x "$ROLLBACK_SCRIPT" ]]; then
        bash "$ROLLBACK_SCRIPT" || log "⚠ Rollback script encountered errors"
    else
        log "⚠ Rollback script not found or not executable: $ROLLBACK_SCRIPT"
    fi
    
    sleep 10
else
    log "✓ SSL connectivity verified"
fi

if [[ -f "$DOCKER_COMPOSE" ]]; then
    log "🚀 Deploying services via docker-compose..."
    cd "$(dirname "$DOCKER_COMPOSE")"
    
    if docker compose -f "$DOCKER_COMPOSE" up -d --build; then
        log "✓ Services deployed successfully"
    else
        log "❌ Service deployment failed"
    fi
else
    log "⚠ Docker Compose file not found: $DOCKER_COMPOSE"
fi

log "🏥 Performing final health check..."
sleep 5

if curl -fsSL --cacert "$KORE_CA_PATH" "$TARGET_API" -o /dev/null 2>&1; then
    log "✅ Auto-heal cycle completed successfully - System healthy"
else
    log "⚠ Auto-heal completed but health check still failing"
fi

log "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
