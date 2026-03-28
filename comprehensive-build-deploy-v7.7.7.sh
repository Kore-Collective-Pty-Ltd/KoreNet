#!/bin/bash
set -e

echo "🚀 KoreNet Comprehensive v7.7.7 Deployment"
echo "==========================================="

VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"
NAMESPACE="korenet"
MAX_PARALLEL=15

CLIENT_ID=$(echo "$Azure_Service_Principal" | jq -r '.clientId')
CLIENT_SECRET=$(echo "$Azure_Service_Principal" | jq -r '.clientSecret')
TENANT_ID=$(echo "$Azure_Service_Principal" | jq -r '.tenantId')
SUBSCRIPTION_ID=$(echo "$Azure_Service_Principal" | jq -r '.subscriptionId')

echo "🔐 Authenticating with Azure..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" > /dev/null 2>&1
az account set --subscription "$SUBSCRIPTION_ID"
az acr login --name korenetsacr
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing

echo "✅ Azure authenticated"

echo "🔍 Discovering all containerizable workloads..."

CSPROJ_PROJECTS=$(find . -name "*.csproj" -type f | grep -v "/obj/" | grep -v "/bin/" | grep -v "Test" | sort)
DOCKERFILE_PROJECTS=$(find . -name "Dockerfile" -type f | grep -v "/obj/" | grep -v "/bin/" | grep -v "node_modules" | sort)
NODE_PROJECTS=$(find . -name "package.json" -type f | grep -v "node_modules" | grep -v "/obj/" | grep -v "/bin/" | grep "server\|service\|dashboard\|frontend\|web" -i | sort)

MODULE_LIST=()

build_csharp() {
    PROJ=$1
    DIR=$(dirname "$PROJ")
    BASENAME=$(basename "$DIR")
    NAME=$(echo "$BASENAME" | sed 's/\.Module$//' | sed 's/\.API$//' | sed 's/\.Service$//' | sed 's/\.Functions$//' | tr '[:upper:]' '[:lower:]')
    DLL=$(basename "$PROJ" .csproj).dll
    
    IMAGE="${REGISTRY}/${NAME}:${VERSION}"
    
    echo "🏗️  $NAME (C#)"
    
    cat > "$DIR/Dockerfile.v7" <<EOF
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80 443 50051 8080

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "$BASENAME/$BASENAME.csproj" || dotnet restore "$BASENAME.csproj" || true
RUN dotnet publish "$BASENAME/$BASENAME.csproj" -c Release -o /app/publish || dotnet publish "$BASENAME.csproj" -c Release -o /app/publish || true

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:80
ENTRYPOINT ["dotnet", "$DLL"]
EOF
    
    if docker build -t "$IMAGE" -f "$DIR/Dockerfile.v7" . > /tmp/build-$NAME.log 2>&1; then
        if docker push "$IMAGE" >> /tmp/build-$NAME.log 2>&1; then
            echo "✅ $NAME"
            echo "$NAME" >> /tmp/module-list.txt
            return 0
        fi
    fi
    echo "❌ $NAME (see /tmp/build-$NAME.log)"
    return 1
}

build_node() {
    PACKAGE_JSON=$1
    DIR=$(dirname "$PACKAGE_JSON")
    NAME=$(basename "$DIR" | tr '[:upper:]' '[:lower:]')
    
    PARENT=$(basename $(dirname "$DIR"))
    if [[ "$PARENT" != "." && "$PARENT" != "KoreNet" ]]; then
        NAME="${PARENT}-${NAME}" | tr '[:upper:]' '[:lower:]'
    fi
    
    IMAGE="${REGISTRY}/${NAME}:${VERSION}"
    
    echo "🏗️  $NAME (Node.js)"
    
    if [ ! -f "$DIR/Dockerfile" ]; then
        cat > "$DIR/Dockerfile.v7" <<EOF
FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --production
COPY . .

FROM node:20-alpine
WORKDIR /app
COPY --from=build /app .
EXPOSE 3000 8080
ENV NODE_ENV=production
CMD ["npm", "start"]
EOF
        DOCKERFILE_PATH="$DIR/Dockerfile.v7"
    else
        DOCKERFILE_PATH="$DIR/Dockerfile"
    fi
    
    if docker build -t "$IMAGE" -f "$DOCKERFILE_PATH" "$DIR" > /tmp/build-$NAME.log 2>&1; then
        if docker push "$IMAGE" >> /tmp/build-$NAME.log 2>&1; then
            echo "✅ $NAME"
            echo "$NAME" >> /tmp/module-list.txt
            return 0
        fi
    fi
    echo "❌ $NAME (see /tmp/build-$NAME.log)"
    return 1
}

export -f build_csharp build_node
export REGISTRY VERSION

> /tmp/module-list.txt

echo "📦 Building C# projects (15 parallel)..."
echo "$CSPROJ_PROJECTS" | xargs -I {} -P $MAX_PARALLEL bash -c 'build_csharp "{}"' || true

echo ""
echo "📦 Building Node.js projects (15 parallel)..."
echo "$NODE_PROJECTS" | xargs -I {} -P $MAX_PARALLEL bash -c 'build_node "{}"' || true

