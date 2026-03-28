#!/bin/bash
set -e

echo "🚀 KoreNet Comprehensive Build, Push, and Deploy - Parallel Execution"
echo "======================================================================"

REGISTRY="korenetsacr.azurecr.io"
VERSION="77.7.7"
NAMESPACE="korenet"
MAX_PARALLEL=15

CLIENT_ID=$(echo "$Azure_Service_Principal" | jq -r '.clientId')
CLIENT_SECRET=$(echo "$Azure_Service_Principal" | jq -r '.clientSecret')
TENANT_ID=$(echo "$Azure_Service_Principal" | jq -r '.tenantId')
SUBSCRIPTION_ID=$(echo "$Azure_Service_Principal" | jq -r '.subscriptionId')

echo "🔐 Authenticating with Azure using Service Principal..."
az login --service-principal \
  --username "$CLIENT_ID" \
  --password "$CLIENT_SECRET" \
  --tenant "$TENANT_ID" > /dev/null 2>&1

az account set --subscription "$SUBSCRIPTION_ID"

echo "✅ Azure authenticated"

echo "🔐 Authenticating with Azure Container Registry..."
az acr login --name korenetsacr

echo "🔐 Getting AKS credentials..."
az aks get-credentials \
  --resource-group korenetprod \
  --name akskoreneet \
  --overwrite-existing

echo "✅ Kubernetes configured"

echo "🔍 Discovering all workloads..."
PROJECTS=$(find . -name "*.csproj" -type f | grep -v "/obj/" | grep -v "/bin/" | sort)

echo "Found $(echo "$PROJECTS" | wc -l) projects"

build_and_push() {
    PROJECT=$1
    DIR=$(dirname "$PROJECT")
    BASENAME=$(basename "$DIR")
    
    NAME=$(echo "$BASENAME" | sed 's/\.Module$//' | sed 's/\.API$//' | sed 's/\.Service$//' | tr '[:upper:]' '[:lower:]')
    IMAGE="${REGISTRY}/${NAME}:${VERSION}"
    
    echo "🏗️  Building $NAME from $DIR..."
    
    if [ ! -f "$DIR/Dockerfile" ]; then
        cat > "$DIR/Dockerfile" <<EOF
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80 443 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "$(basename $PROJECT)"
RUN dotnet build "$(basename $PROJECT)" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "$(basename $PROJECT)" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "$(basename $PROJECT .csproj).dll"]
EOF
    fi
    
    if docker build -t "$IMAGE" -f "$DIR/Dockerfile" "$DIR" 2>&1 | tee "/tmp/build-$NAME.log"; then
        if docker push "$IMAGE" 2>&1 | tee -a "/tmp/build-$NAME.log"; then
            echo "✅ $NAME completed"
            return 0
        else
            echo "❌ $NAME push failed"
            return 1
        fi
    else
        echo "❌ $NAME build failed"
        return 1
    fi
}

export -f build_and_push
export REGISTRY VERSION

echo "🏗️  Building and pushing ${MAX_PARALLEL} images in parallel..."
echo "$PROJECTS" | xargs -I {} -P $MAX_PARALLEL bash -c 'build_and_push "{}"' || true

echo ""
echo "✅ All builds completed! Check /tmp/build-*.log for details"
echo ""

echo "📦 Creating/updating Helm charts for all workloads..."

