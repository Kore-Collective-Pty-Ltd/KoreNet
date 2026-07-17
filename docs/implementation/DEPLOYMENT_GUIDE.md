# KoreGateway PASSPORT - Technical Deployment Guide

**Document Version**: 1.0  
**Date**: September 23, 2025  
**Classification**: Technical Implementation Guide  

---

## 🚀 Quick Deployment Guide

### Prerequisites Checklist
- [ ] Node.js 18+ installed
- [ ] Docker & Docker Compose installed
- [ ] Kubernetes cluster access (optional)
- [ ] PostgreSQL 14+ database
- [ ] Redis 6+ cache server
- [ ] SSL certificates for HTTPS

### Environment Setup

#### 1. Repository Setup
```bash
# Clone the repository
git clone https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git
cd KoreNet

# Install dependencies
npm install

# Copy environment configuration
cp .env.example .env
```

#### 2. Environment Configuration
```bash
# .env file configuration
NODE_ENV=production
PORT=8080

# Database Configuration
DATABASE_URL=postgresql://user:password@localhost:5432/koregateway
REDIS_URL=redis://localhost:6379

# Security Configuration
JWT_SECRET=your-jwt-secret-key-here
ENCRYPTION_KEY=your-aes-256-encryption-key

# Quantum Security
QUANTUM_SECURITY_LEVEL=high
POST_QUANTUM_CRYPTO_ENABLED=true

# SWIFT Integration
SWIFT_INTEGRATION_ENABLED=true
SWIFT_NETWORK_URL=https://swift.network/api
SWIFT_CERT_PATH=/path/to/swift/certificates

# Oracle Configuration
ORACLE_ENDPOINTS=https://oracle1.com,https://oracle2.com
IOT_SENSOR_API_KEY=your-iot-api-key

# Monitoring
MONITORING_ENABLED=true
METRICS_PORT=9090
```

#### 3. Database Setup
```sql
-- Create KoreGateway database
CREATE DATABASE koregateway;

-- Create user with permissions
CREATE USER koregateway_user WITH PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE koregateway TO koregateway_user;

-- Initialize schema (automatic via migrations)
```

### Quick Start Options

#### Option 1: Docker Compose (Recommended for Development)
```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f koregateway

# Stop services
docker-compose down
```

#### Option 2: Local Development
```bash
# Build the project
npm run build

# Run database migrations
npm run migrate

# Start the server
npm start

# Server will be available at http://localhost:8080
```

#### Option 3: Kubernetes Deployment
```bash
# Apply Kubernetes manifests
kubectl apply -f k8s/

# Check deployment status
kubectl get pods -n koregateway

# Port forward for testing
kubectl port-forward svc/koregateway-service 8080:80 -n koregateway
```

---

## 🏗️ Infrastructure Deployment

### Docker Compose Configuration

#### Complete docker-compose.yml
```yaml
version: '3.8'

services:
  koregateway:
    build: .
    ports:
      - "8080:8080"
      - "9090:9090"  # Metrics
    environment:
      - NODE_ENV=production
      - DATABASE_URL=postgresql://postgres:password@postgres:5432/koregateway
      - REDIS_URL=redis://redis:6379
    depends_on:
      - postgres
      - redis
    volumes:
      - ./certs:/app/certs:ro
    networks:
      - koregateway-network
    restart: unless-stopped

  postgres:
    image: postgres:15
    environment:
      POSTGRES_DB: koregateway
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./scripts/init-db.sql:/docker-entrypoint-initdb.d/init.sql
    networks:
      - koregateway-network
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    command: redis-server --appendonly yes
    volumes:
      - redis_data:/data
    networks:
      - koregateway-network
    restart: unless-stopped

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
    depends_on:
      - koregateway
    networks:
      - koregateway-network
    restart: unless-stopped

volumes:
  postgres_data:
  redis_data:

networks:
  koregateway-network:
    driver: bridge
```

### Kubernetes Deployment

#### Namespace Configuration
```yaml
# k8s/namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: koregateway
  labels:
    name: koregateway
```

#### Main Application Deployment
```yaml
# k8s/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: koregateway-api
  namespace: koregateway
spec:
  replicas: 3
  selector:
    matchLabels:
      app: koregateway-api
  template:
    metadata:
      labels:
        app: koregateway-api
    spec:
      containers:
      - name: koregateway
        image: koregateway:latest
        ports:
        - containerPort: 8080
        - containerPort: 9090
        env:
        - name: NODE_ENV
          value: "production"
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: koregateway-secrets
              key: database-url
        - name: REDIS_URL
          valueFrom:
            secretKeyRef:
              name: koregateway-secrets
              key: redis-url
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 5
          periodSeconds: 5
```

