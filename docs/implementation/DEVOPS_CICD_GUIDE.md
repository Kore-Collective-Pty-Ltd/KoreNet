# KoreGateway PASSPORT - DevOps and CI/CD Implementation Guide

**Document Version**: 1.0  
**Date**: September 23, 2025  
**Classification**: DevOps Implementation Guide  

---

## 🔄 CI/CD Pipeline Architecture

### Overview

The KoreGateway PASSPORT system implements a comprehensive DevOps pipeline that ensures secure, reliable, and automated deployment across multiple environments. This guide provides detailed implementation instructions for setting up continuous integration and continuous deployment processes.

### Pipeline Stages

```mermaid
graph LR
    A[Source Code] --> B[Build & Test]
    B --> C[Security Scan]
    C --> D[Container Build]
    D --> E[Deploy to Dev]
    E --> F[Integration Tests]
    F --> G[Deploy to Staging]
    G --> H[Load Testing]
    H --> I[Deploy to Production]
    I --> J[Health Checks]
```

---

## 🛠️ GitHub Actions Configuration

### Main Workflow File

```yaml
# .github/workflows/ci-cd.yml
name: KoreGateway CI/CD Pipeline

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]
  workflow_dispatch:

env:
  NODE_VERSION: '18'
  REGISTRY: ghcr.io
  IMAGE_NAME: kore-collective-pty-ltd/koregateway

jobs:
  test:
    name: Run Tests
    runs-on: ubuntu-latest
    
    services:
      postgres:
        image: postgres:15
        env:
          POSTGRES_PASSWORD: postgres
          POSTGRES_DB: koregateway_test
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
      
      redis:
        image: redis:7
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Setup Node.js
        uses: actions/setup-node@v4
        with:
          node-version: ${{ env.NODE_VERSION }}
          cache: 'npm'

      - name: Install dependencies
        run: npm ci

      - name: Run linting
        run: npm run lint

      - name: Run type checking
        run: npm run type-check

      - name: Run unit tests
        run: npm run test:unit
        env:
          DATABASE_URL: postgresql://postgres:<redacted:rotate>@localhost:5432/koregateway_test
          REDIS_URL: redis://localhost:6379

      - name: Run integration tests
        run: npm run test:integration
        env:
          DATABASE_URL: postgresql://postgres:<redacted:rotate>@localhost:5432/koregateway_test
          REDIS_URL: redis://localhost:6379

      - name: Generate test coverage
        run: npm run test:coverage

      - name: Upload coverage to Codecov
        uses: codecov/codecov-action@v3
        with:
          file: ./coverage/lcov.info
          fail_ci_if_error: true

  security-scan:
    name: Security Scanning
    runs-on: ubuntu-latest
    needs: test

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Run Trivy vulnerability scanner
        uses: aquasecurity/trivy-action@master
        with:
          scan-type: 'fs'
          scan-ref: '.'
          format: 'sarif'
          output: 'trivy-results.sarif'

      - name: Upload Trivy scan results to GitHub Security tab
        uses: github/codeql-action/upload-sarif@v2
        with:
          sarif_file: 'trivy-results.sarif'

      - name: Run Snyk to check for vulnerabilities
        uses: snyk/actions/node@master
        env:
          SNYK_TOKEN: ${{ secrets.SNYK_TOKEN }}
        with:
          args: --severity-threshold=high

      - name: CodeQL Analysis
        uses: github/codeql-action/analyze@v2
        with:
          languages: typescript

  build:
    name: Build and Push Container
    runs-on: ubuntu-latest
    needs: [test, security-scan]
    if: github.ref == 'refs/heads/main' || github.ref == 'refs/heads/develop'

    outputs:
      image-tag: ${{ steps.meta.outputs.tags }}
      image-digest: ${{ steps.build.outputs.digest }}

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v3

      - name: Log in to Container Registry
        uses: docker/login-action@v3
        with:
          registry: ${{ env.REGISTRY }}
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Extract metadata
        id: meta
        uses: docker/metadata-action@v5
        with:
          images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
          tags: |
            type=ref,event=branch
            type=ref,event=pr
            type=sha,prefix={{branch}}-
            type=raw,value=latest,enable={{is_default_branch}}

      - name: Build and push Docker image
        id: build
        uses: docker/build-push-action@v5
        with:
          context: .
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
          platforms: linux/amd64,linux/arm64

      - name: Generate SBOM
        uses: anchore/sbom-action@v0
        with:
          image: ${{ steps.meta.outputs.tags }}
          format: spdx-json
          output-file: sbom.spdx.json

      - name: Upload SBOM
        uses: actions/upload-artifact@v3
        with:
          name: sbom
          path: sbom.spdx.json

  deploy-dev:
    name: Deploy to Development
    runs-on: ubuntu-latest
    needs: build
    if: github.ref == 'refs/heads/develop'
    environment: development

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-west-2

      - name: Update kubeconfig
        run: aws eks update-kubeconfig --name koregateway-dev --region us-west-2

      - name: Deploy to EKS
        run: |
          helm upgrade --install koregateway-dev ./helm/koregateway \
            --namespace koregateway-dev \
            --create-namespace \
            --set image.repository=${{ env.REGISTRY }}/${{ env.IMAGE_NAME }} \
            --set image.tag=${{ github.sha }} \
            --set environment=development \
            --values ./helm/values-dev.yaml

      - name: Wait for deployment
        run: kubectl rollout status deployment/koregateway-api -n koregateway-dev

      - name: Run smoke tests
        run: |
          kubectl wait --for=condition=ready pod -l app=koregateway-api -n koregateway-dev --timeout=300s
          npm run test:smoke -- --endpoint https://api-dev.koregateway.korenet.cloud

  deploy-staging:
    name: Deploy to Staging
    runs-on: ubuntu-latest
    needs: build
    if: github.ref == 'refs/heads/main'
    environment: staging

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-west-2

      - name: Update kubeconfig
        run: aws eks update-kubeconfig --name koregateway-staging --region us-west-2

      - name: Deploy to EKS
        run: |
          helm upgrade --install koregateway-staging ./helm/koregateway \
            --namespace koregateway-staging \
            --create-namespace \
            --set image.repository=${{ env.REGISTRY }}/${{ env.IMAGE_NAME }} \
            --set image.tag=${{ github.sha }} \
            --set environment=staging \
            --values ./helm/values-staging.yaml

      - name: Wait for deployment
        run: kubectl rollout status deployment/koregateway-api -n koregateway-staging

      - name: Run E2E tests
        run: npm run test:e2e -- --endpoint https://api-staging.koregateway.korenet.cloud

      - name: Run load tests
        run: |
          kubectl apply -f k6-load-test.yaml -n koregateway-staging
          kubectl wait --for=condition=complete job/k6-load-test -n koregateway-staging --timeout=600s

  deploy-production:
    name: Deploy to Production
    runs-on: ubuntu-latest
    needs: [build, deploy-staging]
    if: github.ref == 'refs/heads/main'
    environment: production

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-west-2

      - name: Update kubeconfig
        run: aws eks update-kubeconfig --name koregateway-prod --region us-west-2

      - name: Blue-Green Deployment
        run: |
          # Deploy to green environment
          helm upgrade --install koregateway-green ./helm/koregateway \
            --namespace koregateway-prod \
            --set image.repository=${{ env.REGISTRY }}/${{ env.IMAGE_NAME }} \
            --set image.tag=${{ github.sha }} \
            --set environment=production \
            --set deployment.color=green \
            --values ./helm/values-prod.yaml

          # Wait for green deployment
          kubectl rollout status deployment/koregateway-api-green -n koregateway-prod

          # Health check green deployment
          kubectl wait --for=condition=ready pod -l app=koregateway-api,color=green -n koregateway-prod --timeout=300s

          # Switch traffic to green
          kubectl patch service koregateway-service -n koregateway-prod -p '{"spec":{"selector":{"color":"green"}}}'

          # Wait and verify
          sleep 30
          curl -f https://api.koregateway.korenet.cloud/health

          # Remove blue deployment
          kubectl delete deployment koregateway-api-blue -n koregateway-prod --ignore-not-found=true

      - name: Post-deployment verification
        run: |
          npm run test:smoke -- --endpoint https://api.koregateway.korenet.cloud
          npm run test:monitoring -- --endpoint https://api.koregateway.korenet.cloud

      - name: Notify deployment
        if: always()
        run: |
          STATUS="${{ job.status }}"
          COLOR=$([[ "$STATUS" == "success" ]] && echo "good" || echo "attention")
          curl -sS -X POST "${{ secrets.TEAMS_WEBHOOK_URL }}" \
            -H 'Content-Type: application/json' \
            -d "{\"type\":\"message\",\"attachments\":[{\"contentType\":\"application/vnd.microsoft.card.adaptive\",\"content\":{\"type\":\"AdaptiveCard\",\"version\":\"1.4\",\"body\":[{\"type\":\"TextBlock\",\"text\":\"Deployment ${STATUS}\",\"weight\":\"bolder\",\"size\":\"medium\",\"color\":\"${COLOR}\"},{\"type\":\"FactSet\",\"facts\":[{\"title\":\"Repository\",\"value\":\"${{ github.repository }}\"},{\"title\":\"Ref\",\"value\":\"${{ github.ref }}\"}]}]}}]}" \
            || true
```