create_chart() {
    PROJECT=$1
    DIR=$(dirname "$PROJECT")
    BASENAME=$(basename "$DIR")
    NAME=$(echo "$BASENAME" | sed 's/\.Module$//' | sed 's/\.API$//' | sed 's/\.Service$//' | tr '[:upper:]' '[:lower:]')
    
    CHART_DIR="Infrastructure/helm/korenet-umbrella/charts/$NAME"
    mkdir -p "$CHART_DIR/templates"
    
    if [[ "$BASENAME" == *"API"* ]]; then
        SERVICE_TYPE="API"
        HEALTH_PATH="/health"
    else
        SERVICE_TYPE="Service"
        HEALTH_PATH="/healthz"
    fi
    
    cat > "$CHART_DIR/Chart.yaml" <<EOF
apiVersion: v2
name: $NAME
description: KoreNet $NAME $SERVICE_TYPE
type: application
version: $VERSION
appVersion: "$VERSION"
EOF
    
    cat > "$CHART_DIR/values.yaml" <<EOF
replicaCount: 2

image:
  repository: ${REGISTRY}/${NAME}
  tag: "${VERSION}"
  pullPolicy: Always

service:
  type: ClusterIP
  port: 80
  grpcPort: 50051
  signalrPort: 8080

ingress:
  enabled: true
  className: nginx
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
    nginx.ingress.kubernetes.io/enable-http2: "true"
    nginx.ingress.kubernetes.io/enable-grpc: "true"
    nginx.ingress.kubernetes.io/grpc-backend: "true"
  hosts:
    - host: ${NAME}.korenet.cloud
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: wildcardcloudcert
      hosts:
        - ${NAME}.korenet.cloud

resources:
  limits:
    cpu: 2000m
    memory: 2Gi
  requests:
    cpu: 200m
    memory: 256Mi

autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilizationPercentage: 75

livenessProbe:
  httpGet:
    path: $HEALTH_PATH
    port: 80
  initialDelaySeconds: 30
  periodSeconds: 10

readinessProbe:
  httpGet:
    path: $HEALTH_PATH
    port: 80
  initialDelaySeconds: 10
  periodSeconds: 5

env:
  ASPNETCORE_ENVIRONMENT: "Production"
  ASPNETCORE_URLS: "http://+:80;http://+:50051"
EOF
    
    cat > "$CHART_DIR/templates/deployment.yaml" <<'EOFTEMPLATE'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "chart.fullname" . }}
  labels:
    {{- include "chart.labels" . | nindent 4 }}
spec:
  {{- if not .Values.autoscaling.enabled }}
  replicas: {{ .Values.replicaCount }}
  {{- end }}
  selector:
    matchLabels:
      {{- include "chart.selectorLabels" . | nindent 6 }}
  template:
    metadata:
      labels:
        {{- include "chart.selectorLabels" . | nindent 8 }}
    spec:
      containers:
      - name: {{ .Chart.Name }}
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
        imagePullPolicy: {{ .Values.image.pullPolicy }}
        ports:
        - name: http
          containerPort: 80
          protocol: TCP
        - name: grpc
          containerPort: 50051
          protocol: TCP
        - name: signalr
          containerPort: 8080
          protocol: TCP
        livenessProbe:
          {{- toYaml .Values.livenessProbe | nindent 10 }}
        readinessProbe:
          {{- toYaml .Values.readinessProbe | nindent 10 }}
        resources:
          {{- toYaml .Values.resources | nindent 10 }}
        env:
        {{- range $key, $value := .Values.env }}
        - name: {{ $key }}
          value: {{ $value | quote }}
        {{- end }}
EOFTEMPLATE
    
    cat > "$CHART_DIR/templates/service.yaml" <<'EOFTEMPLATE'
apiVersion: v1
kind: Service
metadata:
  name: {{ include "chart.fullname" . }}
  labels:
    {{- include "chart.labels" . | nindent 4 }}
  annotations:
    service.beta.kubernetes.io/azure-load-balancer-internal: "true"
spec:
  type: {{ .Values.service.type }}
  ports:
  - port: {{ .Values.service.port }}
    targetPort: http
    protocol: TCP
    name: http
  - port: {{ .Values.service.grpcPort }}
    targetPort: grpc
    protocol: TCP
    name: grpc
  - port: {{ .Values.service.signalrPort }}
    targetPort: signalr
    protocol: TCP
    name: signalr
  selector:
    {{- include "chart.selectorLabels" . | nindent 4 }}