#### Service Configuration
```yaml
# k8s/service.yaml
apiVersion: v1
kind: Service
metadata:
  name: koregateway-service
  namespace: koregateway
spec:
  selector:
    app: koregateway-api
  ports:
  - name: http
    port: 80
    targetPort: 8080
  - name: metrics
    port: 9090
    targetPort: 9090
  type: LoadBalancer
```

#### Secrets Configuration
```yaml
# k8s/secrets.yaml
apiVersion: v1
kind: Secret
metadata:
  name: koregateway-secrets
  namespace: koregateway
type: Opaque
data:
  database-url: <base64-encoded-database-url>
  redis-url: <base64-encoded-redis-url>
  jwt-secret: <base64-encoded-jwt-secret>
  encryption-key: <base64-encoded-encryption-key>
```

---

## 🔧 Configuration Management

### Security Configuration

#### SSL/TLS Setup
```nginx
# nginx/nginx.conf
upstream koregateway {
    server koregateway:8080;
}

server {
    listen 443 ssl http2;
    server_name api.koregateway.korenet.cloud;

    ssl_certificate /etc/nginx/certs/koregateway.crt;
    ssl_certificate_key /etc/nginx/certs/koregateway.key;
    ssl_protocols TLSv1.3 TLSv1.2;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512;
    ssl_prefer_server_ciphers off;

    location / {
        proxy_pass http://koregateway;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /ws {
        proxy_pass http://koregateway;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

#### Quantum Security Configuration
```typescript
// config/security.ts
export const securityConfig = {
  postQuantumCrypto: {
    enabled: process.env.POST_QUANTUM_CRYPTO_ENABLED === 'true',
    algorithm: 'CRYSTALS-Kyber',
    keySize: 3072
  },
  multiPartyComputation: {
    threshold: parseInt(process.env.MPC_THRESHOLD || '3'),
    nodes: process.env.MPC_NODES?.split(',') || [],
    reconstructionMethod: 'Shamir-Secret-Sharing'
  },
  encryption: {
    algorithm: 'AES-256-GCM',
    keyDerivation: 'PBKDF2',
    iterations: 100000
  }
};
```

### Database Configuration

#### Migration Scripts
```typescript
// migrations/001_initial_schema.ts
export async function up(knex: Knex): Promise<void> {
  // UFG Transactions table
  await knex.schema.createTable('ufg_transactions', (table) => {
    table.uuid('id').primary();
    table.string('version').notNullable();
    table.timestamp('timestamp').notNullable();
    table.string('type').notNullable();
    table.jsonb('amount').notNullable();
    table.jsonb('sender').notNullable();
    table.jsonb('receiver').notNullable();
    table.jsonb('routing').notNullable();
    table.jsonb('compliance').notNullable();
    table.jsonb('metadata');
    table.string('status').notNullable();
    table.jsonb('signatures');
    table.string('hash').notNullable().unique();
    table.timestamps(true, true);
  });

  // Liquidity Pools table
  await knex.schema.createTable('liquidity_pools', (table) => {
    table.uuid('id').primary();
    table.string('tier').notNullable();
    table.string('currency').notNullable();
    table.decimal('balance', 30, 8).notNullable();
    table.decimal('reserved', 30, 8).defaultTo(0);
    table.boolean('is_active').defaultTo(true);
    table.timestamps(true, true);
  });

  // Audit Trail table
  await knex.schema.createTable('audit_trail', (table) => {
    table.uuid('id').primary();
    table.uuid('transaction_id').references('id').inTable('ufg_transactions');
    table.string('action').notNullable();
    table.string('actor').notNullable();
    table.timestamp('timestamp').notNullable();
    table.jsonb('details');
    table.string('signature').notNullable();
    table.timestamps(true, true);
  });
}
```

### Monitoring Configuration

#### Prometheus Metrics
```typescript
// src/monitoring/metrics.ts
import { register, Counter, Histogram, Gauge } from 'prom-client';

export const metrics = {
  httpRequests: new Counter({
    name: 'http_requests_total',
    help: 'Total number of HTTP requests',
    labelNames: ['method', 'route', 'status']
  }),
  
  transactionProcessingTime: new Histogram({
    name: 'transaction_processing_duration_seconds',
    help: 'Transaction processing duration',
    buckets: [0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1, 2, 5]
  }),
  
  activeConnections: new Gauge({
    name: 'websocket_connections_active',
    help: 'Number of active WebSocket connections'
  }),
  
  quantumOperations: new Counter({
    name: 'quantum_operations_total',
    help: 'Total quantum cryptographic operations',
    labelNames: ['operation', 'success']
  })
};