---

## 🐳 Docker Configuration

### Multi-stage Dockerfile

```dockerfile
# Dockerfile
FROM node:18-alpine AS base
WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production && npm cache clean --force

FROM node:18-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
RUN npm run test:unit

FROM node:18-alpine AS security-scan
WORKDIR /app
COPY --from=build /app .
RUN npm audit --audit-level=moderate
RUN npx better-npm-audit audit --level=moderate

FROM node:18-alpine AS production
WORKDIR /app

# Add non-root user
RUN addgroup -g 1001 -S nodejs && \
    adduser -S koregateway -u 1001

# Install security updates
RUN apk update && apk upgrade && \
    apk add --no-cache dumb-init

# Copy application files
COPY --from=base /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY --from=build /app/package*.json ./

# Set ownership
RUN chown -R koregateway:nodejs /app

# Switch to non-root user
USER koregateway

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

# Expose ports
EXPOSE 8080 9090

# Use dumb-init for signal handling
ENTRYPOINT ["dumb-init", "--"]
CMD ["node", "dist/index.js"]
```

### Docker Compose for Development

```yaml
# docker-compose.dev.yml
version: '3.8'

services:
  koregateway:
    build:
      context: .
      target: development
    ports:
      - "8080:8080"
      - "9090:9090"
      - "9229:9229"  # Debug port
    environment:
      - NODE_ENV=development
      - DEBUG=koregateway:*
    volumes:
      - .:/app
      - /app/node_modules
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    command: npm run dev:debug

  postgres:
    image: postgres:15
    environment:
      POSTGRES_DB: koregateway_dev
      POSTGRES_USER: koregateway
      POSTGRES_PASSWORD: dev_password
    volumes:
      - postgres_dev_data:/var/lib/postgresql/data
      - ./Scripts/init-dev-db.sql:/docker-entrypoint-initdb.d/init.sql
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U koregateway -d koregateway_dev"]
      interval: 10s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

  prometheus:
    image: prom/prometheus:latest
    ports:
      - "9091:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
      - '--web.console.libraries=/etc/prometheus/console_libraries'
      - '--web.console.templates=/etc/prometheus/consoles'

  grafana:
    image: grafana/grafana:latest
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - grafana_data:/var/lib/grafana
      - ./monitoring/grafana/dashboards:/etc/grafana/provisioning/dashboards
      - ./monitoring/grafana/datasources:/etc/grafana/provisioning/datasources

volumes:
  postgres_dev_data:
  grafana_data:
```

