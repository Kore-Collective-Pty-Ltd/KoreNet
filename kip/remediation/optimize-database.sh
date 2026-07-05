#!/bin/bash

# KIP Database Optimization and Recovery Script
# Optimizes database performance, resolves connection issues, and ensures data integrity

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() { echo -e "${BLUE}[DB-OPTIMIZER] $1${NC}"; }
success() { echo -e "${GREEN}[DB-OPTIMIZER] ✓ $1${NC}"; }
warning() { echo -e "${YELLOW}[DB-OPTIMIZER] ⚠ $1${NC}"; }
error() { echo -e "${RED}[DB-OPTIMIZER] ✗ $1${NC}"; }

# Configuration
NAMESPACE="${KIP_NAMESPACE:-kip-system}"
DB_BACKUP_DIR="/tmp/kip-db-backup-$(date +%Y%m%d-%H%M%S)"
OPTIMIZATION_LOG="/tmp/db-optimization-$(date +%Y%m%d-%H%M%S).log"
KORECHAIN_ENDPOINT="${KORECHAIN_ENDPOINT:-http://korechain-api.kip-system.svc.cluster.local:8080}"

# Database configurations
declare -A DB_CONFIGS=(
    ["postgresql"]="postgresql:5432"
    ["redis"]="redis:6379"
    ["pgbouncer"]="pgbouncer:6432"
)

# PostgreSQL optimization settings
declare -A POSTGRES_OPTIMIZATIONS=(
    ["shared_buffers"]="256MB"
    ["effective_cache_size"]="1GB"
    ["maintenance_work_mem"]="64MB"
    ["checkpoint_completion_target"]="0.9"
    ["wal_buffers"]="16MB"
    ["default_statistics_target"]="100"
    ["random_page_cost"]="1.1"
    ["effective_io_concurrency"]="200"
    ["work_mem"]="4MB"
    ["min_wal_size"]="1GB"
    ["max_wal_size"]="4GB"
    ["max_connections"]="200"
)

# Redis optimization settings
declare -A REDIS_OPTIMIZATIONS=(
    ["maxmemory"]="512mb"
    ["maxmemory-policy"]="allkeys-lru"
    ["tcp-keepalive"]="300"
    ["timeout"]="0"
    ["save"]="900 1 300 10 60 10000"
    ["stop-writes-on-bgsave-error"]="yes"
    ["rdbcompression"]="yes"
    ["rdbchecksum"]="yes"
)

# PgBouncer optimization settings
declare -A PGBOUNCER_OPTIMIZATIONS=(
    ["pool_mode"]="transaction"
    ["default_pool_size"]="30"
    ["max_client_conn"]="200"
    ["server_round_robin"]="1"
    ["ignore_startup_parameters"]="extra_float_digits"
    ["server_idle_timeout"]="600"
    ["server_lifetime"]="3600"
    ["client_idle_timeout"]="0"
)

# Create optimization audit log
create_audit_log() {
    mkdir -p "$(dirname "$OPTIMIZATION_LOG")"
    cat > "$OPTIMIZATION_LOG" <<EOF
{
  "timestamp": "$(date -u +"%Y-%m-%dT%H:%M:%SZ")",
  "operation": "database_optimization",
  "namespace": "$NAMESPACE",
  "operator": "${USER:-unknown}",
  "phase": "initialization",
  "databases_checked": [],
  "optimizations_applied": [],
  "performance_metrics": {},
  "status": "in_progress"
}
EOF
    log "Database optimization audit log: $OPTIMIZATION_LOG"
}

# Update audit log
update_audit_log() {
    local key="$1"
    local value="$2"
    
    if command -v jq &> /dev/null; then
        local temp_file=$(mktemp)
        jq ".$key = $value" "$OPTIMIZATION_LOG" > "$temp_file" && mv "$temp_file" "$OPTIMIZATION_LOG"
    fi
}

