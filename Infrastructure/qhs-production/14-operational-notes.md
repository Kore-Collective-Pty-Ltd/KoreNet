# QHS Operational Notes
## High-Availability, Secrets Management & Key Operations

### High-Availability Architecture

#### Multi-Region Deployment Strategy

**Primary Regions:**
- **US-East (Primary)**: AWS us-east-1 / Azure East US
- **EU-West (Secondary)**: AWS eu-west-1 / Azure West Europe  
- **APAC (Tertiary)**: AWS ap-southeast-1 / Azure Southeast Asia

**Cross-Region Replication:**
```yaml
# Global load balancer configuration
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: qhs-global-routing
spec:
  hosts:
  - api.qhs.korenet.tech
  http:
  - match:
    - headers:
        region:
          exact: us-east
    route:
    - destination:
        host: qhs-api-us-east.korenet.tech
        port:
          number: 443
      weight: 100
  - match:
    - headers:
        region:
          exact: eu-west
    route:
    - destination:
        host: qhs-api-eu-west.korenet.tech
        port:
          number: 443
      weight: 100
  - route:  # Default routing with health-based failover
    - destination:
        host: qhs-api-us-east.korenet.tech
        port:
          number: 443
      weight: 70
    - destination:
        host: qhs-api-eu-west.korenet.tech
        port:
          number: 443
      weight: 30
```

#### Database High-Availability

**PostgreSQL Cluster Configuration:**
```yaml
# PostgreSQL HA with Patroni
apiVersion: postgresql.cnpg.io/v1
kind: Cluster
metadata:
  name: qhs-postgresql-cluster
  namespace: qhs
spec:
  instances: 3
  primaryUpdateStrategy: unsupervised
  
  postgresql:
    parameters:
      max_connections: "200"
      shared_buffers: "256MB"
      effective_cache_size: "1GB"
      maintenance_work_mem: "64MB"
      checkpoint_completion_target: "0.9"
      wal_buffers: "16MB"
      default_statistics_target: "100"
      random_page_cost: "1.1"
      effective_io_concurrency: "200"
      work_mem: "4MB"
      min_wal_size: "1GB"
      max_wal_size: "4GB"
      
  bootstrap:
    initdb:
      database: qhs_quantum
      owner: qhs_user
      secret:
        name: qhs-postgresql-credentials
        
  storage:
    size: 100Gi
    storageClass: premium-ssd
    
  monitoring:
    enabled: true
    
  backup:
    retentionPolicy: "30d"
    barmanObjectStore:
      destinationPath: "s3://qhs-backups/postgresql"
      s3Credentials:
        accessKeyId:
          name: backup-credentials
          key: ACCESS_KEY_ID
        secretAccessKey:
          name: backup-credentials
          key: SECRET_ACCESS_KEY
      wal:
        retention: "7d"
      data:
        retention: "30d"
```

#### Redis High-Availability

**Redis Sentinel Configuration:**
```yaml
# Redis HA with Sentinel
apiVersion: v1
kind: ConfigMap
metadata:
  name: redis-sentinel-config
  namespace: qhs
data:
  sentinel.conf: |
    port 26379
    sentinel monitor qhs-redis redis-master 6379 2
    sentinel down-after-milliseconds qhs-redis 5000
    sentinel failover-timeout qhs-redis 10000
    sentinel parallel-syncs qhs-redis 1
    sentinel auth-pass qhs-redis ${REDIS_PASSWORD}
    
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: redis-sentinel
  namespace: qhs
spec:
  serviceName: redis-sentinel
  replicas: 3
  selector:
    matchLabels:
      app: redis-sentinel
  template:
    metadata:
      labels:
        app: redis-sentinel
    spec:
      containers:
      - name: redis-sentinel
        image: redis:7-alpine
        command:
        - redis-sentinel
        - /etc/redis/sentinel.conf
        ports:
        - containerPort: 26379
        volumeMounts:
        - name: config
          mountPath: /etc/redis
        env:
        - name: REDIS_PASSWORD
          valueFrom:
            secretKeyRef:
              name: redis-credentials
              key: password
      volumes:
      - name: config
        configMap:
          name: redis-sentinel-config
```

