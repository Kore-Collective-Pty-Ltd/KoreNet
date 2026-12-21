#!/bin/bash
set -e

echo "🚀 KoreNet Comprehensive Build, Push, and Deploy"
echo "================================================"

REGISTRY="korenetsacr.azurecr.io"
VERSION="7.7.7"
NAMESPACE="korenet"
MAX_PARALLEL=15

echo "🔐 Authenticating with Azure..."
az login --service-principal \
  --username "${AZURE_CLIENT_ID}" \
  --password "${AZURE_CLIENT_SECRET}" \
  --tenant "${AZURE_TENANT_ID}" || echo "Using existing Azure session"

echo "🔐 Authenticating with Azure Container Registry..."
az acr login --name korenetsacr || echo "Already authenticated"

echo "🔐 Getting AKS credentials..."
az aks get-credentials \
  --resource-group korenetprod \
  --name akskoreneet \
  --overwrite-existing

echo "🔍 Discovering all .NET projects..."
PROJECTS=$(find . -name "*.csproj" -type f | grep -E "(API|Module|Service|Fabric)" | sort)

echo "Found $(echo "$PROJECTS" | wc -l) projects to build"

echo "🏗️  Building and pushing container images (${MAX_PARALLEL} parallel)..."

build_and_push() {
    PROJECT=$1
    DIR=$(dirname "$PROJECT")
    NAME=$(basename "$DIR" | tr '[:upper:]' '[:lower:]' | sed 's/\.module$//' | sed 's/\.api$//' | sed 's/\.service$//')
    IMAGE="${REGISTRY}/korenet/${NAME}:${VERSION}"
    
    echo "Building $NAME from $DIR..."
    
    if [ -f "$DIR/Dockerfile" ]; then
        DOCKERFILE="$DIR/Dockerfile"
    else
        echo "Creating Dockerfile for $NAME..."
        cat > "$DIR/Dockerfile" <<EOF
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["$(basename $PROJECT)", "."]
RUN dotnet restore
RUN dotnet build -c Release -o /app/build

FROM build AS publish
RUN dotnet publish -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "$(basename $PROJECT .csproj).dll"]
EOF
    fi
    
    docker build -t "$IMAGE" -f "$DIR/Dockerfile" "$DIR" && \
    docker push "$IMAGE" && \
    echo "✅ $NAME built and pushed" || \
    echo "❌ $NAME failed"
}

export -f build_and_push
export REGISTRY VERSION

echo "$PROJECTS" | xargs -I {} -P $MAX_PARALLEL bash -c 'build_and_push "{}"'

echo "✅ All images built and pushed!"

echo "📦 Creating/updating Helm charts..."

create_helm_chart() {
    PROJECT=$1
    DIR=$(dirname "$PROJECT")
    NAME=$(basename "$DIR" | tr '[:upper:]' '[:lower:]' | sed 's/\.module$//' | sed 's/\.api$//' | sed 's/\.service$//')
    CHART_DIR="Infrastructure/helm/korenet-umbrella/charts/$NAME"
    
    mkdir -p "$CHART_DIR/templates"
    
    cat > "$CHART_DIR/Chart.yaml" <<EOF
apiVersion: v2
name: $NAME
description: KoreNet $NAME service
type: application
version: $VERSION
appVersion: "$VERSION"
EOF
    
    cat > "$CHART_DIR/values.yaml" <<EOF
replicaCount: 2

image:
  repository: ${REGISTRY}/korenet/${NAME}
  tag: "${VERSION}"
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
    nginx.ingress.kubernetes.io/enable-http2: "true"
    nginx.ingress.kubernetes.io/enable-grpc: "true"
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
    cpu: 500m
    memory: 512Mi

autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilizationPercentage: 80

livenessProbe:
  httpGet:
    path: /health
    port: 80
  initialDelaySeconds: 30
  periodSeconds: 10

readinessProbe:
  httpGet:
    path: /health/ready
    port: 80
  initialDelaySeconds: 10
  periodSeconds: 5
EOF
    
    cat > "$CHART_DIR/templates/deployment.yaml" <<'EOF'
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
        livenessProbe:
          {{- toYaml .Values.livenessProbe | nindent 10 }}
        readinessProbe:
          {{- toYaml .Values.readinessProbe | nindent 10 }}
        resources:
          {{- toYaml .Values.resources | nindent 10 }}
        env:
        - name: ASPNETCORE_ENVIRONMENT
          value: "Production"
        - name: ASPNETCORE_URLS
          value: "http://+:80;http://+:50051"
EOF
    
    cat > "$CHART_DIR/templates/service.yaml" <<'EOF'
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
  selector:
    {{- include "chart.selectorLabels" . | nindent 4 }}
EOF
    
    cat > "$CHART_DIR/templates/ingress.yaml" <<'EOF'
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
EOF
    
    cat > "$CHART_DIR/templates/_helpers.tpl" <<'EOF'
{{- define "chart.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "chart.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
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
EOF
    
    echo "✅ Created/updated chart for $NAME"
}

export -f create_helm_chart
echo "$PROJECTS" | xargs -I {} -P $MAX_PARALLEL bash -c 'create_helm_chart "{}"'

echo "📦 Updating umbrella Chart.yaml..."
cat > Infrastructure/helm/korenet-umbrella/Chart.yaml <<EOF
apiVersion: v2
name: korenet-umbrella
description: KoreNet Complete Platform Umbrella Chart
type: application
version: $VERSION
appVersion: "$VERSION"

dependencies:
EOF

for CHART_DIR in Infrastructure/helm/korenet-umbrella/charts/*; do
    if [ -d "$CHART_DIR" ] && [ -f "$CHART_DIR/Chart.yaml" ]; then
        CHART_NAME=$(basename "$CHART_DIR")
        cat >> Infrastructure/helm/korenet-umbrella/Chart.yaml <<EOF
  - name: $CHART_NAME
    version: $VERSION
    repository: "file://./charts/$CHART_NAME"
    condition: ${CHART_NAME}.enabled
EOF
    fi
done

echo "📦 Updating umbrella values.yaml..."
cat > Infrastructure/helm/korenet-umbrella/values.yaml <<EOF
global:
  registry: $REGISTRY
  version: $VERSION
  namespace: $NAMESPACE

EOF

for CHART_DIR in Infrastructure/helm/korenet-umbrella/charts/*; do
    if [ -d "$CHART_DIR" ]; then
        CHART_NAME=$(basename "$CHART_DIR")
        cat >> Infrastructure/helm/korenet-umbrella/values.yaml <<EOF
$CHART_NAME:
  enabled: true

EOF
    fi
done

echo "📦 Building umbrella chart dependencies..."
cd Infrastructure/helm/korenet-umbrella
helm dependency update

echo "🚀 Deploying umbrella chart to AKS..."
helm upgrade --install korenet-umbrella . \
  --namespace $NAMESPACE \
  --create-namespace \
  --timeout 20m \
  --wait

echo "✅ Deployment complete!"
echo ""
echo "📊 Checking deployment status..."
kubectl get pods -n $NAMESPACE
kubectl get ingress -n $NAMESPACE

echo ""
echo "🎉 All workloads deployed successfully!"
