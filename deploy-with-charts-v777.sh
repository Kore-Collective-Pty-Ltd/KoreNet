#!/bin/bash
set -e

echo "🚀 KoreNet v7.7.7 Chart Generation & Deployment"
echo "================================================"

VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"
PARALLELISM=10
REPO_ROOT="/home/ubuntu/repos/KoreNet"
CATEGORIES_FILE="$REPO_ROOT/modules-by-category-v777.json"
CHARTS_DIR="$REPO_ROOT/Infrastructure/helm/korenet-umbrella/charts"
NAMESPACE="korenet"
TLS_SECRET="wildcardcloudcert"
DEPLOY_LOG="/tmp/deploy-v777.log"
SUCCESS_LOG="/tmp/deploy-success-v777.txt"

> "$DEPLOY_LOG"
> "$SUCCESS_LOG"

echo "🔐 Authenticating..." | tee -a "$DEPLOY_LOG"
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --output none
kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -
echo "✅ Authenticated and namespace ready" | tee -a "$DEPLOY_LOG"

generate_chart() {
    local module="$1"
    local category="$2"
    local ingress="$3"
    local ports="$4"
    
    local chart_dir="$CHARTS_DIR/$module"
    mkdir -p "$chart_dir/templates"
    
    echo "📝 [$category] Generating chart: $module" | tee -a "$DEPLOY_LOG"
    
    local http_port=80
    local grpc_port=50051
    if [[ "$ports" == *"8080"* ]]; then
        http_port=8080
    fi
    
    cat > "$chart_dir/Chart.yaml" <<EOF
apiVersion: v2
name: $module
description: KoreNet $module service ($category)
type: application
version: $VERSION
appVersion: $VERSION
EOF
    
    cat > "$chart_dir/values.yaml" <<EOF
replicaCount: 2

image:
  repository: $REGISTRY/$module
  tag: $VERSION
  pullPolicy: Always

imagePullSecrets:
  - name: korenetsacr-secret

service:
  type: ClusterIP
  port: $http_port
  grpcPort: $grpc_port

ingress:
  enabled: $([ -n "$ingress" ] && echo "true" || echo "false")
  className: nginx
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
  hosts:
    - host: $ingress
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: $TLS_SECRET
      hosts:
        - $ingress

autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilizationPercentage: 70

resources:
  limits:
    cpu: 2000m
    memory: 2Gi
  requests:
    cpu: 200m
    memory: 512Mi

env:
  - name: ASPNETCORE_URLS
    value: "http://+:$http_port;http://+:$grpc_port"
  - name: GRPC_ENABLED
    value: "true"
  - name: HTTP2_ENABLED
    value: "true"
  - name: MTLS_ENABLED
    value: "true"
  - name: TLS_ENABLED
    value: "true"
  - name: PRODUCTION_MODE
    value: "true"
  - name: BLOCKCHAIN_MODE
    value: "PRODUCTION"

envFrom:
  - secretRef:
      name: korenet-secrets
EOF
    
    cat > "$chart_dir/templates/deployment.yaml" <<'EOFDEPL'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Chart.Name }}
  namespace: {{ .Release.Namespace }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: {{ .Chart.Name }}
  template:
    metadata:
      labels:
        app: {{ .Chart.Name }}
        version: {{ .Chart.AppVersion }}
    spec:
      {{- with .Values.imagePullSecrets }}
      imagePullSecrets:
      {{- toYaml . | nindent 6 }}
      {{- end }}
      containers:
      - name: {{ .Chart.Name }}
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
        imagePullPolicy: {{ .Values.image.pullPolicy }}
        ports:
        - containerPort: {{ .Values.service.port }}
          protocol: TCP
          name: http
        - containerPort: {{ .Values.service.grpcPort }}
          protocol: TCP
          name: grpc
        {{- with .Values.env }}
        env:
        {{- toYaml . | nindent 8 }}
        {{- end }}
        {{- with .Values.envFrom }}
        envFrom:
        {{- toYaml . | nindent 8 }}
        {{- end }}
        {{- with .Values.resources }}
        resources:
        {{- toYaml . | nindent 10 }}
        {{- end }}
        livenessProbe:
          httpGet:
            path: /health
            port: {{ .Values.service.port }}
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: {{ .Values.service.port }}
          initialDelaySeconds: 10
          periodSeconds: 5
EOFDEPL
    
    cat > "$chart_dir/templates/service.yaml" <<'EOFSVC'
apiVersion: v1
kind: Service
metadata:
  name: {{ .Chart.Name }}
  namespace: {{ .Release.Namespace }}
spec:
  type: {{ .Values.service.type }}
  ports:
  - port: {{ .Values.service.port }}
    targetPort: {{ .Values.service.port }}
    protocol: TCP
    name: http
  - port: {{ .Values.service.grpcPort }}
    targetPort: {{ .Values.service.grpcPort }}
    protocol: TCP
    name: grpc
  selector:
    app: {{ .Chart.Name }}
EOFSVC
    
    cat > "$chart_dir/templates/ingress.yaml" <<'EOFING'
{{- if .Values.ingress.enabled }}
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {{ .Chart.Name }}
  namespace: {{ .Release.Namespace }}
  {{- with .Values.ingress.annotations }}
  annotations:
    {{- toYaml . | nindent 4 }}
  {{- end }}
spec:
  ingressClassName: {{ .Values.ingress.className }}
  {{- if .Values.ingress.tls }}
  tls:
  {{- range .Values.ingress.tls }}
  - hosts:
    {{- range .hosts }}
    - {{ . }}
    {{- end }}
    secretName: {{ .secretName }}
  {{- end }}
  {{- end }}
  rules:
  {{- range .Values.ingress.hosts }}
  - host: {{ .host }}
    http:
      paths:
      {{- range .paths }}
      - path: {{ .path }}
        pathType: {{ .pathType }}
        backend:
          service:
            name: {{ $.Chart.Name }}
            port:
              number: {{ $.Values.service.port }}
      {{- end }}
  {{- end }}
{{- end }}
EOFING
    
    cat > "$chart_dir/templates/hpa.yaml" <<'EOFHPA'
{{- if .Values.autoscaling.enabled }}
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {{ .Chart.Name }}
  namespace: {{ .Release.Namespace }}
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: {{ .Chart.Name }}
  minReplicas: {{ .Values.autoscaling.minReplicas }}
  maxReplicas: {{ .Values.autoscaling.maxReplicas }}
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: {{ .Values.autoscaling.targetCPUUtilizationPercentage }}
{{- end }}
EOFHPA
    
    echo "✅ [$category] Chart generated: $module" | tee -a "$DEPLOY_LOG"
}