### Secrets Management

#### Azure Key Vault Integration

**Key Vault Configuration:**
```yaml
# Azure Key Vault CSI Driver
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: qhs-azure-keyvault
  namespace: qhs
spec:
  provider: azure
  parameters:
    usePodIdentity: "false"
    useVMManagedIdentity: "true"
    userAssignedIdentityClientID: "${AZURE_CLIENT_ID}"
    keyvaultName: "korenet-qhs-vault"
    cloudName: ""
    objects: |
      array:
        - |
          objectName: qhs-jwt-secret
          objectType: secret
          objectVersion: ""
        - |
          objectName: qhs-encryption-key
          objectType: secret
          objectVersion: ""
        - |
          objectName: qhs-hsm-connection
          objectType: secret
          objectVersion: ""
        - |
          objectName: qhs-sovereign-cert-ecb
          objectType: certificate
          objectVersion: ""
        - |
          objectName: qhs-sovereign-cert-fed
          objectType: certificate
          objectVersion: ""
    tenantId: "${AZURE_TENANT_ID}"
  secretObjects:
  - secretName: qhs-secrets
    type: Opaque
    data:
    - objectName: qhs-jwt-secret
      key: jwt-secret
    - objectName: qhs-encryption-key
      key: encryption-key
    - objectName: qhs-hsm-connection
      key: hsm-connection
  - secretName: qhs-sovereign-certs
    type: kubernetes.io/tls
    data:
    - objectName: qhs-sovereign-cert-ecb
      key: tls.crt
    - objectName: qhs-sovereign-cert-fed
      key: tls.key
```

#### Kubernetes Secrets Encryption

**Encryption at Rest Configuration:**
```yaml
# EncryptionConfiguration for etcd
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
- resources:
  - secrets
  providers:
  - aescbc:
      keys:
      - name: key1
        secret: ${ETCD_ENCRYPTION_KEY}
  - identity: {}
```

#### Secret Rotation Automation

**Automated Secret Rotation Script:**
```bash
#!/bin/bash
# Automated secret rotation for QHS

set -e

NAMESPACE="qhs"
KEY_VAULT="korenet-qhs-vault"
ROTATION_LOG="/var/log/qhs-secret-rotation.log"

log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" | tee -a $ROTATION_LOG
}

rotate_jwt_secret() {
    log "Starting JWT secret rotation"
    
    # Generate new JWT secret
    NEW_JWT_SECRET=$(openssl rand -base64 64)
    
    # Update in Azure Key Vault
    az keyvault secret set \
        --vault-name $KEY_VAULT \
        --name qhs-jwt-secret \
        --value "$NEW_JWT_SECRET"
    
    # Trigger pod restart to pick up new secret
    kubectl rollout restart deployment/qhs-api -n $NAMESPACE
    kubectl rollout restart deployment/qpm -n $NAMESPACE
    
    # Wait for rollout to complete
    kubectl rollout status deployment/qhs-api -n $NAMESPACE --timeout=300s
    kubectl rollout status deployment/qpm -n $NAMESPACE --timeout=300s
    
    log "JWT secret rotation completed"
}

rotate_encryption_key() {
    log "Starting encryption key rotation"
    
    # Generate new encryption key
    NEW_ENCRYPTION_KEY=$(openssl rand -base64 32)
    
    # Update in Azure Key Vault
    az keyvault secret set \
        --vault-name $KEY_VAULT \
        --name qhs-encryption-key \
        --value "$NEW_ENCRYPTION_KEY"
    
    # Note: Encryption key rotation requires careful data migration
    # This is a simplified example - production requires data re-encryption
    
    log "Encryption key rotation completed"
}

rotate_certificates() {
    log "Starting certificate rotation"
    
    # Check certificate expiry
    CERT_EXPIRY=$(kubectl get secret qhs-sovereign-certs -n $NAMESPACE -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -enddate | cut -d= -f2)
    EXPIRY_EPOCH=$(date -d "$CERT_EXPIRY" +%s)
    CURRENT_EPOCH=$(date +%s)
    DAYS_UNTIL_EXPIRY=$(( (EXPIRY_EPOCH - CURRENT_EPOCH) / 86400 ))
    
    if [ $DAYS_UNTIL_EXPIRY -lt 30 ]; then
        log "Certificate expires in $DAYS_UNTIL_EXPIRY days, initiating renewal"
        
        # Generate new certificate request
        openssl req -new -key /tmp/qhs.key -out /tmp/qhs.csr -subj "/CN=api.qhs.korenet.tech"
        
        # Submit to CA (implementation depends on CA)
        # This is a placeholder - actual implementation varies by CA
        
        log "Certificate renewal initiated"
    else
        log "Certificate valid for $DAYS_UNTIL_EXPIRY days, no rotation needed"
    fi
}

# Main rotation logic
case "${1:-all}" in
    jwt)
        rotate_jwt_secret
        ;;
    encryption)
        rotate_encryption_key
        ;;
    certificates)
        rotate_certificates
        ;;
    all)
        rotate_jwt_secret
        rotate_encryption_key
        rotate_certificates
        ;;
    *)
        echo "Usage: $0 {jwt|encryption|certificates|all}"
        exit 1
        ;;
esac

log "Secret rotation process completed"
```

