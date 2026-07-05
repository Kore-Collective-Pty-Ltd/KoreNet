#!/usr/bin/env bash

set -eo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

ENVIRONMENT="${1:-staging}"
NAMESPACE="${KUBE_NAMESPACE:-korenet}"
RELEASE_NAME="korenet-operations"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

log() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')]${NC} $*"
}

warn() {
    echo -e "${YELLOW}[$(date +'%Y-%m-%d %H:%M:%S')] WARNING:${NC} $*"
}

error() {
    echo -e "${RED}[$(date +'%Y-%m-%d %H:%M:%S')] ERROR:${NC} $*"
    exit 1
}

info() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')] INFO:${NC} $*"
}

preflight_checks() {
    log "Running preflight checks..."
    
    if ! command -v kubectl &> /dev/null; then
        error "kubectl not found. Please install kubectl."
    fi
    
    if ! command -v helm &> /dev/null; then
        error "helm not found. Please install helm."
    fi
    
    if ! command -v python3 &> /dev/null; then
        error "python3 not found. Please install Python 3."
    fi
    
    if ! command -v jq &> /dev/null; then
        error "jq not found. Please install jq."
    fi
    
    if ! kubectl cluster-info &> /dev/null; then
        error "Cannot connect to Kubernetes cluster. Please configure kubectl."
    fi
    
    if ! kubectl get namespace "${NAMESPACE}" &> /dev/null; then
        warn "Namespace ${NAMESPACE} not found. Creating..."
        kubectl create namespace "${NAMESPACE}"
    fi
    
    log "Preflight checks passed ✓"
}

setup_environment() {
    log "Setting up ${ENVIRONMENT} environment..."
    
    kubectl create configmap korenet-operations-scripts \
        --from-file="${SCRIPT_DIR}/kore_push_all.sh" \
        --from-file="${SCRIPT_DIR}/korectl.py" \
        --from-file="${SCRIPT_DIR}/example_settlement.json" \
        --namespace="${NAMESPACE}" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    kubectl create serviceaccount korenet-operations \
        --namespace="${NAMESPACE}" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    cat <<EOF | kubectl apply -f -
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: korenet-operations
  namespace: ${NAMESPACE}
rules:
- apiGroups: [""]
  resources: ["pods", "pods/log", "services", "configmaps"]
  verbs: ["get", "list", "watch"]
- apiGroups: ["apps"]
  resources: ["deployments", "statefulsets"]
  verbs: ["get", "list", "watch"]
- apiGroups: [""]
  resources: ["secrets"]
  verbs: ["get", "list"]
EOF
    
    kubectl create rolebinding korenet-operations \
        --role=korenet-operations \
        --serviceaccount="${NAMESPACE}:korenet-operations" \
        --namespace="${NAMESPACE}" \
        --dry-run=client -o yaml | kubectl apply -f -
    
    log "Environment setup complete ✓"
}

deploy_core_services() {
    log "Deploying core services..."
    
    cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: Pod
metadata:
  name: korenet-operations-cli
  namespace: ${NAMESPACE}
  labels:
    app: korenet-operations
    component: cli
spec:
  serviceAccountName: korenet-operations
  containers:
  - name: operations
    image: python:3.11-slim
    command: ["/bin/bash", "-c", "sleep infinity"]
    env:
    - name: KORENET_API_URL
      value: "https://api.korenet.cloud/api/v1"
    - name: KUBE_NAMESPACE
      value: "${NAMESPACE}"
    - name: KORENET_PROD_TOKEN
      valueFrom:
        secretKeyRef:
          name: korenet-secrets
          key: jwt-secret-key
          optional: true
    - name: KORE_LICK_HMAC_KEY
      valueFrom:
        secretKeyRef:
          name: korenet-secrets
          key: lick-hmac-key
          optional: true
    volumeMounts:
    - name: scripts
      mountPath: /opt/korenet/scripts
    - name: workspace
      mountPath: /workspace
  volumes:
  - name: scripts
    configMap:
      name: korenet-operations-scripts
      defaultMode: 0755
  - name: workspace
    emptyDir: {}
  restartPolicy: Always
EOF
    
    kubectl wait --for=condition=Ready pod/korenet-operations-cli \
        --namespace="${NAMESPACE}" \
        --timeout=60s || warn "Operations pod not ready yet"
    
    log "Core services deployed ✓"
}