---

## ⚙️ Helm Chart Configuration

### Chart.yaml

```yaml
# helm/koregateway/Chart.yaml
apiVersion: v2
name: koregateway
description: KoreGateway PASSPORT financial settlement network
type: application
version: 1.0.0
appVersion: "1.0.0"
home: https://koregateway.korenet.cloud
sources:
  - https://github.com/Kore-Collective-Pty-Ltd/KoreNet
maintainers:
  - name: Kore Collective DevOps Team
    email: devops@korenet.cloud
keywords:
  - financial
  - settlement
  - quantum-secure
  - blockchain
dependencies:
  - name: postgresql
    version: 12.1.0
    repository: https://charts.bitnami.com/bitnami
    condition: postgresql.enabled
  - name: redis
    version: 17.3.0
    repository: https://charts.bitnami.com/bitnami
    condition: redis.enabled
```

### Values.yaml

```yaml
# helm/koregateway/values.yaml
replicaCount: 3

image:
  repository: ghcr.io/kore-collective-pty-ltd/koregateway
  pullPolicy: IfNotPresent
  tag: ""

imagePullSecrets: []
nameOverride: ""
fullnameOverride: ""

serviceAccount:
  create: true
  annotations: {}
  name: ""

podAnnotations:
  prometheus.io/scrape: "true"
  prometheus.io/port: "9090"
  prometheus.io/path: "/metrics"

podSecurityContext:
  fsGroup: 1001
  runAsNonRoot: true
  runAsUser: 1001

securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
    - ALL
  readOnlyRootFilesystem: true

service:
  type: ClusterIP
  port: 80
  targetPort: 8080
  metricsPort: 9090

ingress:
  enabled: true
  className: "nginx"
  annotations:
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
    cert-manager.io/cluster-issuer: "letsencrypt-prod"
  hosts:
    - host: api.koregateway.korenet.cloud
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: koregateway-tls
      hosts:
        - api.koregateway.korenet.cloud

resources:
  limits:
    cpu: 1000m
    memory: 2Gi
  requests:
    cpu: 500m
    memory: 1Gi

autoscaling:
  enabled: true
  minReplicas: 3
  maxReplicas: 50
  targetCPUUtilizationPercentage: 70
  targetMemoryUtilizationPercentage: 80

nodeSelector: {}

tolerations: []

affinity:
  podAntiAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
    - weight: 100
      podAffinityTerm:
        labelSelector:
          matchExpressions:
          - key: app.kubernetes.io/name
            operator: In
            values:
            - koregateway
        topologyKey: kubernetes.io/hostname

# Database configuration
postgresql:
  enabled: true
  auth:
    postgresPassword: "<redacted:rotate>"
    database: "koregateway"
  primary:
    persistence:
      enabled: true
      size: 100Gi
      storageClass: "gp3"

# Redis configuration
redis:
  enabled: true
  auth:
    enabled: true
    password: "<redacted:rotate>"
  master:
    persistence:
      enabled: true
      size: 20Gi
      storageClass: "gp3"

# Environment-specific configuration
environment: production

config:
  nodeEnv: production
  logLevel: info
  quantumSecurity:
    enabled: true
    level: high
  swift:
    enabled: true
  monitoring:
    enabled: true

secrets:
  jwtSecret: ""
  encryptionKey: ""
  swiftCertificates: ""
  oracleApiKeys: ""
```