// Register metrics
register.registerMetric(metrics.httpRequests);
register.registerMetric(metrics.transactionProcessingTime);
register.registerMetric(metrics.activeConnections);
register.registerMetric(metrics.quantumOperations);
```

---

## 🚀 Production Deployment

### AWS Deployment

#### EKS Cluster Setup
```bash
# Create EKS cluster
eksctl create cluster \
  --name koregateway-prod \
  --version 1.27 \
  --region us-west-2 \
  --nodegroup-name standard-workers \
  --node-type t3.medium \
  --nodes 3 \
  --nodes-min 1 \
  --nodes-max 10 \
  --managed

# Install AWS Load Balancer Controller
helm repo add eks https://aws.github.io/eks-charts
helm install aws-load-balancer-controller eks/aws-load-balancer-controller \
  -n kube-system \
  --set clusterName=koregateway-prod
```

#### RDS Database Setup
```bash
# Create RDS PostgreSQL instance
aws rds create-db-instance \
  --db-instance-identifier koregateway-prod-db \
  --db-instance-class db.r6g.large \
  --engine postgres \
  --engine-version 15.3 \
  --master-username koregateway \
  --master-user-password <secure-password> \
  --allocated-storage 100 \
  --storage-type gp3 \
  --storage-encrypted \
  --vpc-security-group-ids sg-xxxxxxxxx \
  --db-subnet-group-name koregateway-subnet-group \
  --backup-retention-period 7 \
  --multi-az
```

#### ElastiCache Redis Setup
```bash
# Create ElastiCache Redis cluster
aws elasticache create-replication-group \
  --replication-group-id koregateway-prod-redis \
  --description "KoreGateway Production Redis" \
  --node-type cache.r6g.large \
  --engine redis \
  --engine-version 7.0 \
  --num-cache-clusters 3 \
  --cache-parameter-group-name default.redis7 \
  --subnet-group-name koregateway-cache-subnet-group \
  --security-group-ids sg-xxxxxxxxx \
  --at-rest-encryption-enabled \
  --transit-encryption-enabled
```

### Azure Deployment

#### AKS Cluster Setup
```bash
# Create resource group
az group create --name KoreGateway-Prod --location eastus

# Create AKS cluster
az aks create \
  --resource-group KoreGateway-Prod \
  --name koregateway-prod-aks \
  --node-count 3 \
  --node-vm-size Standard_D4s_v3 \
  --enable-addons monitoring \
  --generate-ssh-keys

# Get credentials
az aks get-credentials --resource-group KoreGateway-Prod --name koregateway-prod-aks
```

#### Azure Database for PostgreSQL
```bash
# Create PostgreSQL server
az postgres flexible-server create \
  --resource-group KoreGateway-Prod \
  --name koregateway-prod-db \
  --admin-user koregateway \
  --admin-password <secure-password> \
  --sku-name Standard_D4s_v3 \
  --tier GeneralPurpose \
  --storage-size 128 \
  --version 15
```

### GCP Deployment

#### GKE Cluster Setup
```bash
# Create GKE cluster
gcloud container clusters create koregateway-prod \
  --zone us-central1-a \
  --num-nodes 3 \
  --machine-type e2-standard-4 \
  --enable-autorepair \
  --enable-autoupgrade \
  --enable-autoscaling \
  --min-nodes 1 \
  --max-nodes 10

# Get credentials
gcloud container clusters get-credentials koregateway-prod --zone us-central1-a
```

#### Cloud SQL PostgreSQL
```bash
# Create Cloud SQL instance
gcloud sql instances create koregateway-prod-db \
  --database-version POSTGRES_15 \
  --tier db-custom-4-16384 \
  --region us-central1 \
  --storage-type SSD \
  --storage-size 100GB \
  --backup-start-time 02:00 \
  --enable-bin-log
```

---

## 🔍 Monitoring & Observability

### Health Checks

#### Application Health Endpoint
```typescript
// src/health/healthCheck.ts
export class HealthCheckService {
  async getHealthStatus(): Promise<HealthStatus> {
    const checks = await Promise.allSettled([
      this.checkDatabase(),
      this.checkRedis(),
      this.checkQuantumSecurity(),
      this.checkExternalServices()
    ]);

    const status: HealthStatus = {
      status: 'healthy',
      timestamp: new Date().toISOString(),
      checks: {
        database: this.getCheckResult(checks[0]),
        redis: this.getCheckResult(checks[1]),
        quantumSecurity: this.getCheckResult(checks[2]),
        externalServices: this.getCheckResult(checks[3])
      }
    };

    status.status = Object.values(status.checks).every(check => check.status === 'healthy') 
      ? 'healthy' 
      : 'unhealthy';

    return status;
  }