### HSM/PKCS#11 Integration

#### YubiHSM2 Configuration

**HSM Connection Setup:**
```yaml
# YubiHSM2 connector configuration
apiVersion: v1
kind: ConfigMap
metadata:
  name: yubihsm-config
  namespace: qhs
data:
  yubihsm_pkcs11.conf: |
    # YubiHSM PKCS#11 Configuration
    connector = yhsm://hsm.korenet.tech:12345
    debug
    
  yubihsm2.conf: |
    # YubiHSM2 Configuration
    connector = yhsm://hsm.korenet.tech:12345
    
---
# HSM integration deployment
apiVersion: apps/v1
kind: Deployment
metadata:
  name: qhs-hsm-proxy
  namespace: qhs
spec:
  replicas: 2
  selector:
    matchLabels:
      app: qhs-hsm-proxy
  template:
    metadata:
      labels:
        app: qhs-hsm-proxy
    spec:
      containers:
      - name: hsm-proxy
        image: korenet/yubihsm-proxy:latest
        ports:
        - containerPort: 12345
        env:
        - name: HSM_DEVICE
          value: "/dev/yubihsm"
        - name: HSM_AUTH_KEY
          valueFrom:
            secretKeyRef:
              name: hsm-credentials
              key: auth-key
        volumeMounts:
        - name: hsm-config
          mountPath: /etc/yubihsm
        - name: hsm-device
          mountPath: /dev/yubihsm
        securityContext:
          privileged: true
      volumes:
      - name: hsm-config
        configMap:
          name: yubihsm-config
      - name: hsm-device
        hostPath:
          path: /dev/yubihsm
          type: CharDevice
```

#### PKCS#11 Key Operations