### Environment-specific Values

```yaml
# helm/values-dev.yaml
replicaCount: 1

environment: development

config:
  nodeEnv: development
  logLevel: debug

resources:
  limits:
    cpu: 500m
    memory: 1Gi
  requests:
    cpu: 250m
    memory: 512Mi

autoscaling:
  enabled: false

postgresql:
  primary:
    persistence:
      size: 20Gi

redis:
  master:
    persistence:
      size: 5Gi
```

```yaml
# helm/values-staging.yaml
replicaCount: 2

environment: staging

config:
  nodeEnv: staging
  logLevel: info

resources:
  limits:
    cpu: 750m
    memory: 1.5Gi
  requests:
    cpu: 375m
    memory: 768Mi

autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 10

postgresql:
  primary:
    persistence:
      size: 50Gi

redis:
  master:
    persistence:
      size: 10Gi
```

### Deployment Template

```yaml
# helm/koregateway/templates/deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "koregateway.fullname" . }}
  labels:
    {{- include "koregateway.labels" . | nindent 4 }}
spec:
  {{- if not .Values.autoscaling.enabled }}
  replicas: {{ .Values.replicaCount }}
  {{- end }}
  selector:
    matchLabels:
      {{- include "koregateway.selectorLabels" . | nindent 6 }}
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      annotations:
        checksum/config: {{ include (print $.Template.BasePath "/configmap.yaml") . | sha256sum }}
        checksum/secret: {{ include (print $.Template.BasePath "/secret.yaml") . | sha256sum }}
        {{- with .Values.podAnnotations }}
        {{- toYaml . | nindent 8 }}
        {{- end }}
      labels:
        {{- include "koregateway.selectorLabels" . | nindent 8 }}
    spec:
      {{- with .Values.imagePullSecrets }}
      imagePullSecrets:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      serviceAccountName: {{ include "koregateway.serviceAccountName" . }}
      securityContext:
        {{- toYaml .Values.podSecurityContext | nindent 8 }}
      containers:
      - name: {{ .Chart.Name }}
        securityContext:
          {{- toYaml .Values.securityContext | nindent 12 }}
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag | default .Chart.AppVersion }}"
        imagePullPolicy: {{ .Values.image.pullPolicy }}
        ports:
        - name: http
          containerPort: 8080
          protocol: TCP
        - name: metrics
          containerPort: 9090
          protocol: TCP
        livenessProbe:
          httpGet:
            path: /health
            port: http
          initialDelaySeconds: 30
          periodSeconds: 10
          timeoutSeconds: 5
          failureThreshold: 3
        readinessProbe:
          httpGet:
            path: /ready
            port: http
          initialDelaySeconds: 5
          periodSeconds: 5
          timeoutSeconds: 3
          failureThreshold: 3
        resources:
          {{- toYaml .Values.resources | nindent 12 }}
        env:
        - name: NODE_ENV
          value: {{ .Values.config.nodeEnv }}
        - name: LOG_LEVEL
          value: {{ .Values.config.logLevel }}
        - name: PORT
          value: "8080"
        - name: METRICS_PORT
          value: "9090"
        envFrom:
        - configMapRef:
            name: {{ include "koregateway.fullname" . }}-config
        - secretRef:
            name: {{ include "koregateway.fullname" . }}-secrets
        volumeMounts:
        - name: tmp
          mountPath: /tmp
        - name: var-cache
          mountPath: /var/cache
      volumes:
      - name: tmp
        emptyDir: {}
      - name: var-cache
        emptyDir: {}
      {{- with .Values.nodeSelector }}
      nodeSelector:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      {{- with .Values.affinity }}
      affinity:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      {{- with .Values.tolerations }}
      tolerations:
        {{- toYaml . | nindent 8 }}
      {{- end }}
```

