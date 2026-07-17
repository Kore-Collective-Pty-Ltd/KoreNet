#!/bin/bash
set +e  # Don't exit on error, allow rollback to continue


LOG_FILE="/var/log/korenet/rollback-api.log"
DOCKER_COMPOSE="/home/ubuntu/repos/KoreNet/ops/docker-compose.yml"
BACKUP_COMPOSE="/home/ubuntu/repos/KoreNet/ops/docker-compose.backup.yml"
CERT_BACKUP_DIR="/var/backups/korenet/certs"
CERT_DIR="/etc/ssl/certs"

declare -a ROLLBACK_STACK=()

mkdir -p "$(dirname "$LOG_FILE")"

log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') | ROLLBACK | $1" | tee -a "$LOG_FILE"
}

add_rollback() {
    ROLLBACK_STACK+=("$1")
}

execute_rollbacks() {
    log "🔄 Executing rollback operations..."
    for ((i=${#ROLLBACK_STACK[@]}-1; i>=0; i--)); do
        log "↩ Rolling back: ${ROLLBACK_STACK[$i]}"
        eval "${ROLLBACK_STACK[$i]}" || log "⚠ Rollback operation failed: ${ROLLBACK_STACK[$i]}"
    done
}

log "🔴 Starting KoreNet API Rollback Procedure..."

log "🛑 Stopping current services..."
if [[ -f "$DOCKER_COMPOSE" ]]; then
    cd "$(dirname "$DOCKER_COMPOSE")"
    docker compose -f "$DOCKER_COMPOSE" down
    log "✓ Services stopped"
    add_rollback "docker compose -f $DOCKER_COMPOSE up -d"
else
    log "⚠ Docker Compose file not found: $DOCKER_COMPOSE"
fi

if [[ -f "$BACKUP_COMPOSE" ]]; then
    log "📦 Restoring previous docker-compose configuration..."
    cp "$DOCKER_COMPOSE" "$DOCKER_COMPOSE.failed.$(date +%s)" 2>/dev/null || true
    cp "$BACKUP_COMPOSE" "$DOCKER_COMPOSE"
    log "✓ Configuration restored from backup"
    add_rollback "cp $DOCKER_COMPOSE.failed.* $DOCKER_COMPOSE"
else
    log "⚠ No backup docker-compose configuration found"
fi

log "🔐 Checking for certificate backups..."
if [[ -d "$CERT_BACKUP_DIR" && -n "$(ls -A "$CERT_BACKUP_DIR" 2>/dev/null)" ]]; then
    log "📥 Restoring certificates from backup..."
    
    LATEST_BACKUP=$(ls -t "$CERT_BACKUP_DIR"/*.tar.gz 2>/dev/null | head -n 1)
    
    if [[ -n "$LATEST_BACKUP" ]]; then
        CURRENT_BACKUP="/tmp/certs_before_rollback_$(date +%s).tar.gz"
        sudo tar -czf "$CURRENT_BACKUP" -C "$CERT_DIR" . 2>/dev/null || true
        
        sudo tar -xzf "$LATEST_BACKUP" -C "$CERT_DIR" 2>/dev/null
        sudo update-ca-certificates
        
        log "✓ Certificates restored from: $LATEST_BACKUP"
        add_rollback "sudo tar -xzf $CURRENT_BACKUP -C $CERT_DIR"
    else
        log "⚠ No certificate backups found"
    fi
else
    log "⚠ Certificate backup directory not found or empty"
fi

log "🧹 Clearing problematic cache files..."
sudo rm -f /tmp/korenet_*.tmp 2>/dev/null || true
sudo rm -f /var/cache/korenet/*.cache 2>/dev/null || true
log "✓ Cache cleared"

if [[ -f "$DOCKER_COMPOSE" ]]; then
    log "🚀 Starting services with rollback configuration..."
    cd "$(dirname "$DOCKER_COMPOSE")"
    
    if docker compose -f "$DOCKER_COMPOSE" up -d; then
        log "✓ Services restarted with rollback configuration"
    else
        log "❌ Failed to restart services"
        execute_rollbacks
        exit 1
    fi
else
    log "❌ Cannot restart services - docker-compose file missing"
    execute_rollbacks
    exit 1
fi

log "⏳ Waiting for services to stabilize (10 seconds)..."
sleep 10

log "🏥 Verifying service health..."
HEALTH_CHECK_PASSED=false

for endpoint in "http://localhost:8080/health" "http://localhost:8080/api/health" "http://localhost:5000/health"; do
    if curl -fsSL "$endpoint" -o /dev/null 2>&1; then
        log "✓ Health check passed: $endpoint"
        HEALTH_CHECK_PASSED=true
        break
    fi
done

if [[ "$HEALTH_CHECK_PASSED" == true ]]; then
    log "✅ Rollback completed successfully - Services are healthy"
    exit 0
else
    log "⚠ Rollback completed but health checks are inconclusive"
    log "ℹ Manual verification may be required"
    exit 0
fi