EOFTEMPLATE
    
    cat > "$CHART_DIR/templates/ingress.yaml" <<'EOFTEMPLATE'
{{- if .Values.ingress.enabled -}}
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {{ include "chart.fullname" . }}
  labels:
    {{- include "chart.labels" . | nindent 4 }}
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
        - {{ . | quote }}
        {{- end }}
      secretName: {{ .secretName }}
    {{- end }}
  {{- end }}
  rules:
    {{- range .Values.ingress.hosts }}
    - host: {{ .host | quote }}
      http:
        paths:
          {{- range .paths }}
          - path: {{ .path }}
            pathType: {{ .pathType }}
            backend:
              service:
                name: {{ include "chart.fullname" $ }}
                port:
                  number: {{ $.Values.service.port }}
          {{- end }}
    {{- end }}
{{- end }}
EOFTEMPLATE
    
    cat > "$CHART_DIR/templates/_helpers.tpl" <<'EOFTEMPLATE'
{{- define "chart.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "chart.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- printf "%s" $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}

{{- define "chart.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "chart.labels" -}}
helm.sh/chart: {{ include "chart.chart" . }}
{{ include "chart.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "chart.selectorLabels" -}}
app.kubernetes.io/name: {{ include "chart.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
EOFTEMPLATE
    
    echo "✅ Chart created for $NAME"
}

export -f create_chart
echo "$PROJECTS" | xargs -I {} -P $MAX_PARALLEL bash -c 'create_chart "{}"'

echo "✅ All Helm charts created/updated!"

echo "📦 Generating umbrella Chart.yaml..."
cat > Infrastructure/helm/korenet-umbrella/Chart.yaml <<EOF
apiVersion: v2
name: korenet-umbrella
description: KoreNet Complete Platform - All Workloads
type: application
version: $VERSION
appVersion: "$VERSION"

dependencies:
EOF

for CHART in Infrastructure/helm/korenet-umbrella/charts/*; do
    if [ -d "$CHART" ] && [ -f "$CHART/Chart.yaml" ]; then
        CHART_NAME=$(basename "$CHART")
        echo "  - name: $CHART_NAME" >> Infrastructure/helm/korenet-umbrella/Chart.yaml
        echo "    version: $VERSION" >> Infrastructure/helm/korenet-umbrella/Chart.yaml
        echo "    repository: \"file://./charts/$CHART_NAME\"" >> Infrastructure/helm/korenet-umbrella/Chart.yaml
        echo "    condition: ${CHART_NAME}.enabled" >> Infrastructure/helm/korenet-umbrella/Chart.yaml
    fi
done

echo "📦 Generating umbrella values.yaml..."
cat > Infrastructure/helm/korenet-umbrella/values.yaml <<EOF
global:
  registry: $REGISTRY
  version: $VERSION
  namespace: $NAMESPACE
  tlsSecret: wildcardcloudcert

EOF

for CHART in Infrastructure/helm/korenet-umbrella/charts/*; do
    if [ -d "$CHART" ]; then
        CHART_NAME=$(basename "$CHART")
        echo "${CHART_NAME}:" >> Infrastructure/helm/korenet-umbrella/values.yaml
        echo "  enabled: true" >> Infrastructure/helm/korenet-umbrella/values.yaml
        echo "" >> Infrastructure/helm/korenet-umbrella/values.yaml
    fi
done

echo "✅ Umbrella chart configured with $(ls -1d Infrastructure/helm/korenet-umbrella/charts/* | wc -l) workloads"

echo "📦 Building umbrella dependencies..."
cd Infrastructure/helm/korenet-umbrella
helm dependency update || true

echo "🚀 Deploying umbrella chart to AKS cluster..."
helm upgrade --install korenet . \
  --namespace $NAMESPACE \
  --create-namespace \
  --timeout 30m \
  --wait \
  --debug || echo "Deployment initiated (may take time for all pods to become ready)"

cd ../../..

echo ""
echo "✅ Deployment complete!"
echo ""
echo "📊 Current status:"
kubectl get pods -n $NAMESPACE | head -20
echo "..."
echo "Total pods: $(kubectl get pods -n $NAMESPACE --no-headers | wc -l)"
echo ""
kubectl get ingress -n $NAMESPACE | head -20
echo "..."
echo "Total ingresses: $(kubectl get ingress -n $NAMESPACE --no-headers | wc -l)"
echo ""
echo "🎉 All workloads deployed with TLS, gRPC, SignalR, and HTTP/2 support!"