---

## 🔍 Monitoring and Observability

### Prometheus Configuration

```yaml
# monitoring/prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - "alert_rules.yml"

alerting:
  alertmanagers:
    - static_configs:
        - targets:
          - alertmanager:9093

scrape_configs:
  - job_name: 'koregateway'
    static_configs:
      - targets: ['koregateway:9090']
    scrape_interval: 10s
    metrics_path: /metrics

  - job_name: 'kubernetes-pods'
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: true
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
        action: replace
        target_label: __metrics_path__
        regex: (.+)
      - source_labels: [__address__, __meta_kubernetes_pod_annotation_prometheus_io_port]
        action: replace
        regex: ([^:]+)(?::\d+)?;(\d+)
        replacement: $1:$2
        target_label: __address__
```

### Alert Rules

```yaml
# monitoring/alert_rules.yml
groups:
  - name: koregateway
    rules:
      - alert: HighErrorRate
        expr: rate(http_requests_total{status=~"5.."}[5m]) > 0.1
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: High error rate detected
          description: "Error rate is {{ $value }} requests per second"

      - alert: HighResponseTime
        expr: histogram_quantile(0.95, rate(transaction_processing_duration_seconds_bucket[5m])) > 2
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: High response time detected
          description: "95th percentile response time is {{ $value }} seconds"

      - alert: DatabaseConnectionFailure
        expr: up{job="postgres"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: Database connection failure
          description: "PostgreSQL database is down"

      - alert: QuantumSecurityFailure
        expr: rate(quantum_operations_total{success="false"}[5m]) > 0.01
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: Quantum security operations failing
          description: "Quantum cryptographic operations are failing at rate {{ $value }}"
```