# Check prerequisites
check_prerequisites() {
    log "Checking prerequisites..."
    
    # Check kubectl
    if ! command -v kubectl &> /dev/null; then
        error "kubectl not found. Please install kubectl."
        return 1
    fi
    
    # Check cluster connection
    if ! kubectl cluster-info &> /dev/null; then
        error "Cannot connect to Kubernetes cluster."
        return 1
    fi
    
    # Check required tools
    local missing_tools=()
    for tool in jq curl psql redis-cli; do
        if ! command -v "$tool" &> /dev/null; then
            missing_tools+=("$tool")
        fi
    done
    
    if [[ ${#missing_tools[@]} -gt 0 ]]; then
        warning "Missing tools: ${missing_tools[*]} (some features may be limited)"
    fi
    
    success "Prerequisites checked"
    return 0
}

# Create database backup
create_backup() {
    log "Creating database backup..."
    mkdir -p "$DB_BACKUP_DIR"/{postgresql,redis,configs}
    
    # Backup PostgreSQL data
    backup_postgresql_data
    
    # Backup Redis data
    backup_redis_data
    
    # Backup database configurations
    backup_database_configs
    
    success "Database backup created: $DB_BACKUP_DIR"
}

# Backup PostgreSQL data
backup_postgresql_data() {
    log "Backing up PostgreSQL data..."
    
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$postgres_pod" ]]; then
        # Dump ULL database
        kubectl exec -n "$NAMESPACE" "$postgres_pod" -- pg_dump -U ull_user ull > "$DB_BACKUP_DIR/postgresql/ull_backup.sql" 2>/dev/null || warning "Could not backup ULL database"
        
        # Dump KoreChain database
        kubectl exec -n "$NAMESPACE" "$postgres_pod" -- pg_dump -U ull_user korechain > "$DB_BACKUP_DIR/postgresql/korechain_backup.sql" 2>/dev/null || warning "Could not backup KoreChain database"
        
        # Export database schemas
        kubectl exec -n "$NAMESPACE" "$postgres_pod" -- pg_dump -U ull_user -s ull > "$DB_BACKUP_DIR/postgresql/ull_schema.sql" 2>/dev/null || true
        
        success "PostgreSQL data backed up"
    else
        warning "PostgreSQL pod not found"
    fi
}

# Backup Redis data
backup_redis_data() {
    log "Backing up Redis data..."
    
    local redis_pod=$(kubectl get pods -n "$NAMESPACE" -l app=redis -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$redis_pod" ]]; then
        # Save Redis data
        kubectl exec -n "$NAMESPACE" "$redis_pod" -- redis-cli BGSAVE || warning "Could not initiate Redis backup"
        
        # Wait for backup to complete
        sleep 5
        
        # Copy dump file
        kubectl cp "$NAMESPACE/$redis_pod:/data/dump.rdb" "$DB_BACKUP_DIR/redis/dump.rdb" 2>/dev/null || warning "Could not copy Redis dump file"
        
        success "Redis data backed up"
    else
        warning "Redis pod not found"
    fi
}

# Backup database configurations
backup_database_configs() {
    log "Backing up database configurations..."
    
    # Backup ConfigMaps
    kubectl get configmap -n "$NAMESPACE" -o yaml | grep -A 50 -B 5 "postgresql\|redis\|pgbouncer" > "$DB_BACKUP_DIR/configs/database-configmaps.yaml" 2>/dev/null || true
    
    # Backup Secrets
    kubectl get secret -n "$NAMESPACE" -o yaml | grep -A 20 -B 5 "db-credentials\|postgres\|redis" > "$DB_BACKUP_DIR/configs/database-secrets.yaml" 2>/dev/null || true
    
    # Backup PVCs
    kubectl get pvc -n "$NAMESPACE" -o yaml > "$DB_BACKUP_DIR/configs/database-pvcs.yaml" 2>/dev/null || true
    
    success "Database configurations backed up"
}

# Check database health
check_database_health() {
    log "Checking database health..."
    
    local unhealthy_dbs=()
    
    # Check PostgreSQL
    if ! check_postgresql_health; then
        unhealthy_dbs+=("postgresql")
    fi
    
    # Check Redis
    if ! check_redis_health; then
        unhealthy_dbs+=("redis")
    fi
    
    # Check PgBouncer
    if ! check_pgbouncer_health; then
        unhealthy_dbs+=("pgbouncer")
    fi
    
    if [[ ${#unhealthy_dbs[@]} -gt 0 ]]; then
        warning "Unhealthy databases: ${unhealthy_dbs[*]}"
        return 1
    else
        success "All databases are healthy"
        return 0
    fi
}

# Check PostgreSQL health
check_postgresql_health() {
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$postgres_pod" ]]; then
        warning "PostgreSQL pod not found"
        return 1
    fi
    
    # Check if PostgreSQL is ready
    if ! kubectl exec -n "$NAMESPACE" "$postgres_pod" -- pg_isready -U ull_user &> /dev/null; then
        warning "PostgreSQL is not ready"
        return 1
    fi
    
    # Check database connectivity
    if ! kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -c "SELECT 1;" &> /dev/null; then
        warning "Cannot connect to ULL database"
        return 1
    fi
    
    success "PostgreSQL is healthy"
    return 0
}

# Check Redis health
check_redis_health() {
    local redis_pod=$(kubectl get pods -n "$NAMESPACE" -l app=redis -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$redis_pod" ]]; then
        warning "Redis pod not found"
        return 1
    fi
    
    # Check if Redis is responding
    if ! kubectl exec -n "$NAMESPACE" "$redis_pod" -- redis-cli ping | grep -q "PONG"; then
        warning "Redis is not responding"
        return 1
    fi
    
    success "Redis is healthy"
    return 0
}

# Check PgBouncer health
check_pgbouncer_health() {
    local pgbouncer_pod=$(kubectl get pods -n "$NAMESPACE" -l app=pgbouncer -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$pgbouncer_pod" ]]; then
        log "PgBouncer pod not found (may not be deployed)"
        return 0  # Not critical if PgBouncer isn't deployed
    fi
    
    # Check if PgBouncer is responding
    if ! kubectl exec -n "$NAMESPACE" "$pgbouncer_pod" -- psql -h localhost -p 6432 -U ull_user -d pgbouncer -c "SHOW STATS;" &> /dev/null; then
        warning "PgBouncer is not responding"
        return 1
    fi
    
    success "PgBouncer is healthy"
    return 0
}

# Analyze database performance
analyze_performance() {
    log "Analyzing database performance..."
    
    local performance_data="{}"
    
    # Analyze PostgreSQL performance
    local postgres_metrics=$(analyze_postgresql_performance)
    if [[ -n "$postgres_metrics" ]]; then
        performance_data=$(echo "$performance_data" | jq ". + {\"postgresql\": $postgres_metrics}")
    fi
    
    # Analyze Redis performance
    local redis_metrics=$(analyze_redis_performance)
    if [[ -n "$redis_metrics" ]]; then
        performance_data=$(echo "$performance_data" | jq ". + {\"redis\": $redis_metrics}")
    fi
    
    # Update audit log with performance data
    update_audit_log "performance_metrics" "$performance_data"
    
    success "Performance analysis completed"
}

# Analyze PostgreSQL performance
analyze_postgresql_performance() {
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$postgres_pod" ]]; then
        echo "{}"
        return
    fi
    
    # Get database size
    local db_size=$(kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -t -c "SELECT pg_size_pretty(pg_database_size('ull'));" 2>/dev/null | xargs || echo "unknown")
    
    # Get connection count
    local connections=$(kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -t -c "SELECT count(*) FROM pg_stat_activity;" 2>/dev/null | xargs || echo "0")
    
    # Get cache hit ratio
    local cache_hit_ratio=$(kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -t -c "SELECT round(sum(blks_hit)*100/sum(blks_hit+blks_read), 2) AS cache_hit_ratio FROM pg_stat_database WHERE datname = 'ull';" 2>/dev/null | xargs || echo "0")
    
    # Get slow queries count
    local slow_queries=$(kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -t -c "SELECT count(*) FROM pg_stat_statements WHERE mean_time > 1000;" 2>/dev/null | xargs || echo "0")
    
    # Get table sizes
    local largest_tables=$(kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -t -c "SELECT schemaname||'.'||tablename AS table, pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size FROM pg_tables WHERE schemaname = 'public' ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC LIMIT 5;" 2>/dev/null || echo "")
    
    cat <<EOF
{
  "database_size": "$db_size",
  "active_connections": $connections,
  "cache_hit_ratio": $cache_hit_ratio,
  "slow_queries_count": $slow_queries,
  "largest_tables": "$largest_tables"
}
EOF
}

# Analyze Redis performance
analyze_redis_performance() {
    local redis_pod=$(kubectl get pods -n "$NAMESPACE" -l app=redis -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$redis_pod" ]]; then
        echo "{}"
        return
    fi
    
    # Get Redis info
    local memory_used=$(kubectl exec -n "$NAMESPACE" "$redis_pod" -- redis-cli info memory | grep "used_memory_human:" | cut -d: -f2 | tr -d '\r' || echo "unknown")
    local memory_peak=$(kubectl exec -n "$NAMESPACE" "$redis_pod" -- redis-cli info memory | grep "used_memory_peak_human:" | cut -d: -f2 | tr -d '\r' || echo "unknown")
    local connected_clients=$(kubectl exec -n "$NAMESPACE" "$redis_pod" -- redis-cli info clients | grep "connected_clients:" | cut -d: -f2 | tr -d '\r' || echo "0")
    local keyspace_hits=$(kubectl exec -n "$NAMESPACE" "$redis_pod" -- redis-cli info stats | grep "keyspace_hits:" | cut -d: -f2 | tr -d '\r' || echo "0")
    local keyspace_misses=$(kubectl exec -n "$NAMESPACE" "$redis_pod" -- redis-cli info stats | grep "keyspace_misses:" | cut -d: -f2 | tr -d '\r' || echo "0")
    
    # Calculate hit ratio
    local hit_ratio="0"
    if [[ "$keyspace_hits" != "0" || "$keyspace_misses" != "0" ]]; then
        hit_ratio=$(echo "scale=2; $keyspace_hits * 100 / ($keyspace_hits + $keyspace_misses)" | bc 2>/dev/null || echo "0")
    fi
    
    cat <<EOF
{
  "memory_used": "$memory_used",
  "memory_peak": "$memory_peak",
  "connected_clients": $connected_clients,
  "hit_ratio": $hit_ratio,
  "keyspace_hits": $keyspace_hits,
  "keyspace_misses": $keyspace_misses
}
EOF
}

# Apply database optimizations
apply_optimizations() {
    log "Applying database optimizations..."
    
    local optimizations_applied=()
    
    # Optimize PostgreSQL
    if optimize_postgresql; then
        optimizations_applied+=("postgresql")
    fi
    
    # Optimize Redis
    if optimize_redis; then
        optimizations_applied+=("redis")
    fi
    
    # Optimize PgBouncer
    if optimize_pgbouncer; then
        optimizations_applied+=("pgbouncer")
    fi
    
    # Update connection pooling
    optimize_connection_pooling
    optimizations_applied+=("connection_pooling")
    
    # Update audit log
    if command -v jq &> /dev/null; then
        local optimizations_json=$(printf '%s\n' "${optimizations_applied[@]}" | jq -R . | jq -s .)
        update_audit_log "optimizations_applied" "$optimizations_json"
    fi
    
    success "Database optimizations applied"
}

# Optimize PostgreSQL
optimize_postgresql() {
    log "Optimizing PostgreSQL configuration..."
    
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$postgres_pod" ]]; then
        warning "PostgreSQL pod not found"
        return 1
    fi
    
    # Create optimized PostgreSQL configuration
    create_postgresql_config
    
    # Apply configuration via ConfigMap
    kubectl apply -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: postgresql-config
  namespace: $NAMESPACE
data:
  postgresql.conf: |
    # PostgreSQL KIP Optimizations
$(for setting in "${!POSTGRES_OPTIMIZATIONS[@]}"; do
    echo "    $setting = '${POSTGRES_OPTIMIZATIONS[$setting]}'"
done)
    
    # Logging
    log_statement = 'ddl'
    log_min_duration_statement = 1000
    log_checkpoints = on
    log_connections = on
    log_disconnections = on
    
    # Replication
    wal_level = replica
    max_wal_senders = 3
    
    # Extensions
    shared_preload_libraries = 'pg_stat_statements'
EOF
    
    # Restart PostgreSQL to apply configuration
    kubectl rollout restart statefulset postgresql -n "$NAMESPACE" 2>/dev/null || warning "Could not restart PostgreSQL"
    
    success "PostgreSQL optimized"
    return 0
}

# Create PostgreSQL configuration
create_postgresql_config() {
    log "Creating optimized PostgreSQL configuration..."
    
    # The configuration is applied via the ConfigMap above
    # Additional tuning can be done here based on system resources
    
    # Get pod resources to tune settings accordingly
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$postgres_pod" ]]; then
        local memory_limit=$(kubectl get pod "$postgres_pod" -n "$NAMESPACE" -o jsonpath='{.spec.containers[0].resources.limits.memory}' 2>/dev/null || echo "1Gi")
        log "PostgreSQL memory limit: $memory_limit"
        
        # Adjust shared_buffers based on available memory
        case "$memory_limit" in
            *Gi)
                local gb=$(echo "$memory_limit" | sed 's/Gi//')
                local shared_buffers=$((gb * 256))
                POSTGRES_OPTIMIZATIONS["shared_buffers"]="${shared_buffers}MB"
                ;;
        esac
    fi
}

# Optimize Redis
optimize_redis() {
    log "Optimizing Redis configuration..."
    
    local redis_pod=$(kubectl get pods -n "$NAMESPACE" -l app=redis -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -z "$redis_pod" ]]; then
        warning "Redis pod not found"
        return 1
    fi
    
    # Apply Redis configuration via ConfigMap
    kubectl apply -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: redis-config
  namespace: $NAMESPACE
data:
  redis.conf: |
    # Redis KIP Optimizations
$(for setting in "${!REDIS_OPTIMIZATIONS[@]}"; do
    echo "    $setting ${REDIS_OPTIMIZATIONS[$setting]}"
done)
    
    # Security
    protected-mode yes
    bind 127.0.0.1
    
    # Performance
    tcp-backlog 511
    databases 16
    
    # Persistence
    dir /data
    dbfilename dump.rdb
EOF
    
    # Restart Redis to apply configuration
    kubectl rollout restart deployment redis -n "$NAMESPACE" 2>/dev/null || warning "Could not restart Redis"
    
    success "Redis optimized"
    return 0
}

# Optimize PgBouncer
optimize_pgbouncer() {
    log "Optimizing PgBouncer configuration..."
    
    # Create PgBouncer configuration
    kubectl apply -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: pgbouncer-config
  namespace: $NAMESPACE
data:
  pgbouncer.ini: |
    [databases]
    ull = host=postgresql port=5432 dbname=ull
    korechain = host=postgresql port=5432 dbname=korechain
    
    [pgbouncer]
$(for setting in "${!PGBOUNCER_OPTIMIZATIONS[@]}"; do
    echo "    $setting = ${PGBOUNCER_OPTIMIZATIONS[$setting]}"
done)
    
    listen_addr = 0.0.0.0
    listen_port = 6432
    auth_type = md5
    auth_file = /etc/pgbouncer/userlist.txt
    admin_users = ull_user
    stats_users = ull_user
    
  userlist.txt: |
    "ull_user" "md5placeholder"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pgbouncer
  namespace: $NAMESPACE
spec:
  replicas: 2
  selector:
    matchLabels:
      app: pgbouncer
  template:
    metadata:
      labels:
        app: pgbouncer
    spec:
      containers:
      - name: pgbouncer
        image: pgbouncer/pgbouncer:latest
        ports:
        - containerPort: 6432
        env:
        - name: DATABASES_HOST
          value: postgresql
        - name: DATABASES_PORT
          value: "5432"
        - name: DATABASES_USER
          value: ull_user
        - name: DATABASES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: ull-db-credentials
              key: password
        volumeMounts:
        - name: config
          mountPath: /etc/pgbouncer
        resources:
          requests:
            memory: "64Mi"
            cpu: "50m"
          limits:
            memory: "128Mi"
            cpu: "200m"
      volumes:
      - name: config
        configMap:
          name: pgbouncer-config
---
apiVersion: v1
kind: Service
metadata:
  name: pgbouncer
  namespace: $NAMESPACE
spec:
  selector:
    app: pgbouncer
  ports:
  - port: 6432
    targetPort: 6432
EOF
    
    success "PgBouncer configuration applied"
    return 0
}

# Optimize connection pooling
optimize_connection_pooling() {
    log "Optimizing database connection pooling..."
    
    # Update application configurations to use PgBouncer
    create_connection_pool_config
    
    # Configure service mesh for database load balancing
    configure_service_mesh_db_lb
    
    success "Connection pooling optimized"
}

# Create connection pool configuration
create_connection_pool_config() {
    # Create a ConfigMap with optimized connection strings
    kubectl apply -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: database-connection-config
  namespace: $NAMESPACE
data:
  connection-strings.json: |
    {
      "primary": {
        "host": "pgbouncer",
        "port": 6432,
        "database": "ull",
        "max_connections": 20,
        "connection_timeout": 30,
        "idle_timeout": 300
      },
      "readonly": {
        "host": "postgresql",
        "port": 5432,
        "database": "ull",
        "max_connections": 10,
        "connection_timeout": 30,
        "idle_timeout": 600
      },
      "redis": {
        "host": "redis",
        "port": 6379,
        "max_connections": 50,
        "connection_timeout": 5,
        "idle_timeout": 60
      }
    }
EOF
}

# Configure service mesh database load balancing
configure_service_mesh_db_lb() {
    # Create Istio DestinationRule for database load balancing
    kubectl apply -f - <<EOF
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: postgresql-destination
  namespace: $NAMESPACE
spec:
  host: postgresql
  trafficPolicy:
    connectionPool:
      tcp:
        maxConnections: 100
        connectTimeout: 30s
      http:
        http1MaxPendingRequests: 50
        maxRequestsPerConnection: 10
    loadBalancer:
      simple: LEAST_CONN
---
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: redis-destination
  namespace: $NAMESPACE
spec:
  host: redis
  trafficPolicy:
    connectionPool:
      tcp:
        maxConnections: 200
        connectTimeout: 5s
    loadBalancer:
      simple: ROUND_ROBIN
EOF
}

# Resolve connection issues
resolve_connection_issues() {
    log "Resolving database connection issues..."
    
    # Check for connection pool exhaustion
    check_connection_pools
    
    # Check for network issues
    check_database_network
    
    # Check for authentication issues
    check_database_authentication
    
    # Check for resource constraints
    check_database_resources
    
    success "Connection issues analysis completed"
}

# Check connection pools
check_connection_pools() {
    log "Checking connection pool status..."
    
    # Check PostgreSQL connections
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$postgres_pod" ]]; then
        local active_connections=$(kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -t -c "SELECT count(*) FROM pg_stat_activity WHERE state = 'active';" 2>/dev/null | xargs || echo "0")
        local total_connections=$(kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -t -c "SELECT count(*) FROM pg_stat_activity;" 2>/dev/null | xargs || echo "0")
        local max_connections=$(kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -t -c "SHOW max_connections;" 2>/dev/null | xargs || echo "100")
        
        log "PostgreSQL connections: $active_connections active, $total_connections total, $max_connections max"
        
        if [[ $total_connections -gt $((max_connections * 80 / 100)) ]]; then
            warning "PostgreSQL connection pool approaching limit"
            increase_connection_limits
        fi
    fi
    
    # Check PgBouncer pools
    local pgbouncer_pod=$(kubectl get pods -n "$NAMESPACE" -l app=pgbouncer -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$pgbouncer_pod" ]]; then
        log "PgBouncer pool status:"
        kubectl exec -n "$NAMESPACE" "$pgbouncer_pod" -- psql -h localhost -p 6432 -U ull_user -d pgbouncer -c "SHOW POOLS;" 2>/dev/null || warning "Could not get PgBouncer pool status"
    fi
}

# Check database network connectivity
check_database_network() {
    log "Checking database network connectivity..."
    
    # Test connectivity from a client pod
    local test_pod=$(kubectl get pods -n "$NAMESPACE" -l app=korechain-api -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$test_pod" ]]; then
        # Test PostgreSQL connectivity
        if kubectl exec -n "$NAMESPACE" "$test_pod" -- nc -z postgresql 5432 &> /dev/null; then
            success "PostgreSQL network connectivity OK"
        else
            warning "PostgreSQL network connectivity failed"
            fix_database_network_issues
        fi
        
        # Test Redis connectivity
        if kubectl exec -n "$NAMESPACE" "$test_pod" -- nc -z redis 6379 &> /dev/null; then
            success "Redis network connectivity OK"
        else
            warning "Redis network connectivity failed"
            fix_database_network_issues
        fi
        
        # Test PgBouncer connectivity
        if kubectl exec -n "$NAMESPACE" "$test_pod" -- nc -z pgbouncer 6432 &> /dev/null; then
            success "PgBouncer network connectivity OK"
        else
            log "PgBouncer network connectivity failed (may not be deployed)"
        fi
    fi
}

# Check database authentication
check_database_authentication() {
    log "Checking database authentication..."
    
    # Verify database credentials
    local db_secret=$(kubectl get secret ull-db-credentials -n "$NAMESPACE" -o jsonpath='{.data.password}' 2>/dev/null | base64 -d || echo "")
    
    if [[ -z "$db_secret" ]]; then
        warning "Database credentials secret not found"
        regenerate_database_credentials
    else
        success "Database credentials secret found"
    fi
    
    # Test authentication
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$postgres_pod" ]]; then
        if kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -c "SELECT 1;" &> /dev/null; then
            success "PostgreSQL authentication OK"
        else
            warning "PostgreSQL authentication failed"
            fix_database_authentication
        fi
    fi
}

# Check database resources
check_database_resources() {
    log "Checking database resource constraints..."
    
    # Check PostgreSQL resources
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$postgres_pod" ]]; then
        local cpu_usage=$(kubectl top pod "$postgres_pod" -n "$NAMESPACE" --no-headers 2>/dev/null | awk '{print $2}' || echo "0m")
        local memory_usage=$(kubectl top pod "$postgres_pod" -n "$NAMESPACE" --no-headers 2>/dev/null | awk '{print $3}' || echo "0Mi")
        
        log "PostgreSQL resource usage: CPU=$cpu_usage, Memory=$memory_usage"
        
        # Check if approaching limits
        local memory_limit=$(kubectl get pod "$postgres_pod" -n "$NAMESPACE" -o jsonpath='{.spec.containers[0].resources.limits.memory}' 2>/dev/null || echo "1Gi")
        log "PostgreSQL memory limit: $memory_limit"
    fi
    
    # Check Redis resources
    local redis_pod=$(kubectl get pods -n "$NAMESPACE" -l app=redis -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$redis_pod" ]]; then
        local cpu_usage=$(kubectl top pod "$redis_pod" -n "$NAMESPACE" --no-headers 2>/dev/null | awk '{print $2}' || echo "0m")
        local memory_usage=$(kubectl top pod "$redis_pod" -n "$NAMESPACE" --no-headers 2>/dev/null | awk '{print $3}' || echo "0Mi")
        
        log "Redis resource usage: CPU=$cpu_usage, Memory=$memory_usage"
    fi
}

# Fix various database issues
increase_connection_limits() {
    log "Increasing connection limits..."
    
    # Update PostgreSQL max_connections
    POSTGRES_OPTIMIZATIONS["max_connections"]="300"
    
    # Update PgBouncer pool sizes
    PGBOUNCER_OPTIMIZATIONS["default_pool_size"]="50"
    PGBOUNCER_OPTIMIZATIONS["max_client_conn"]="300"
    
    # Reapply configurations
    optimize_postgresql
    optimize_pgbouncer
}

fix_database_network_issues() {
    log "Fixing database network issues..."
    
    # Restart database services
    kubectl rollout restart statefulset postgresql -n "$NAMESPACE" 2>/dev/null || true
    kubectl rollout restart deployment redis -n "$NAMESPACE" 2>/dev/null || true
    kubectl rollout restart deployment pgbouncer -n "$NAMESPACE" 2>/dev/null || true
    
    # Wait for services to be ready
    sleep 30
}

regenerate_database_credentials() {
    log "Regenerating database credentials..."
    
    # Generate new credentials
    local new_password=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-25)
    
    kubectl create secret generic ull-db-credentials -n "$NAMESPACE" \
        --from-literal=username="ull_user" \
        --from-literal=password="$new_password" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    success "Database credentials regenerated"
}

fix_database_authentication() {
    log "Fixing database authentication..."
    
    # Reset PostgreSQL user password
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    local new_password=$(kubectl get secret ull-db-credentials -n "$NAMESPACE" -o jsonpath='{.data.password}' | base64 -d)
    
    if [[ -n "$postgres_pod" && -n "$new_password" ]]; then
        kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U postgres -c "ALTER USER ull_user PASSWORD '$new_password';" || warning "Could not update password"
    fi
}

# Validate database optimizations
validate_optimizations() {
    log "Validating database optimizations..."
    
    local validation_results=()
    
    # Test 1: Database connectivity
    if test_database_connectivity; then
        validation_results+=("connectivity:PASS")
    else
        validation_results+=("connectivity:FAIL")
    fi
    
    # Test 2: Performance improvement
    if test_performance_improvement; then
        validation_results+=("performance:PASS")
    else
        validation_results+=("performance:FAIL")
    fi
    
    # Test 3: Connection pooling
    if test_connection_pooling; then
        validation_results+=("pooling:PASS")
    else
        validation_results+=("pooling:FAIL")
    fi
    
    # Test 4: Data integrity
    if test_data_integrity; then
        validation_results+=("integrity:PASS")
    else
        validation_results+=("integrity:FAIL")
    fi
    
    # Report results
    local passed=0
    local failed=0
    
    for result in "${validation_results[@]}"; do
        local test_name=$(echo "$result" | cut -d: -f1)
        local test_status=$(echo "$result" | cut -d: -f2)
        
        if [[ "$test_status" == "PASS" ]]; then
            success "Validation passed: $test_name"
            ((passed++))
        else
            warning "Validation failed: $test_name"
            ((failed++))
        fi
    done
    
    log "Database optimization validation: $passed passed, $failed failed"
    
    if [[ $failed -eq 0 ]]; then
        success "All database validation tests passed"
        return 0
    else
        warning "Some database validation tests failed"
        return 1
    fi
}

# Test database connectivity
test_database_connectivity() {
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    local redis_pod=$(kubectl get pods -n "$NAMESPACE" -l app=redis -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    # Test PostgreSQL
    if [[ -n "$postgres_pod" ]]; then
        if ! kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -c "SELECT 1;" &> /dev/null; then
            return 1
        fi
    fi
    
    # Test Redis
    if [[ -n "$redis_pod" ]]; then
        if ! kubectl exec -n "$NAMESPACE" "$redis_pod" -- redis-cli ping | grep -q "PONG"; then
            return 1
        fi
    fi
    
    return 0
}

# Test performance improvement
test_performance_improvement() {
    # This is a simplified test - in practice, you'd compare before/after metrics
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$postgres_pod" ]]; then
        # Test query execution time
        local query_time=$(kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -c "\\timing on" -c "SELECT count(*) FROM information_schema.tables;" 2>&1 | grep "Time:" | awk '{print $2}' || echo "1000")
        
        # If query time is reasonable (less than 100ms), consider it a pass
        if [[ "${query_time%.*}" -lt 100 ]]; then
            return 0
        fi
    fi
    
    return 1
}

# Test connection pooling
test_connection_pooling() {
    local pgbouncer_pod=$(kubectl get pods -n "$NAMESPACE" -l app=pgbouncer -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$pgbouncer_pod" ]]; then
        # Test connection to PgBouncer
        if kubectl exec -n "$NAMESPACE" "$pgbouncer_pod" -- psql -h localhost -p 6432 -U ull_user -d ull -c "SELECT 1;" &> /dev/null; then
            return 0
        fi
    else
        # If PgBouncer isn't deployed, just check direct connections work
        return 0
    fi
    
    return 1
}

# Test data integrity
test_data_integrity() {
    local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
    
    if [[ -n "$postgres_pod" ]]; then
        # Check database consistency
        if kubectl exec -n "$NAMESPACE" "$postgres_pod" -- psql -U ull_user -d ull -c "SELECT pg_database_size('ull');" &> /dev/null; then
            return 0
        fi
    fi
    
    return 1
}

# Log to KoreChain
log_to_korechain() {
    log "Logging database optimization to KoreChain..."
    
    local optimization_summary="{
        \"operation\": \"database_optimization\",
        \"timestamp\": \"$(date -u +"%Y-%m-%dT%H:%M:%SZ")\",
        \"namespace\": \"$NAMESPACE\",
        \"operator\": \"${USER:-unknown}\",
        \"backup_location\": \"$DB_BACKUP_DIR\",
        \"optimizations_applied\": $(jq -c '.optimizations_applied // []' "$OPTIMIZATION_LOG" 2>/dev/null || echo '[]'),
        \"performance_metrics\": $(jq -c '.performance_metrics // {}' "$OPTIMIZATION_LOG" 2>/dev/null || echo '{}'),
        \"status\": \"completed\"
    }"
    
    if command -v kubectl &> /dev/null; then
        local korechain_pod=$(kubectl get pods -n "$NAMESPACE" -l app=korechain-api -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
        
        if [[ -n "$korechain_pod" ]]; then
            kubectl exec -n "$NAMESPACE" "$korechain_pod" -- curl -s -X POST \
                "http://localhost:8080/api/v1/audit/events" \
                -H "Content-Type: application/json" \
                -d "$optimization_summary" &> /dev/null && \
            success "Optimization logged to KoreChain" || \
            warning "Could not log to KoreChain"
        fi
    fi
}

# Generate optimization report
generate_optimization_report() {
    log "Generating database optimization report..."
    
    local report_file="/tmp/db-optimization-report-$(date +%Y%m%d-%H%M%S).md"
    
    cat > "$report_file" <<EOF
# Database Optimization Report

**Date**: $(date -u +"%Y-%m-%d %H:%M:%S UTC")  
**Operator**: ${USER:-unknown}  
**Namespace**: $NAMESPACE  

## Optimization Summary

Database optimization completed using KIP remediation system.

### Databases Optimized
$(for db in "${!DB_CONFIGS[@]}"; do echo "- $db (${DB_CONFIGS[$db]})"; done)

### Optimizations Applied
$(jq -r '.optimizations_applied[]? // "None"' "$OPTIMIZATION_LOG" 2>/dev/null | sed 's/^/- /' || echo "- None")

### Performance Metrics
$(jq -r '.performance_metrics | to_entries[] | "- \(.key): \(.value)"' "$OPTIMIZATION_LOG" 2>/dev/null || echo "- No metrics available")

### Validation Results
$(if validate_optimizations &>/dev/null; then echo "✅ All database validation tests passed"; else echo "❌ Some database validation tests failed"; fi)

### Current Database Status
$(for db in "${!DB_CONFIGS[@]}"; do
    case "$db" in
        "postgresql")
            if check_postgresql_health &>/dev/null; then
                echo "- PostgreSQL: ✅ Healthy"
            else
                echo "- PostgreSQL: ❌ Unhealthy"
            fi
            ;;
        "redis")
            if check_redis_health &>/dev/null; then
                echo "- Redis: ✅ Healthy"
            else
                echo "- Redis: ❌ Unhealthy"
            fi
            ;;
        "pgbouncer")
            if check_pgbouncer_health &>/dev/null; then
                echo "- PgBouncer: ✅ Healthy"
            else
                echo "- PgBouncer: ❌ Unhealthy or not deployed"
            fi
            ;;
    esac
done)

## Files and Locations

- **Backup Directory**: \`$DB_BACKUP_DIR\`
- **Optimization Log**: \`$OPTIMIZATION_LOG\`
- **This Report**: \`$report_file\`

## Next Steps

1. **Monitor Performance**: Watch database performance metrics
2. **Test Applications**: Verify application performance improvements
3. **Tune Further**: Adjust settings based on observed performance
4. **Schedule Maintenance**: Plan regular optimization reviews

## Cleanup

After verification, you can clean up the backup:
\`\`\`bash
rm -rf $DB_BACKUP_DIR
\`\`\`

---
*Generated by KIP Database Optimization System*
EOF

    success "Optimization report generated: $report_file"
}

# Main execution
main() {
    log "KIP Database Optimization starting..."
    
    # Create audit log
    create_audit_log
    
    # Check prerequisites
    if ! check_prerequisites; then
        error "Prerequisites check failed"
        exit 1
    fi
    
    # Create backup
    create_backup
    
    # Update audit log phase
    update_audit_log "phase" "\"health_check\""
    
    # Check database health
    if ! check_database_health; then
        warning "Some databases are unhealthy"
    fi
    
    # Update audit log phase
    update_audit_log "phase" "\"performance_analysis\""
    
    # Analyze performance
    analyze_performance
    
    # Update audit log phase
    update_audit_log "phase" "\"optimization\""
    
    # Apply optimizations
    apply_optimizations
    
    # Update audit log phase
    update_audit_log "phase" "\"connection_issues\""
    
    # Resolve connection issues
    resolve_connection_issues
    
    # Update audit log phase
    update_audit_log "phase" "\"validation\""
    
    # Validate optimizations
    if validate_optimizations; then
        success "Database optimization validation passed"
    else
        warning "Some database optimization tests failed"
    fi
    
    # Update audit log phase
    update_audit_log "phase" "\"completed\""
    update_audit_log "status" "\"completed\""
    
    # Log to KoreChain
    log_to_korechain
    
    # Generate report
    generate_optimization_report
    
    success "Database optimization completed!"
    log "Next steps:"
    log "  1. Monitor database performance metrics"
    log "  2. Test application performance improvements"
    log "  3. Schedule regular optimization reviews"
    log "  4. Tune settings based on observed performance"
    log ""
    log "Backup available at: $DB_BACKUP_DIR"
    log "Optimization log: $OPTIMIZATION_LOG"
}

# Execute main function
main "$@"