export -f generate_chart
export CHARTS_DIR VERSION REGISTRY DEPLOY_LOG TLS_SECRET

deploy_module() {
    local module="$1"
    local category="$2"
    local chart_dir="$CHARTS_DIR/$module"
    
    echo "🚀 [$category] Deploying: $module" | tee -a "$DEPLOY_LOG"
    
    if [[ ! -d "$chart_dir" ]]; then
        echo "❌ [$category] Chart not found: $module" | tee -a "$DEPLOY_LOG"
        return 1
    fi
    
    if helm upgrade --install "$module" "$chart_dir" \
        --namespace "$NAMESPACE" \
        --create-namespace \
        --timeout 5m \
        --wait >> "$DEPLOY_LOG" 2>&1; then
        
        echo "✅ [$category] Deployed: $module" | tee -a "$DEPLOY_LOG" "$SUCCESS_LOG"
        
        if kubectl wait --for=condition=ready pod -l app="$module" -n "$NAMESPACE" --timeout=120s >> "$DEPLOY_LOG" 2>&1; then
            echo "✅ [$category] Pod ready: $module" | tee -a "$DEPLOY_LOG"
        else
            echo "⚠️  [$category] Pod not ready (timeout): $module" | tee -a "$DEPLOY_LOG"
        fi
        
        local ingress_host=$(kubectl get ingress "$module" -n "$NAMESPACE" -o jsonpath='{.spec.rules[0].host}' 2>/dev/null || echo "")
        if [[ -n "$ingress_host" ]]; then
            echo "🌐 [$category] Ingress: https://$ingress_host" | tee -a "$DEPLOY_LOG"
            
            if host "$ingress_host" >> "$DEPLOY_LOG" 2>&1; then
                echo "✅ [$category] DNS resolves: $ingress_host" | tee -a "$DEPLOY_LOG"
            else
                echo "⚠️  [$category] DNS not resolving: $ingress_host" | tee -a "$DEPLOY_LOG"
            fi
            
            sleep 5
            if curl -k -s -o /dev/null -w "%{http_code}" "https://$ingress_host/health" | grep -q "200\|404"; then
                echo "✅ [$category] HTTPS responding: $ingress_host" | tee -a "$DEPLOY_LOG"
            else
                echo "⚠️  [$category] HTTPS not responding: $ingress_host" | tee -a "$DEPLOY_LOG"
            fi
        fi
        
        return 0
    else
        echo "❌ [$category] Deployment failed: $module" | tee -a "$DEPLOY_LOG"
        return 1
    fi
}