**Key Generation and Management:**
```bash
#!/bin/bash
# HSM key management operations

HSM_SLOT="0"
HSM_PIN="${HSM_PIN}"
PKCS11_LIB="/usr/lib/x86_64-linux-gnu/pkcs11/yubihsm_pkcs11.so"

# Generate RSA-4096 key pair
generate_rsa_key() {
    local key_label=$1
    
    pkcs11-tool --module $PKCS11_LIB \
        --slot $HSM_SLOT \
        --login --pin $HSM_PIN \
        --keypairgen \
        --key-type rsa:4096 \
        --label "$key_label" \
        --id $(openssl rand -hex 4)
}

# Generate ECDSA key pair (for quantum-safe signatures)
generate_ecdsa_key() {
    local key_label=$1
    
    pkcs11-tool --module $PKCS11_LIB \
        --slot $HSM_SLOT \
        --login --pin $HSM_PIN \
        --keypairgen \
        --key-type EC:secp384r1 \
        --label "$key_label" \
        --id $(openssl rand -hex 4)
}

# List keys in HSM
list_keys() {
    pkcs11-tool --module $PKCS11_LIB \
        --slot $HSM_SLOT \
        --login --pin $HSM_PIN \
        --list-objects --type privkey
}

# Sign data using HSM key
sign_data() {
    local key_id=$1
    local data_file=$2
    local signature_file=$3
    
    pkcs11-tool --module $PKCS11_LIB \
        --slot $HSM_SLOT \
        --login --pin $HSM_PIN \
        --sign \
        --id $key_id \
        --mechanism SHA384-RSA-PKCS \
        --input-file $data_file \
        --output-file $signature_file
}

# Key rotation
rotate_key() {
    local old_key_label=$1
    local new_key_label=$2
    
    # Generate new key
    generate_rsa_key "$new_key_label"
    
    # Update application configuration to use new key
    kubectl patch secret qhs-secrets -n qhs \
        --type='json' \
        -p='[{"op": "replace", "path": "/data/signing-key-id", "value": "'$(echo -n "$new_key_label" | base64)'"}]'
    
    # Restart applications to pick up new key
    kubectl rollout restart deployment/qhs-api -n qhs
    kubectl rollout restart deployment/qpm -n qhs
    
    # Wait for rollout
    kubectl rollout status deployment/qhs-api -n qhs --timeout=300s
    kubectl rollout status deployment/qpm -n qhs --timeout=300s
    
    # Archive old key (don't delete immediately for rollback capability)
    echo "Old key $old_key_label archived. Manual deletion required after validation period."
}

# HSM health check
hsm_health_check() {
    # Check HSM connectivity
    pkcs11-tool --module $PKCS11_LIB --list-slots
    
    # Check key accessibility
    pkcs11-tool --module $PKCS11_LIB \
        --slot $HSM_SLOT \
        --login --pin $HSM_PIN \
        --list-objects --type privkey | head -5
    
    # Performance test
    echo "HSM Performance Test" > /tmp/test_data
    time sign_data "01" "/tmp/test_data" "/tmp/test_signature"
    rm -f /tmp/test_data /tmp/test_signature
}

# Main execution
case "${1:-health}" in
    generate-rsa)
        generate_rsa_key "${2:-qhs-signing-key-$(date +%Y%m%d)}"
        ;;
    generate-ecdsa)
        generate_ecdsa_key "${2:-qhs-ecdsa-key-$(date +%Y%m%d)}"
        ;;
    list)
        list_keys
        ;;
    rotate)
        rotate_key "$2" "$3"
        ;;
    health)
        hsm_health_check
        ;;
    *)
        echo "Usage: $0 {generate-rsa|generate-ecdsa|list|rotate|health} [args...]"
        exit 1
        ;;
esac
```

### NATO-Grade Channels

#### Secure Communication Architecture

**mTLS Configuration:**
```yaml
# Mutual TLS configuration for service-to-service communication
apiVersion: networking.istio.io/v1beta1
kind: PeerAuthentication
metadata:
  name: qhs-mtls
  namespace: qhs
spec:
  mtls:
    mode: STRICT

---
apiVersion: security.istio.io/v1beta1
kind: AuthorizationPolicy
metadata:
  name: qhs-authz
  namespace: qhs
spec:
  rules:
  - from:
    - source:
        principals: ["cluster.local/ns/qhs/sa/qhs-api"]
    to:
    - operation:
        methods: ["GET", "POST"]
    when:
    - key: source.certificate_fingerprint
      values: ["${EXPECTED_CERT_FINGERPRINT}"]
```

#### Network Segmentation