### Grafana Dashboards

```json
{
  "dashboard": {
    "title": "KoreGateway PASSPORT Dashboard",
    "panels": [
      {
        "title": "Transaction Volume",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(ufg_transactions_total[5m])",
            "legendFormat": "Transactions/sec"
          }
        ]
      },
      {
        "title": "Response Time",
        "type": "graph",
        "targets": [
          {
            "expr": "histogram_quantile(0.95, rate(transaction_processing_duration_seconds_bucket[5m]))",
            "legendFormat": "95th percentile"
          },
          {
            "expr": "histogram_quantile(0.50, rate(transaction_processing_duration_seconds_bucket[5m]))",
            "legendFormat": "50th percentile"
          }
        ]
      },
      {
        "title": "Error Rate",
        "type": "singlestat",
        "targets": [
          {
            "expr": "rate(http_requests_total{status=~\"5..\"}[5m]) / rate(http_requests_total[5m]) * 100"
          }
        ]
      },
      {
        "title": "Quantum Operations",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(quantum_operations_total{success=\"true\"}[5m])",
            "legendFormat": "Successful"
          },
          {
            "expr": "rate(quantum_operations_total{success=\"false\"}[5m])",
            "legendFormat": "Failed"
          }
        ]
      }
    ]
  }
}
```

---

## 🧪 Testing Strategy

### Test Configuration

```typescript
// jest.config.js
module.exports = {
  preset: 'ts-jest',
  testEnvironment: 'node',
  roots: ['<rootDir>/src', '<rootDir>/tests'],
  testMatch: [
    '**/__tests__/**/*.test.ts',
    '**/?(*.)+(spec|test).ts'
  ],
  transform: {
    '^.+\\.ts$': 'ts-jest'
  },
  collectCoverageFrom: [
    'src/**/*.ts',
    '!src/**/*.d.ts',
    '!src/index.ts'
  ],
  coverageDirectory: 'coverage',
  coverageReporters: ['text', 'lcov', 'html'],
  coverageThreshold: {
    global: {
      branches: 80,
      functions: 80,
      lines: 80,
      statements: 80
    }
  },
  setupFilesAfterEnv: ['<rootDir>/tests/setup.ts'],
  testTimeout: 30000
};
```

### Integration Test Setup

```typescript
// tests/integration/setup.ts
import { createTestContainer } from '../utils/testContainer';
import { TestDatabase } from '../utils/testDatabase';

export class IntegrationTestSetup {
  private container: any;
  private database: TestDatabase;

  async beforeAll(): Promise<void> {
    // Start test containers
    this.container = await createTestContainer();
    
    // Setup test database
    this.database = new TestDatabase();
    await this.database.migrate();
    await this.database.seed();
    
    // Set environment variables
    process.env.DATABASE_URL = this.database.getConnectionString();
    process.env.REDIS_URL = this.container.redis.getConnectionString();
    process.env.NODE_ENV = 'test';
  }

  async afterAll(): Promise<void> {
    await this.database.cleanup();
    await this.container.stop();
  }

  async beforeEach(): Promise<void> {
    await this.database.truncate();
  }
}

// Global test setup
const setup = new IntegrationTestSetup();

global.beforeAll = setup.beforeAll.bind(setup);
global.afterAll = setup.afterAll.bind(setup);
global.beforeEach = setup.beforeEach.bind(setup);
```

### E2E Test Configuration

```typescript
// tests/e2e/config.ts
export const e2eConfig = {
  baseUrl: process.env.E2E_BASE_URL || 'http://localhost:8080',
  timeout: 30000,
  retries: 3,
  
  scenarios: {
    basicTransaction: {
      name: 'Basic UFG Transaction',
      steps: [
        'authenticate',
        'createTransaction',
        'processTransaction',
        'verifyCompletion'
      ]
    },
    
    crossBorderPayment: {
      name: 'Cross-Border Payment',
      steps: [
        'authenticate',
        'initiateSwiftPayment',
        'convertToUFG',
        'processQuantumSecurity',
        'completeSettlement'
      ]
    },
    
    emergencyResponse: {
      name: 'FRONTLINERS Emergency Response',
      steps: [
        'authenticateEmergencyAccess',
        'activateCrisisMode',
        'processEmergencyTransaction',
        'verifyAuditTrail'
      ]
    }
  }
};
```