configure_monitoring() {
    log "Configuring monitoring and health checks..."
    
    cat <<EOF | kubectl apply -f -
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: korenet-operations
  namespace: ${NAMESPACE}
  labels:
    app: korenet-operations
spec:
  selector:
    matchLabels:
      app: korenet-operations
  endpoints:
  - port: metrics
    interval: 30s
    path: /metrics
EOF
    
    cat <<EOF | kubectl apply -f -
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: korenet-operations
  namespace: ${NAMESPACE}
spec:
  selector:
    matchLabels:
      app: korenet-operations
  podMetricsEndpoints:
  - port: metrics
    interval: 30s
EOF
    
    log "Monitoring configured ✓"
}

integrate_ull() {
    log "Integrating with Universal Ledger Layer..."
    
    cat <<EOF | kubectl apply -f -
apiVersion: batch/v1
kind: Job
metadata:
  name: korenet-ull-sync-$(date +%s)
  namespace: ${NAMESPACE}
  labels:
    app: korenet-operations
    component: ull-sync
spec:
  template:
    spec:
      serviceAccountName: korenet-operations
      containers:
      - name: ull-sync
        image: python:3.11-slim
        command: ["/bin/bash", "-c"]
        args:
        - |
          pip install requests
          python3 /opt/korenet/scripts/korectl.py sync-ull --settlement-id \${SETTLEMENT_ID}
        env:
        - name: KORENET_API_URL
          value: "https://api.korenet.cloud/api/v1"
        - name: KORENET_PROD_TOKEN
          valueFrom:
            secretKeyRef:
              name: korenet-secrets
              key: jwt-secret-key
        - name: KORE_LICK_HMAC_KEY
          valueFrom:
            secretKeyRef:
              name: korenet-secrets
              key: lick-hmac-key
        volumeMounts:
        - name: scripts
          mountPath: /opt/korenet/scripts
      volumes:
      - name: scripts
        configMap:
          name: korenet-operations-scripts
      restartPolicy: Never
  backoffLimit: 3
EOF
    
    log "ULL integration configured ✓"
}

deploy_escrow_integration() {
    log "Deploying escrow smart contract integration..."
    
    cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: Service
metadata:
  name: korenet-escrow-webhook
  namespace: ${NAMESPACE}
  labels:
    app: korenet-operations
    component: escrow-webhook
spec:
  selector:
    app: korenet-operations
    component: escrow-webhook
  ports:
  - name: http
    port: 8080
    targetPort: 8080
  type: ClusterIP
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: korenet-escrow-webhook
  namespace: ${NAMESPACE}
  labels:
    app: korenet-operations
    component: escrow-webhook
spec:
  replicas: 2
  selector:
    matchLabels:
      app: korenet-operations
      component: escrow-webhook
  template:
    metadata:
      labels:
        app: korenet-operations
        component: escrow-webhook
    spec:
      serviceAccountName: korenet-operations
      containers:
      - name: webhook
        image: korenetsacr.azurecr.io/korenet/escrow-webhook:7.7.7
        ports:
        - containerPort: 8080
          name: http
        env:
        - name: KORENET_API_URL
          value: "https://api.korenet.cloud/api/v1"
        - name: KORENET_PROD_TOKEN
          valueFrom:
            secretKeyRef:
              name: korenet-secrets
              key: jwt-secret-key
        - name: ESCROW_CONTRACT_ADDRESS
          value: "0x..."  # TODO: Set actual contract address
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
EOF
    
    log "Escrow integration deployed ✓"
}

run_validation_tests() {
    log "Running validation tests..."
    
    if ! kubectl get pods -n "${NAMESPACE}" &> /dev/null; then
        error "Cannot access pods in namespace ${NAMESPACE}"
    fi
    
    if kubectl get pod korenet-operations-cli -n "${NAMESPACE}" &> /dev/null; then
        info "Operations CLI pod is running"
        
        kubectl exec korenet-operations-cli -n "${NAMESPACE}" -- python3 --version || warn "Python not ready in operations pod"
        
        kubectl exec korenet-operations-cli -n "${NAMESPACE}" -- ls -la /opt/korenet/scripts/ || warn "Scripts not mounted"
    else
        warn "Operations CLI pod not found"
    fi
    
    if command -v curl &> /dev/null; then
        if curl -s -o /dev/null -w "%{http_code}" https://api.korenet.cloud/health | grep -q "200"; then
            info "KoreNet API is accessible"
        else
            warn "KoreNet API health check failed"
        fi
    fi
    
    log "Validation tests complete ✓"
}

