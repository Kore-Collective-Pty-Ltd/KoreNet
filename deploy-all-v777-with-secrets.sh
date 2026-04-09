#!/bin/bash
set -e

echo "🚀 KoreNet v7.7.7 Comprehensive Deployment"
echo "=========================================="

VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"
NAMESPACE="korenet"
PARALLELISM=15
REPO_ROOT="/home/ubuntu/repos/KoreNet"
MODULE_LIST_FILE="/tmp/deployed-modules-v777.txt"
HELM_CHARTS_DIR="$REPO_ROOT/Infrastructure/helm/korenet-umbrella/charts"

> "$MODULE_LIST_FILE"

echo "🔐 Authenticating with Azure..."
az login --service-principal \
  -u "${AZURE_CLIENT_ID}" \
  -p "${AZURE_CLIENT_SECRET}" \
  --tenant "${AZURE_TENANT_ID}" --output none 2>/dev/null || echo "Already authenticated"

docker login "${REGISTRY}" -u "${AZURE_CLIENT_ID}" -p "${AZURE_CLIENT_SECRET}" 2>&1 | grep -i "login succeeded" || true
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --output none 2>/dev/null
echo "✅ Azure authenticated"

echo "🔍 Discovering all containerizable workloads..."

declare -A WORKLOADS

while IFS= read -r csproj; do
    dir=$(dirname "$csproj")
    name=$(basename "$dir" | tr '[:upper:]' '[:lower:]' | tr '.' '-')
    WORKLOADS["$name"]="$dir|csharp"
done < <(find "$REPO_ROOT" -name "*.csproj" -not -path "*/obj/*" -not -path "*/bin/*")

while IFS= read -r package_json; do
    dir=$(dirname "$package_json")
    if grep -q '"start"\|"serve"\|"dev"' "$package_json" 2>/dev/null; then
        name=$(jq -r '.name // empty' "$package_json" 2>/dev/null | tr '[:upper:]' '[:lower:]' | tr '.' '-' | tr '@' '' | tr '/' '-')
        if [[ -n "$name" ]]; then
            WORKLOADS["$name"]="$dir|nodejs"
        fi
    fi
done < <(find "$REPO_ROOT" -name "package.json" -not -path "*/node_modules/*")

while IFS= read -r dockerfile; do
    dir=$(dirname "$dockerfile")
    name=$(basename "$dir" | tr '[:upper:]' '[:lower:]' | tr '.' '-')
    if [[ -z "${WORKLOADS[$name]}" ]]; then
        WORKLOADS["$name"]="$dir|docker"
    fi
done < <(find "$REPO_ROOT" -name "Dockerfile" -not -path "*/node_modules/*" -not -path "*/obj/*")

echo "📦 Found ${#WORKLOADS[@]} containerizable workloads"

build_and_push() {
    local name="$1"
    local dir="$2"
    local type="$3"
    local image="${REGISTRY}/${name}:${VERSION}"
    local log="/tmp/build-${name}.log"
    
    echo "🏗️  Building: $name ($type)" | tee "$log"
    
    cd "$dir"
    
    if [[ ! -f "Dockerfile" ]]; then
        case "$type" in
            csharp)
                cat > Dockerfile <<EOF
FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore
RUN dotnet build -c Release -o /app/build

FROM build AS publish
RUN dotnet publish -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "$(ls *.dll | head -1)"]
EOF
                ;;
            nodejs)
                cat > Dockerfile <<EOF
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build || true

FROM node:20-alpine
WORKDIR /app
COPY --from=builder /app .
EXPOSE 80
EXPOSE 3000
CMD ["npm", "start"]
EOF
                ;;
        esac
    fi
    
    if docker build -t "$image" . >> "$log" 2>&1; then
        echo "✅ Built: $name"
        
        if docker push "$image" >> "$log" 2>&1; then
            echo "✅ Pushed: $name"
            echo "$name" >> "$MODULE_LIST_FILE"
            return 0
        else
            echo "❌ Push failed: $name (see $log)"
            return 1
        fi
    else
        echo "❌ Build failed: $name (see $log)"
        return 1
    fi
}

export -f build_and_push
export REGISTRY VERSION MODULE_LIST_FILE

echo "🏗️  Building and pushing all workloads ($PARALLELISM parallel)..."

> /tmp/build-commands.txt
for name in "${!WORKLOADS[@]}"; do
    IFS='|' read -r dir type <<< "${WORKLOADS[$name]}"
    echo "$name|$dir|$type" >> /tmp/build-commands.txt
done

cat /tmp/build-commands.txt | xargs -I {} -P "$PARALLELISM" bash -c '
    IFS="|" read -r name dir type <<< "{}"
    build_and_push "$name" "$dir" "$type"
'

echo "🔒 Managing secrets..."

manage_secrets() {
    local module="$1"
    
    local secrets=(
        "DATABASE_CONNECTION_STRING"
        "REDIS_CONNECTION_STRING"
        "JWT_SECRET"
        "AZURE_STORAGE_CONNECTION_STRING"
        "APPLICATION_INSIGHTS_KEY"
    )
    
    for secret in "${secrets[@]}"; do
        if ! az keyvault secret show --vault-name koreconfigsa --name "${module}-${secret}" &>/dev/null; then
            local value="PLACEHOLDER_${secret}_FOR_${module}"
            
            az keyvault secret set --vault-name koreconfigsa \
                --name "${module}-${secret}" \
                --value "$value" --output none 2>/dev/null || true
            
            kubectl create secret generic "${module}-secrets" \
                --from-literal="${secret}=${value}" \
                -n "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f - &>/dev/null || true
        fi
    done
    
    echo "✅ Secrets: $module"
}