echo ""
echo "✅ Build phase complete!"
echo "📊 Successfully built: $(cat /tmp/module-list.txt | wc -l) modules"

echo ""
echo "💾 Saving base module list to Azure Key Vault..."
MODULE_JSON=$(cat /tmp/module-list.txt | jq -R -s 'split("\n") | map(select(length > 0))' | jq -c '.')
az keyvault secret set --vault-name koreconfigsa --name "base-modules-list" --value "$MODULE_JSON" > /dev/null 2>&1
echo "✅ Module list saved to koreconfigsa/base-modules-list"

echo ""
echo "📦 Generating Helm charts for all modules..."

generate_chart() {
    NAME=$1
    CHART_DIR="Infrastructure/helm/korenet-umbrella/charts/$NAME"
    
    mkdir -p "$CHART_DIR/templates"
    
    cat > "$CHART_DIR/Chart.yaml" <<CHARTEOF
apiVersion: v2
name: $NAME
description: KoreNet $NAME service
version: $VERSION
appVersion: "$VERSION"
CHARTEOF
    
    cat > "$CHART_DIR/values.yaml" <<VALUESEOF
image:
  repository: ${REGISTRY}/${NAME}
  tag: "${VERSION}"
  pullPolicy: Always

replicaCount: 2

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

env:
  ASPNETCORE_ENVIRONMENT: "Production"
  ASPNETCORE_URLS: "http://+:80;http://+:50051;http://+:8080"
VALUESEOF
    
    cat > "$CHART_DIR/templates/deployment.yaml" <<'DEPLOYEOF'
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
    spec:
      containers:
      - name: {{ .Chart.Name }}
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
        imagePullPolicy: {{ .Values.image.pullPolicy }}
        ports:
        - containerPort: 80
          name: http
        - containerPort: 50051
          name: grpc
        - containerPort: 8080
          name: signalr
        {{- range $key, $value := .Values.env }}
        env:
        - name: {{ $key }}
          value: {{ $value | quote }}
        {{- end }}
        resources:
          {{- toYaml .Values.resources | nindent 10 }}
DEPLOYEOF
    
    cat > "$CHART_DIR/templates/service.yaml" <<'SVCEOF'
apiVersion: v1
kind: Service
metadata:
  name: {{ .Chart.Name }}
  namespace: {{ .Release.Namespace }}
spec:
  type: {{ .Values.service.type }}
  ports:
  - port: {{ .Values.service.port }}
    targetPort: http
    name: http
  - port: {{ .Values.service.grpcPort }}
    targetPort: grpc
    name: grpc
  - port: {{ .Values.service.signalrPort }}
    targetPort: signalr
    name: signalr
  selector:
    app: {{ .Chart.Name }}
SVCEOF
    
    cat > "$CHART_DIR/templates/ingress.yaml" <<'INGEOF'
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
    {{- toYaml .Values.ingress.tls | nindent 4 }}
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
INGEOF
}

export -f generate_chart
cat /tmp/module-list.txt | xargs -I {} -P $MAX_PARALLEL bash -c 'generate_chart "{}"'

echo "✅ All Helm charts generated"

echo ""
echo "📦 Updating umbrella chart..."

cat > Infrastructure/helm/korenet-umbrella/Chart.yaml <<UMBEOF
apiVersion: v2
name: korenet-umbrella
description: KoreNet Production Platform - All Workloads v${VERSION}
version: $VERSION
appVersion: "$VERSION"
dependencies:
UMBEOF

for MODULE in $(cat /tmp/module-list.txt); do
    cat >> Infrastructure/helm/korenet-umbrella/Chart.yaml <<UMBEOF
  - name: $MODULE
    version: $VERSION
    repository: "file://./charts/$MODULE"
    condition: ${MODULE}.enabled
UMBEOF
done

cat > Infrastructure/helm/korenet-umbrella/values.yaml <<VALEOF
global:
  registry: $REGISTRY
  version: $VERSION
  namespace: $NAMESPACE
  tlsSecret: wildcardcloudcert
  
VALEOF

for MODULE in $(cat /tmp/module-list.txt); do
    echo "${MODULE}:" >> Infrastructure/helm/korenet-umbrella/values.yaml
    echo "  enabled: true" >> Infrastructure/helm/korenet-umbrella/values.yaml
    echo "" >> Infrastructure/helm/korenet-umbrella/values.yaml
done

echo "✅ Umbrella chart updated with $(cat /tmp/module-list.txt | wc -l) modules"

echo ""
echo "🚀 Deploying to AKS..."
cd Infrastructure/helm/korenet-umbrella
helm dependency update || true

helm upgrade --install korenet-production . \
  --namespace $NAMESPACE \
  --create-namespace \
  --timeout 30m \
  --wait

cd ../../..

echo ""
echo "✅ DEPLOYMENT COMPLETE!"
echo "📊 Total modules: $(cat /tmp/module-list.txt | wc -l)"
echo "📦 Images: korenetsacr.azurecr.io/*:${VERSION}"
echo "☸️  Namespace: $NAMESPACE"
echo "🔐 Secrets: koreconfigsa/base-modules-list"
echo ""
kubectl get pods -n $NAMESPACE | head -30
echo "..."
echo "Total pods: $(kubectl get pods -n $NAMESPACE --no-headers | wc -l)"
