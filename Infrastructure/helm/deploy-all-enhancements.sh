#!/bin/bash

set -euo pipefail

NAMESPACE="korenet"
BATCH_SIZE=8
REGISTRY="korenetsacr.azurecr.io"
VERSION="77.7.7"
VALUES_FILE="Infrastructure/helm/cross-integration-values.yaml"
MONITORING_VALUES="Infrastructure/helm/monitoring-stack-values.yaml"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

MODULES=$(jq -r '.korenet_modules[].name' modules.json | grep -v "^$")
TOTAL_MODULES=$(echo "$MODULES" | wc -l)

log_info "Found $TOTAL_MODULES modules to deploy"

deploy_monitoring_stack() {
    log_info "Deploying Monitoring Stack (Grafana, Prometheus, Application Insights, Azure Monitor)"
    
    helm repo add prometheus-community https://prometheus-community.github.io/helm-charts || true
    helm repo update
    helm upgrade --install prometheus prometheus-community/prometheus \
        --namespace ${NAMESPACE} \
        --create-namespace \
        --values ${MONITORING_VALUES} \
        --wait --timeout 10m || log_warn "Prometheus deployment had issues, continuing..."
    
    helm repo add grafana https://grafana.github.io/helm-charts || true
    helm upgrade --install grafana grafana/grafana \
        --namespace ${NAMESPACE} \
        --values ${MONITORING_VALUES} \
        --wait --timeout 10m || log_warn "Grafana deployment had issues, continuing..."
    
    helm upgrade --install loki grafana/loki \
        --namespace ${NAMESPACE} \
        --values ${MONITORING_VALUES} \
        --wait --timeout 10m || log_warn "Loki deployment had issues, continuing..."
    
    helm repo add jaegertracing https://jaegertracing.github.io/helm-charts || true
    helm upgrade --install jaeger jaegertracing/jaeger \
        --namespace ${NAMESPACE} \
        --values ${MONITORING_VALUES} \
        --wait --timeout 10m || log_warn "Jaeger deployment had issues, continuing..."
    
    log_info "Monitoring stack deployment completed"
}

deploy_module() {
    local MODULE=$1
    local MODULE_DIR="Infrastructure/helm/korenet-umbrella/charts/${MODULE}"
    
    log_info "Deploying module: ${MODULE}"
    
    if [ ! -d "${MODULE_DIR}" ]; then
        log_warn "Chart directory not found for ${MODULE}, skipping"
        return 0
    fi
    
    if [ -f "Infrastructure/helm/configmaps/${MODULE}-config.yaml" ]; then
        kubectl apply -f "Infrastructure/helm/configmaps/${MODULE}-config.yaml" -n ${NAMESPACE} || true
    fi
    
    helm upgrade --install "${MODULE}" "${MODULE_DIR}" \
        --namespace ${NAMESPACE} \
        --create-namespace \
        --values ${VALUES_FILE} \
        --set global.imageTag=${VERSION} \
        --set global.image.repository=${REGISTRY}/${MODULE} \
        --set global.environment=production \
        --set global.blockchainMode=PRODUCTION \
        --set global.tls.enabled=true \
        --set global.tls.mtls=true \
        --set global.tls.certificateSource=korenet-kv \
        --set global.grpc.enabled=true \
        --set global.monitoring.prometheus.enabled=true \
        --set global.monitoring.grafana.enabled=true \
        --set global.crossIntegration.enabled=true \
        --set ingress.enabled=true \
        --set ingress.className=nginx \
        --set ingress.annotations."nginx\.ingress\.kubernetes\.io/ssl-redirect"="true" \
        --set ingress.annotations."nginx\.ingress\.kubernetes\.io/enable-http2"="true" \
        --set ingress.annotations."nginx\.ingress\.kubernetes\.io/backend-protocol"="GRPC" \
        --set ingress.tls[0].secretName=wildcardcloudcert \
        --set ingress.tls[0].hosts[0]="${MODULE}.korenet.cloud" \
        --set ingress.hosts[0].host="${MODULE}.korenet.cloud" \
        --set ingress.hosts[0].paths[0].path="/" \
        --set ingress.hosts[0].paths[0].pathType=Prefix \
        --wait --timeout 5m 2>&1 | tee "/tmp/deploy-${MODULE}.log" &
    
    echo $! >> /tmp/deploy_pids_${BATCH_NUM}.txt
}

wait_for_batch() {
    local BATCH_NUM=$1
    local PID_FILE="/tmp/deploy_pids_${BATCH_NUM}.txt"
    
    if [ ! -f "$PID_FILE" ]; then
        return 0
    fi
    
    log_info "Waiting for batch ${BATCH_NUM} to complete..."
    
    while read -r PID; do
        wait $PID || log_warn "Process $PID failed, but continuing..."
    done < "$PID_FILE"
    
    rm -f "$PID_FILE"
    log_info "Batch ${BATCH_NUM} completed"
}

autofix_module() {
    local MODULE=$1
    
    log_info "Attempting autofix for ${MODULE}"
    
    FAILED_PODS=$(kubectl get pods -n ${NAMESPACE} -l app=${MODULE} --field-selector=status.phase!=Running -o name 2>/dev/null || true)
    
    if [ -n "$FAILED_PODS" ]; then
        log_warn "Found failed pods for ${MODULE}, attempting fixes..."
        
        if kubectl describe pods -n ${NAMESPACE} -l app=${MODULE} | grep -q "ImagePullBackOff"; then
            log_warn "ImagePullBackOff detected for ${MODULE}, checking image exists..."
            docker pull ${REGISTRY}/${MODULE}:${VERSION} 2>/dev/null || {
                log_warn "Image not found, would need to rebuild"
            }
        fi
        
        if kubectl describe pods -n ${NAMESPACE} -l app=${MODULE} | grep -q "CrashLoopBackOff"; then
            log_warn "CrashLoopBackOff detected for ${MODULE}, checking logs..."
            kubectl logs -n ${NAMESPACE} -l app=${MODULE} --tail=50 || true
        fi
        
        kubectl rollout restart deployment/${MODULE} -n ${NAMESPACE} 2>/dev/null || true
    fi
}

main() {
    log_info "Starting KoreNet Enhanced Deployment"
    log_info "Total modules: ${TOTAL_MODULES}"
    log_info "Batch size: ${BATCH_SIZE}"
    
    deploy_monitoring_stack
    
    BATCH_NUM=1
    COUNT=0
    
    for MODULE in $MODULES; do
        deploy_module "$MODULE"
        COUNT=$((COUNT + 1))
        
        if [ $((COUNT % BATCH_SIZE)) -eq 0 ]; then
            wait_for_batch $BATCH_NUM
            BATCH_NUM=$((BATCH_NUM + 1))
            sleep 5
        fi
    done
    
    if [ $((COUNT % BATCH_SIZE)) -ne 0 ]; then
        wait_for_batch $BATCH_NUM
    fi
    
    log_info "All deployments initiated"
    
    log_info "Running autofix on all modules..."
    for MODULE in $MODULES; do
        autofix_module "$MODULE" &
    done
    wait
    
    log_info "Deployment Status Report:"
    kubectl get deployments -n ${NAMESPACE} --no-headers | awk '{print $1 "\t" $2}'
    
    log_info "Pod Status:"
    kubectl get pods -n ${NAMESPACE} --no-headers | awk '{print $1 "\t" $3}' | head -50
    
    log_info "Ingress Status:"
    kubectl get ingress -n ${NAMESPACE} --no-headers | awk '{print $1 "\t" $3}'
    
    log_info "Deployment completed! Total modules processed: ${COUNT}"
}

main "$@"