  private async checkDatabase(): Promise<CheckResult> {
    try {
      await this.db.raw('SELECT 1');
      return { status: 'healthy', latency: Date.now() };
    } catch (error) {
      return { status: 'unhealthy', error: error.message };
    }
  }
}
```

#### Kubernetes Health Probes
```yaml
livenessProbe:
  httpGet:
    path: /health
    port: 8080
  initialDelaySeconds: 30
  periodSeconds: 10
  timeoutSeconds: 5
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  initialDelaySeconds: 5
  periodSeconds: 5
  timeoutSeconds: 3
  failureThreshold: 3
```

### Logging Configuration

#### Structured Logging
```typescript
// src/utils/logger.ts
import winston from 'winston';

export class Logger {
  private logger: winston.Logger;

  constructor(service: string) {
    this.logger = winston.createLogger({
      level: process.env.LOG_LEVEL || 'info',
      format: winston.format.combine(
        winston.format.timestamp(),
        winston.format.errors({ stack: true }),
        winston.format.json()
      ),
      defaultMeta: { service },
      transports: [
        new winston.transports.File({ filename: 'logs/error.log', level: 'error' }),
        new winston.transports.File({ filename: 'logs/combined.log' }),
        new winston.transports.Console({
          format: winston.format.combine(
            winston.format.colorize(),
            winston.format.simple()
          )
        })
      ]
    });
  }

  info(message: string, meta?: any): void {
    this.logger.info(message, meta);
  }

  error(message: string, meta?: any): void {
    this.logger.error(message, meta);
  }

  warn(message: string, meta?: any): void {
    this.logger.warn(message, meta);
  }
}
```

---

## 🔒 Security Deployment

### Certificate Management

#### SSL Certificate Generation
```bash
# Generate private key
openssl genrsa -out koregateway.key 4096

# Generate certificate signing request
openssl req -new -key koregateway.key -out koregateway.csr \
  -subj "/C=US/ST=CA/L=San Francisco/O=Kore Collective/CN=api.koregateway.korenet.cloud"

# Generate self-signed certificate (for testing)
openssl x509 -req -days 365 -in koregateway.csr -signkey koregateway.key -out koregateway.crt

# For production, use certificates from a trusted CA or Let's Encrypt
```

#### Let's Encrypt with Cert-Manager
```yaml
# cert-manager-issuer.yaml
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: letsencrypt-prod
spec:
  acme:
    server: https://acme-v02.api.letsencrypt.org/directory
    email: bryan@korenet.cloud
    privateKeySecretRef:
      name: letsencrypt-prod
    solvers:
    - http01:
        ingress:
          class: nginx
```

### Security Scanning

#### Container Security Scanning
```bash
# Scan Docker image for vulnerabilities
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
  aquasec/trivy image koregateway:latest

# Scan for secrets
docker run --rm -v $(pwd):/src \
  trufflesecurity/trufflehog filesystem /src
```

#### SAST (Static Application Security Testing)
```bash
# SonarQube analysis
sonar-scanner \
  -Dsonar.projectKey=koregateway \
  -Dsonar.sources=src \
  -Dsonar.host.url=http://localhost:9000 \
  -Dsonar.login=your-token
```

---

## 🔄 Backup & Recovery

### Database Backup

#### Automated Backup Script
```bash
#!/bin/bash
# backup-database.sh

BACKUP_DIR="/backups/postgresql"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="koregateway_backup_${TIMESTAMP}.sql"

# Create backup directory
mkdir -p $BACKUP_DIR

# Perform backup
pg_dump -h $DB_HOST -U $DB_USER -d koregateway > $BACKUP_DIR/$BACKUP_FILE

# Compress backup
gzip $BACKUP_DIR/$BACKUP_FILE

# Upload to S3 (if using AWS)
aws s3 cp $BACKUP_DIR/$BACKUP_FILE.gz s3://koregateway-backups/database/

# Clean up local files older than 7 days
find $BACKUP_DIR -name "*.gz" -mtime +7 -delete

echo "Backup completed: $BACKUP_FILE.gz"
```

#### Recovery Procedure
```bash
#!/bin/bash
# restore-database.sh