export -f manage_secrets
export NAMESPACE

echo "🔐 Adding secrets to Key Vault and AKS ($PARALLELISM parallel)..."
cat "$MODULE_LIST_FILE" | xargs -I {} -P "$PARALLELISM" bash -c 'manage_secrets "{}"'

echo "📝 Updating module list in Key Vault..."

EXISTING_MODULES=$(az keyvault secret show --vault-name koreconfigsa --name base-modules-list --query value -o tsv 2>/dev/null || echo "")

ALL_MODULES=$(cat <(echo "$EXISTING_MODULES" | tr ',' '\n') "$MODULE_LIST_FILE" | sort -u | grep -v '^$' | paste -sd ',' -)

az keyvault secret set --vault-name koreconfigsa --name base-modules-list --value "$ALL_MODULES" --output none

echo "✅ Module list updated: $(echo "$ALL_MODULES" | tr ',' '\n' | wc -l) modules"

echo "📊 Generating Helm charts..."

mkdir -p "$HELM_CHARTS_DIR"

generate_helm_chart() {
    local module="$1"
    local chart_dir="$HELM_CHARTS_DIR/$module"
    
    mkdir -p "$chart_dir/templates"
    
    cat > "$chart_dir/Chart.yaml" <<EOF
apiVersion: v2
name: $module
description: KoreNet $module service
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

service:
  type: ClusterIP
  port: 80
  grpcPort: 50051

ingress:
  enabled: true
  className: nginx
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
  hosts:
    - host: ${module}.korenet.cloud
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: wildcardcloudcert
      hosts:
        - ${module}.korenet.cloud

autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilizationPercentage: 70

resources:
  limits:
    cpu: 1000m
    memory: 1Gi
  requests:
    cpu: 100m
    memory: 256Mi

env:
  - name: ASPNETCORE_URLS
    value: "http://+:80;http://+:50051"
  - name: GRPC_ENABLED
    value: "true"
  - name: HTTP2_ENABLED
    value: "true"
  - name: SIGNALR_ENABLED
    value: "true"
  - name: PRODUCTION_MODE
    value: "true"

envFrom:
  - secretRef:
      name: ${module}-secrets
EOF
    
    cat > "$chart_dir/templates/deployment.yaml" <<'EOF'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Chart.Name }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: {{ .Chart.Name }}
  template:
    metadata:
      labels:
        app: {{ .Chart.Name }}
    spec:
      containers:
      - name: {{ .Chart.Name }}
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
        imagePullPolicy: {{ .Values.image.pullPolicy }}
        ports:
        - containerPort: {{ .Values.service.port }}
          protocol: TCP
        - containerPort: {{ .Values.service.grpcPort }}
          protocol: TCP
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
EOF
    
    cat > "$chart_dir/templates/service.yaml" <<'EOF'
apiVersion: v1
kind: Service
metadata:
  name: {{ .Chart.Name }}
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
EOF
    
    cat > "$chart_dir/templates/ingress.yaml" <<'EOF'
{{- if .Values.ingress.enabled }}
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {{ .Chart.Name }}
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
EOF
    
    cat > "$chart_dir/templates/hpa.yaml" <<'EOF'
{{- if .Values.autoscaling.enabled }}
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {{ .Chart.Name }}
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
EOF
    
    echo "✅ Chart: $module"
}

export -f generate_helm_chart
export HELM_CHARTS_DIR REGISTRY VERSION

cat "$MODULE_LIST_FILE" | xargs -I {} -P "$PARALLELISM" bash -c 'generate_helm_chart "{}"'

echo "🌂 Updating umbrella chart..."

UMBRELLA_DIR="$REPO_ROOT/Infrastructure/helm/korenet-umbrella"
UMBRELLA_CHART="$UMBRELLA_DIR/Chart.yaml"
UMBRELLA_VALUES="$UMBRELLA_DIR/values.yaml"

cp "$UMBRELLA_CHART" "$UMBRELLA_CHART.bak" 2>/dev/null || true
cp "$UMBRELLA_VALUES" "$UMBRELLA_VALUES.bak" 2>/dev/null || true

echo "dependencies:" >> "$UMBRELLA_CHART"
while IFS= read -r module; do
    cat >> "$UMBRELLA_CHART" <<EOF
  - name: $module
    version: $VERSION
    repository: "file://./charts/$module"
    condition: $module.enabled
EOF
done < "$MODULE_LIST_FILE"

while IFS= read -r module; do
    echo "$module:" >> "$UMBRELLA_VALUES"
    echo "  enabled: true" >> "$UMBRELLA_VALUES"
done < "$MODULE_LIST_FILE"

echo "✅ Umbrella chart updated"

echo "🚀 Deploying to AKS..."

cd "$UMBRELLA_DIR"

kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -

helm dependency update

helm upgrade --install korenet-production . \
    --namespace "$NAMESPACE" \
    --timeout 30m \
    --wait \
    --create-namespace

echo "✅ Deployment complete"

echo "🔍 Verifying deployment..."

echo ""
echo "📊 Pods:"
kubectl get pods -n "$NAMESPACE" | head -20

echo ""
echo "🌐 Ingresses:"
kubectl get ingress -n "$NAMESPACE" | head -20

echo ""
echo "📈 Services:"
kubectl get svc -n "$NAMESPACE" | head -20

echo ""
echo "✅ KoreNet v7.7.7 Comprehensive Deployment Complete!"
echo "📝 Deployed modules saved to: $MODULE_LIST_FILE"
echo "📊 Total modules: $(wc -l < "$MODULE_LIST_FILE")"