**Network Policies:**
```yaml
# Strict network segmentation
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: qhs-network-policy
  namespace: qhs
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: ingress-nginx
    ports:
    - protocol: TCP
      port: 8080
    - protocol: TCP
      port: 8081
  - from:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: qhs-api
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: qpm
    ports:
    - protocol: TCP
      port: 8080
    - protocol: TCP
      port: 8081
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          name: korenet
    ports:
    - protocol: TCP
      port: 5432  # PostgreSQL
    - protocol: TCP
      port: 6379  # Redis
    - protocol: TCP
      port: 5672  # RabbitMQ
  - to: []  # Allow external sovereign endpoints
    ports:
    - protocol: TCP
      port: 443
    - protocol: TCP
      port: 53   # DNS
    - protocol: UDP
      port: 53   # DNS
```

### Performance Optimization

#### JVM Tuning for .NET Core

**.NET Core Performance Configuration:**
```yaml
env:
- name: DOTNET_GCServer
  value: "1"
- name: DOTNET_GCConcurrent
  value: "1"
- name: DOTNET_GCRetainVM
  value: "1"
- name: DOTNET_ThreadPool_ForceMinWorkerThreads
  value: "100"
- name: DOTNET_ThreadPool_ForceMaxWorkerThreads
  value: "1000"
- name: ASPNETCORE_Kestrel__Limits__MaxConcurrentConnections
  value: "1000"
- name: ASPNETCORE_Kestrel__Limits__MaxConcurrentUpgradedConnections
  value: "1000"
```

#### Database Connection Pooling

**Connection Pool Optimization:**
```yaml
env:
- name: ConnectionStrings__DefaultConnection
  value: "Host=postgresql;Port=5432;Database=qhs_quantum;Username=qhs_user;Password=${DB_PASSWORD};Pooling=true;MinPoolSize=10;MaxPoolSize=100;ConnectionLifetime=300;CommandTimeout=30"
- name: Redis__Configuration
  value: "redis-master:6379,abortConnect=false,connectRetry=3,connectTimeout=5000,syncTimeout=5000"
```

#### Quantum Lock Performance Tuning

**QPM Performance Configuration:**
```yaml
env:
- name: QPM_MAX_CONCURRENT_THREADS
  value: "50000"
- name: QPM_QUANTUM_LOCK_TIMEOUT_MICROSECONDS
  value: "50"
- name: QPM_BATCH_SIZE
  value: "1000"
- name: QPM_BUFFER_SIZE
  value: "10000"
- name: QPM_WORKER_THREADS
  value: "100"
- name: QPM_IO_THREADS
  value: "50"
```

### Monitoring & Observability

#### Custom Metrics Collection

**Prometheus Custom Metrics:**
```yaml
# ServiceMonitor for custom QHS metrics
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: qhs-metrics
  namespace: qhs
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: qhs-api
  endpoints:
  - port: metrics
    interval: 15s
    path: /metrics
    scrapeTimeout: 10s
  - port: metrics
    interval: 15s
    path: /qpm/metrics
    scrapeTimeout: 10s
```

#### Distributed Tracing

**Jaeger Tracing Configuration:**
```yaml
env:
- name: JAEGER_AGENT_HOST
  value: "jaeger-agent"
- name: JAEGER_AGENT_PORT
  value: "6831"
- name: JAEGER_SAMPLER_TYPE
  value: "probabilistic"
- name: JAEGER_SAMPLER_PARAM
  value: "0.1"
- name: JAEGER_SERVICE_NAME
  value: "qhs-api"
```

### Backup & Recovery

#### Automated Backup Strategy

**Database Backup Configuration:**
```bash
#!/bin/bash
# Automated database backup script

BACKUP_DIR="/backups/qhs"
RETENTION_DAYS=30
S3_BUCKET="s3://qhs-backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# Create backup directory
mkdir -p $BACKUP_DIR

# PostgreSQL backup
kubectl exec -n qhs postgresql-primary-0 -- pg_dump -U qhs_user qhs_quantum | gzip > $BACKUP_DIR/qhs_quantum_$TIMESTAMP.sql.gz

# Redis backup
kubectl exec -n qhs redis-master-0 -- redis-cli BGSAVE
kubectl cp qhs/redis-master-0:/data/dump.rdb $BACKUP_DIR/redis_$TIMESTAMP.rdb

# Configuration backup
kubectl get configmap,secret -n qhs -o yaml > $BACKUP_DIR/k8s_config_$TIMESTAMP.yaml

# Upload to S3
aws s3 sync $BACKUP_DIR $S3_BUCKET/daily/

# Cleanup old backups
find $BACKUP_DIR -name "*.gz" -mtime +$RETENTION_DAYS -delete
find $BACKUP_DIR -name "*.rdb" -mtime +$RETENTION_DAYS -delete
find $BACKUP_DIR -name "*.yaml" -mtime +$RETENTION_DAYS -delete

echo "Backup completed: $TIMESTAMP"
```