generate_documentation() {
    log "Generating deployment documentation..."
    
    cat > "${SCRIPT_DIR}/DEPLOYMENT_${ENVIRONMENT}.md" <<EOF

**Deployment Date**: $(date -u +"%Y-%m-%d %H:%M:%S UTC")
**Environment**: ${ENVIRONMENT}
**Namespace**: ${NAMESPACE}
**Version**: 7.7.7


- Operations CLI Pod: \`korenet-operations-cli\`
- ServiceAccount: \`korenet-operations\`
- ConfigMap: \`korenet-operations-scripts\`

- ServiceMonitor: \`korenet-operations\`
- PodMonitor: \`korenet-operations\`

- ULL Sync Job Template
- Escrow Webhook Service: \`korenet-escrow-webhook\`



\`\`\`bash
kubectl exec -it korenet-operations-cli -n ${NAMESPACE} -- /bin/bash

cd /opt/korenet/scripts
python3 korectl.py --help

python3 korectl.py status --koreid KORE-TXN-001

python3 korectl.py resubmit \\
  --file /workspace/settlement.json \\
  --koreids KORE-TXN-001,KORE-TXN-002 \\
  --mode prod-dryrun \\
  --idempotency-key test-$(date +%s)
\`\`\`


\`\`\`bash
kubectl cp settlement.json ${NAMESPACE}/korenet-operations-cli:/workspace/

kubectl exec korenet-operations-cli -n ${NAMESPACE} -- \\
  /opt/korenet/scripts/kore_push_all.sh /workspace/settlement.json

kubectl logs korenet-operations-cli -n ${NAMESPACE} -f
\`\`\`


Required environment variables are configured via Kubernetes secrets:
- \`KORENET_PROD_TOKEN\`: JWT authentication token
- \`KORE_LICK_HMAC_KEY\`: LICK HMAC authentication key


View metrics:
\`\`\`bash
kubectl port-forward -n ${NAMESPACE} pod/korenet-operations-cli 9090:9090
\`\`\`


\`\`\`bash
kubectl get pods -n ${NAMESPACE} -l app=korenet-operations
kubectl describe pod korenet-operations-cli -n ${NAMESPACE}
\`\`\`

\`\`\`bash
kubectl logs -n ${NAMESPACE} korenet-operations-cli --tail=100 -f
\`\`\`

\`\`\`bash
kubectl exec korenet-operations-cli -n ${NAMESPACE} -- \\
  curl -s https://api.korenet.cloud/health
\`\`\`


1. Configure secrets in \`korenet-secrets\`
2. Upload settlement files to \`/workspace\`
3. Run validation tests with dry-run mode
4. Execute production settlements
5. Monitor via Prometheus/Grafana


For issues or questions:
- Check logs: \`kubectl logs -n ${NAMESPACE} korenet-operations-cli\`
- Review documentation: \`/opt/korenet/scripts/README.md\`
- Contact: bryan@korechain.cloud
EOF
    
    log "Documentation generated: ${SCRIPT_DIR}/DEPLOYMENT_${ENVIRONMENT}.md"
}

main() {
    log "Starting KoreNet Operations deployment for ${ENVIRONMENT}"
    log "Namespace: ${NAMESPACE}"
    log "=========================================="
    
    preflight_checks
    setup_environment
    deploy_core_services
    configure_monitoring
    integrate_ull
    deploy_escrow_integration
    run_validation_tests
    generate_documentation
    
    log "=========================================="
    log "Deployment complete! ✓"
    log ""
    log "Next steps:"
    log "1. Configure secrets: kubectl edit secret korenet-secrets -n ${NAMESPACE}"
    log "2. Access operations CLI: kubectl exec -it korenet-operations-cli -n ${NAMESPACE} -- /bin/bash"
    log "3. View documentation: cat ${SCRIPT_DIR}/DEPLOYMENT_${ENVIRONMENT}.md"
    log ""
    log "Operations pod: korenet-operations-cli"
    log "Namespace: ${NAMESPACE}"
    log "Environment: ${ENVIRONMENT}"
}

main "$@"