### Load Testing with K6

```javascript
// tests/load/basic-load.js
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate } from 'k6/metrics';

export let errorRate = new Rate('errors');

export let options = {
  stages: [
    { duration: '2m', target: 100 }, // Ramp up
    { duration: '5m', target: 100 }, // Stay at 100 users
    { duration: '2m', target: 200 }, // Ramp up to 200 users
    { duration: '5m', target: 200 }, // Stay at 200 users
    { duration: '2m', target: 0 },   // Ramp down
  ],
  thresholds: {
    http_req_duration: ['p(95)<2000'], // 95% of requests must complete below 2s
    errors: ['rate<0.1'],              // Error rate must be below 10%
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8080';

export function setup() {
  // Authenticate and get token
  let authResponse = http.post(`${BASE_URL}/auth/login`, {
    username: 'test-user',
    password: '<redacted:rotate>'
  });
  
  return {
    token: authResponse.json('token')
  };
}

export default function(data) {
  let headers = {
    'Authorization': `Bearer ${data.token}`,
    'Content-Type': 'application/json'
  };

  // Test transaction creation
  let transactionPayload = {
    version: '1.0',
    type: 'PAYMENT',
    amount: {
      value: '1000.00',
      currency: 'USD'
    },
    sender: {
      id: 'test-sender',
      name: 'Test Sender'
    },
    receiver: {
      id: 'test-receiver',
      name: 'Test Receiver'
    }
  };

  let response = http.post(
    `${BASE_URL}/api/v1/transactions`,
    JSON.stringify(transactionPayload),
    { headers }
  );

  let success = check(response, {
    'status is 201': (r) => r.status === 201,
    'response time < 2000ms': (r) => r.timings.duration < 2000,
    'has transaction id': (r) => r.json('id') !== undefined,
  });

  errorRate.add(!success);

  sleep(1);
}

export function teardown(data) {
  // Cleanup code
}
```

---

## 🔐 Security Implementation

### Security Scanning Pipeline

```yaml
# .github/workflows/security.yml
name: Security Scan

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]
  schedule:
    - cron: '0 2 * * *' # Daily at 2 AM

jobs:
  security-scan:
    name: Security Analysis
    runs-on: ubuntu-latest

    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Run Bandit security scan
        run: |
          pip install bandit
          bandit -r src/ -f json -o bandit-report.json

      - name: Run Semgrep
        uses: returntocorp/semgrep-action@v1
        with:
          config: auto
          generateSarif: "1"

      - name: Upload Semgrep results to GitHub
        uses: github/codeql-action/upload-sarif@v2
        with:
          sarif_file: semgrep.sarif
        if: always()

      - name: Run OWASP Dependency Check
        uses: dependency-check/Dependency-Check_Action@main
        with:
          project: 'KoreGateway'
          path: '.'
          format: 'ALL'
          args: >
            --enableRetired
            --enableExperimental

      - name: Upload dependency check results
        uses: actions/upload-artifact@v3
        with:
          name: dependency-check-report
          path: reports/
```

### Secret Management

```typescript
// src/config/secrets.ts
import { SecretsManager } from 'aws-sdk';

export class SecretManager {
  private secretsManager: SecretsManager;

  constructor() {
    this.secretsManager = new SecretsManager({
      region: process.env.AWS_REGION || 'us-west-2'
    });
  }

  async getSecret(secretName: string): Promise<string> {
    try {
      const secret = await this.secretsManager
        .getSecretValue({ SecretId: secretName })
        .promise();
      
      return secret.SecretString || '';
    } catch (error) {
      console.error(`Failed to retrieve secret ${secretName}:`, error);
      throw error;
    }
  }

  async getSecrets(secretNames: string[]): Promise<Record<string, string>> {
    const secrets = await Promise.all(
      secretNames.map(async (name) => ({
        [name]: await this.getSecret(name)
      }))
    );

    return Object.assign({}, ...secrets);
  }
}
```