BACKUP_FILE=$1

if [ -z "$BACKUP_FILE" ]; then
  echo "Usage: $0 <backup_file>"
  exit 1
fi

# Download from S3 if needed
if [[ $BACKUP_FILE == s3://* ]]; then
  aws s3 cp $BACKUP_FILE ./temp_backup.sql.gz
  BACKUP_FILE="./temp_backup.sql.gz"
fi

# Decompress if needed
if [[ $BACKUP_FILE == *.gz ]]; then
  gunzip $BACKUP_FILE
  BACKUP_FILE="${BACKUP_FILE%.gz}"
fi

# Restore database
psql -h $DB_HOST -U $DB_USER -d koregateway < $BACKUP_FILE

echo "Database restore completed"
```

### Application State Backup

#### Redis Backup
```bash
# Create Redis backup
redis-cli --rdb /backups/redis/dump_$(date +%Y%m%d_%H%M%S).rdb

# Automated Redis backup script
#!/bin/bash
REDIS_HOST="localhost"
REDIS_PORT="6379"
BACKUP_DIR="/backups/redis"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

redis-cli -h $REDIS_HOST -p $REDIS_PORT --rdb $BACKUP_DIR/dump_${TIMESTAMP}.rdb
gzip $BACKUP_DIR/dump_${TIMESTAMP}.rdb
```

---

## 📊 Performance Tuning

### Application Performance

#### Node.js Optimization
```typescript
// Performance configuration
const performanceConfig = {
  // Event loop monitoring
  eventLoopDelay: {
    warn: 10, // milliseconds
    error: 50
  },
  
  // Memory monitoring
  memory: {
    rss: 1024 * 1024 * 1024, // 1GB
    heapUsed: 512 * 1024 * 1024, // 512MB
    external: 200 * 1024 * 1024 // 200MB
  },
  
  // Connection pooling
  database: {
    pool: {
      min: 2,
      max: 20,
      acquireTimeoutMillis: 30000,
      createTimeoutMillis: 30000,
      destroyTimeoutMillis: 5000,
      idleTimeoutMillis: 30000,
      reapIntervalMillis: 1000
    }
  }
};
```

#### Database Optimization
```sql
-- Index optimization
CREATE INDEX CONCURRENTLY idx_ufg_transactions_status ON ufg_transactions(status);
CREATE INDEX CONCURRENTLY idx_ufg_transactions_timestamp ON ufg_transactions(timestamp);
CREATE INDEX CONCURRENTLY idx_ufg_transactions_hash ON ufg_transactions(hash);

-- Partitioning for large tables
CREATE TABLE ufg_transactions_y2025m09 PARTITION OF ufg_transactions
FOR VALUES FROM ('2025-09-01') TO ('2025-10-01');

-- Query optimization
EXPLAIN ANALYZE SELECT * FROM ufg_transactions 
WHERE status = 'PENDING' AND timestamp > NOW() - INTERVAL '1 hour';
```

### System Performance

#### Resource Limits
```yaml
# Kubernetes resource limits
resources:
  requests:
    memory: "512Mi"
    cpu: "250m"
  limits:
    memory: "2Gi"
    cpu: "1000m"
```

#### Auto-scaling Configuration
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: koregateway-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: koregateway-api
  minReplicas: 3
  maxReplicas: 50
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

---

## 🚀 Go-Live Checklist

### Pre-Deployment Checklist
- [ ] All tests passing (unit, integration, e2e)
- [ ] Security audit completed
- [ ] Performance testing completed
- [ ] Database migrations tested
- [ ] SSL certificates installed
- [ ] Monitoring and alerting configured
- [ ] Backup procedures tested
- [ ] Documentation updated
- [ ] Team training completed

### Deployment Checklist
- [ ] Blue-green deployment strategy planned
- [ ] Database backup created
- [ ] Traffic routing configured
- [ ] Health checks verified
- [ ] Rollback procedure prepared
- [ ] Stakeholders notified
- [ ] Support team on standby

### Post-Deployment Checklist
- [ ] All services healthy
- [ ] Performance metrics within targets
- [ ] No error spikes in logs
- [ ] User acceptance testing passed
- [ ] Load testing under production traffic
- [ ] Documentation updated with production URLs
- [ ] Team debriefing completed

---

**This deployment guide provides a comprehensive approach to deploying the KoreGateway PASSPORT system in various environments, from development to production-scale implementations.**

*© 2025 Kore Collective Pty Ltd. All rights reserved.*