#### Point-in-Time Recovery

**Recovery Procedure:**
```bash
#!/bin/bash
# Point-in-time recovery script

RECOVERY_TIMESTAMP=$1
BACKUP_DIR="/backups/qhs"
S3_BUCKET="s3://qhs-backups"

if [ -z "$RECOVERY_TIMESTAMP" ]; then
    echo "Usage: $0 <YYYYMMDD_HHMMSS>"
    exit 1
fi

# Download backup from S3
aws s3 cp $S3_BUCKET/daily/qhs_quantum_$RECOVERY_TIMESTAMP.sql.gz $BACKUP_DIR/
aws s3 cp $S3_BUCKET/daily/redis_$RECOVERY_TIMESTAMP.rdb $BACKUP_DIR/

# Scale down applications
kubectl scale deployment qhs-api --replicas=0 -n qhs
kubectl scale deployment qpm --replicas=0 -n qhs

# Restore PostgreSQL
gunzip -c $BACKUP_DIR/qhs_quantum_$RECOVERY_TIMESTAMP.sql.gz | \
kubectl exec -i -n qhs postgresql-primary-0 -- psql -U qhs_user qhs_quantum

# Restore Redis
kubectl cp $BACKUP_DIR/redis_$RECOVERY_TIMESTAMP.rdb qhs/redis-master-0:/data/dump.rdb
kubectl exec -n qhs redis-master-0 -- redis-cli DEBUG RESTART

# Scale up applications
kubectl scale deployment qhs-api --replicas=3 -n qhs
kubectl scale deployment qpm --replicas=4 -n qhs

# Verify recovery
kubectl rollout status deployment/qhs-api -n qhs --timeout=300s
kubectl rollout status deployment/qpm -n qhs --timeout=300s

echo "Recovery completed for timestamp: $RECOVERY_TIMESTAMP"
```

### Capacity Planning

#### Resource Scaling Guidelines

**Scaling Thresholds:**
```yaml
# HPA with custom metrics
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: qhs-api-hpa-advanced
  namespace: qhs
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: qhs-api
  minReplicas: 3
  maxReplicas: 100
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 60
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 70
  - type: Pods
    pods:
      metric:
        name: qhs_quantum_lock_latency_microseconds
      target:
        type: AverageValue
        averageValue: "50"
  - type: Pods
    pods:
      metric:
        name: qhs_transactions_per_second
      target:
        type: AverageValue
        averageValue: "1000"
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 60
      policies:
      - type: Percent
        value: 100
        periodSeconds: 15
      - type: Pods
        value: 10
        periodSeconds: 15
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
      - type: Percent
        value: 10
        periodSeconds: 60
```

#### Vertical Pod Autoscaling

**VPA Configuration:**
```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: qhs-api-vpa
  namespace: qhs
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: qhs-api
  updatePolicy:
    updateMode: "Auto"
  resourcePolicy:
    containerPolicies:
    - containerName: qhs-api
      minAllowed:
        cpu: 500m
        memory: 512Mi
      maxAllowed:
        cpu: 4000m
        memory: 8Gi
      controlledResources: ["cpu", "memory"]
```

---

**Operational Notes Version:** 6.0.0  
**Last Updated:** August 8, 2025  
**Next Review Date:** September 8, 2025  
**Owner:** Platform Team  
**Approved By:** Chief Technology Officer