---

## 📊 Performance Monitoring

### Application Performance Monitoring

```typescript
// src/monitoring/apm.ts
import { NodeSDK } from '@opentelemetry/sdk-node';
import { getNodeAutoInstrumentations } from '@opentelemetry/auto-instrumentations-node';
import { PeriodicExportingMetricReader } from '@opentelemetry/sdk-metrics';
import { PrometheusExporter } from '@opentelemetry/exporter-prometheus';

export class APMService {
  private sdk: NodeSDK;

  constructor() {
    const prometheusExporter = new PrometheusExporter({
      port: 9090,
      endpoint: '/metrics',
    });

    this.sdk = new NodeSDK({
      instrumentations: [getNodeAutoInstrumentations()],
      metricReader: new PeriodicExportingMetricReader({
        exporter: prometheusExporter,
        exportIntervalMillis: 1000,
      }),
    });
  }

  start(): void {
    this.sdk.start();
    console.log('APM tracing initialized');
  }

  stop(): Promise<void> {
    return this.sdk.shutdown();
  }
}

// Initialize APM
const apm = new APMService();
apm.start();

// Graceful shutdown
process.on('SIGTERM', async () => {
  await apm.stop();
  process.exit(0);
});
```

### Custom Metrics Collection

```typescript
// src/monitoring/customMetrics.ts
import { metrics } from '@opentelemetry/api-metrics';
import { MeterProvider } from '@opentelemetry/sdk-metrics';

export class CustomMetrics {
  private meter = metrics.getMeter('koregateway', '1.0.0');

  // Transaction metrics
  public transactionCounter = this.meter.createCounter('transactions_total', {
    description: 'Total number of transactions processed'
  });

  public transactionDuration = this.meter.createHistogram('transaction_duration', {
    description: 'Transaction processing duration in milliseconds',
    unit: 'ms'
  });

  // Quantum security metrics
  public quantumOperations = this.meter.createCounter('quantum_operations_total', {
    description: 'Total quantum cryptographic operations'
  });

  public quantumKeyGeneration = this.meter.createHistogram('quantum_key_generation_duration', {
    description: 'Quantum key generation duration in milliseconds',
    unit: 'ms'
  });

  // SWIFT integration metrics
  public swiftMessages = this.meter.createCounter('swift_messages_total', {
    description: 'Total SWIFT messages processed'
  });

  public swiftTranslationDuration = this.meter.createHistogram('swift_translation_duration', {
    description: 'SWIFT to UFG translation duration in milliseconds',
    unit: 'ms'
  });

  // System metrics
  public activeConnections = this.meter.createUpDownCounter('active_connections', {
    description: 'Number of active WebSocket connections'
  });

  public errorRate = this.meter.createCounter('errors_total', {
    description: 'Total number of errors'
  });

  recordTransaction(type: string, status: string, duration: number): void {
    this.transactionCounter.add(1, { type, status });
    this.transactionDuration.record(duration, { type, status });
  }

  recordQuantumOperation(operation: string, success: boolean, duration: number): void {
    this.quantumOperations.add(1, { operation, success: success.toString() });
    this.quantumKeyGeneration.record(duration, { operation });
  }

  recordSwiftMessage(messageType: string, status: string, duration: number): void {
    this.swiftMessages.add(1, { messageType, status });
    this.swiftTranslationDuration.record(duration, { messageType });
  }

  recordError(errorType: string, component: string): void {
    this.errorRate.add(1, { errorType, component });
  }

  updateActiveConnections(delta: number): void {
    this.activeConnections.add(delta);
  }
}

export const customMetrics = new CustomMetrics();
```

---

**This DevOps implementation guide provides comprehensive CI/CD pipeline setup, container orchestration, monitoring, and security practices for the KoreGateway PASSPORT system, ensuring robust, scalable, and secure deployment across all environments.**

*© 2025 Kore Collective Pty Ltd. All rights reserved.*