export -f deploy_module
export NAMESPACE DEPLOY_LOG SUCCESS_LOG CHARTS_DIR

CATEGORIES=$(cat "$CATEGORIES_FILE" | jq -r '.categories | keys[]')

for category in $CATEGORIES; do
    echo "" | tee -a "$DEPLOY_LOG"
    echo "═══════════════════════════════════════════════════════════" | tee -a "$DEPLOY_LOG"
    echo "📦 CATEGORY: $category" | tee -a "$DEPLOY_LOG"
    echo "═══════════════════════════════════════════════════════════" | tee -a "$DEPLOY_LOG"
    
    MODULE_COUNT=$(cat "$CATEGORIES_FILE" | jq -r ".categories.${category}.modules | length")
    echo "📊 Processing $MODULE_COUNT modules ($PARALLELISM parallel)" | tee -a "$DEPLOY_LOG"
    
    echo "📝 Generating charts..." | tee -a "$DEPLOY_LOG"
    cat "$CATEGORIES_FILE" | jq -r ".categories.${category}.modules[] | @json" | while read -r module_json; do
        module_name=$(echo "$module_json" | jq -r '.name')
        ingress=$(echo "$module_json" | jq -r '.ingress // ""')
        ports=$(echo "$module_json" | jq -r '.ports | join(",")')
        
        generate_chart "$module_name" "$category" "$ingress" "$ports"
    done
    
    echo "🚀 Deploying modules..." | tee -a "$DEPLOY_LOG"
    cat "$CATEGORIES_FILE" | jq -r ".categories.${category}.modules[].name" | \
        xargs -I {} -P "$PARALLELISM" bash -c "deploy_module \"{}\" \"$category\""
    
    echo "✅ Completed category: $category" | tee -a "$DEPLOY_LOG"
    sleep 5
done

echo "" | tee -a "$DEPLOY_LOG"
echo "═══════════════════════════════════════════════════════════" | tee -a "$DEPLOY_LOG"
echo "📊 DEPLOYMENT SUMMARY" | tee -a "$DEPLOY_LOG"
echo "═══════════════════════════════════════════════════════════" | tee -a "$DEPLOY_LOG"

echo "✅ Successfully deployed:" | tee -a "$DEPLOY_LOG"
cat "$SUCCESS_LOG" | tee -a "$DEPLOY_LOG"

echo "" | tee -a "$DEPLOY_LOG"
echo "📊 Cluster Status:" | tee -a "$DEPLOY_LOG"
kubectl get pods -n "$NAMESPACE" | tee -a "$DEPLOY_LOG"

echo "" | tee -a "$DEPLOY_LOG"
echo "🌐 Ingresses:" | tee -a "$DEPLOY_LOG"
kubectl get ingress -n "$NAMESPACE" | tee -a "$DEPLOY_LOG"

echo "" | tee -a "$DEPLOY_LOG"
echo "✅ Deployment complete! Full log: $DEPLOY_LOG" | tee -a "$DEPLOY_LOG"
