#!/bin/bash
set -e

echo "🚀 KoreNet Fast Deploy - All Workloads"
echo "======================================"

REGISTRY="korenetsacr.azurecr.io"
VERSION="77.7.7"
NAMESPACE="korenet"

CLIENT_ID=$(echo "$Azure_Service_Principal" | jq -r '.clientId')
CLIENT_SECRET=$(echo "$Azure_Service_Principal" | jq -r '.clientSecret')
TENANT_ID=$(echo "$Azure_Service_Principal" | jq -r '.tenantId')
SUBSCRIPTION_ID=$(echo "$Azure_Service_Principal" | jq -r '.subscriptionId')

echo "🔐 Azure login..."
az login --service-principal -u "$CLIENT_ID" -p "$CLIENT_SECRET" --tenant "$TENANT_ID" > /dev/null 2>&1
az account set --subscription "$SUBSCRIPTION_ID"
az acr login --name korenetsacr
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing

echo "✅ Authenticated"

WORKLOADS=$(find . -name "*.csproj" | grep -v "/obj/" | grep -v "/bin/" | grep -E "(API|Module)" | sort)
TOTAL=$(echo "$WORKLOADS" | wc -l)

echo "📦 Found $TOTAL workloads"

cat > Dockerfile.multi <<'EOF'
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80 443 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY . .
ARG PROJECT
RUN dotnet restore "$PROJECT"
RUN dotnet build "$PROJECT" -c Release -o /app/build

FROM build AS publish  
RUN dotnet publish "$PROJECT" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ARG DLL
ENTRYPOINT dotnet ${DLL}
EOF

build_workload() {
    PROJ=$1
    NAME=$(basename $(dirname "$PROJ") | sed 's/\.Module$//' | sed 's/\.API$//' | tr '[:upper:]' '[:lower:]')
    DLL=$(basename "$PROJ" .csproj).dll
    
    echo "🏗️  $NAME"
    
    docker build \
      --build-arg PROJECT="$PROJ" \
      --build-arg DLL="$DLL" \
      -t "${REGISTRY}/${NAME}:${VERSION}" \
      -f Dockerfile.multi . > /tmp/build-$NAME.log 2>&1 &&
    docker push "${REGISTRY}/${NAME}:${VERSION}" >> /tmp/build-$NAME.log 2>&1 &&
    echo "✅ $NAME" || echo "❌ $NAME (see /tmp/build-$NAME.log)"
}

export -f build_workload
export REGISTRY VERSION

echo "🏗️  Building 15 in parallel..."
echo "$WORKLOADS" | xargs -I {} -P 15 bash -c 'build_workload "{}"'

echo ""
echo "✅ Builds complete!"
echo ""

echo "📦 Generating Helm charts..."

mkdir -p Infrastructure/helm/korenet-umbrella/charts

for PROJ in $WORKLOADS; do
    NAME=$(basename $(dirname "$PROJ") | sed 's/\.Module$//' | sed 's/\.API$//' | tr '[:upper:]' '[:lower:]')
    CHART="Infrastructure/helm/korenet-umbrella/charts/$NAME"
    
    mkdir -p "$CHART/templates"
    
    cat > "$CHART/Chart.yaml" <<CHARTEOF
apiVersion: v2
name: $NAME
version: $VERSION
appVersion: "$VERSION"
CHARTEOF
    
    cat > "$CHART/values.yaml" <<VALUESEOF
image:
  repository: ${REGISTRY}/${NAME}
  tag: "${VERSION}"
replicaCount: 2
service:
  port: 80
  grpcPort: 50051
ingress:
  enabled: true
  className: nginx
  annotations:
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/backend-protocol: "GRPC"
    nginx.ingress.kubernetes.io/enable-http2: "true"
  hosts:
    - host: ${NAME}.korenet.cloud
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: wildcardcloudcert
      hosts:
        - ${NAME}.korenet.cloud
VALUESEOF
    
    cat > "$CHART/templates/deployment.yaml" <<'DEPLOYEOF'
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
        ports:
        - containerPort: {{ .Values.service.port }}
        - containerPort: {{ .Values.service.grpcPort }}
        env:
        - name: ASPNETCORE_ENVIRONMENT
          value: "Production"
DEPLOYEOF
    
    cat > "$CHART/templates/service.yaml" <<'SVCEOF'
apiVersion: v1
kind: Service
metadata:
  name: {{ .Chart.Name }}
spec:
  ports:
  - port: {{ .Values.service.port }}
    targetPort: {{ .Values.service.port }}
    name: http
  - port: {{ .Values.service.grpcPort }}
    targetPort: {{ .Values.service.grpcPort }}
    name: grpc
  selector:
    app: {{ .Chart.Name }}
SVCEOF
    
    cat > "$CHART/templates/ingress.yaml" <<'INGEOF'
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
done

echo "✅ Charts created"

cat > Infrastructure/helm/korenet-umbrella/Chart.yaml <<UMBEOF
apiVersion: v2
name: korenet-umbrella
version: $VERSION
appVersion: "$VERSION"
dependencies:
UMBEOF

for PROJ in $WORKLOADS; do
    NAME=$(basename $(dirname "$PROJ") | sed 's/\.Module$//' | sed 's/\.API$//' | tr '[:upper:]' '[:lower:]')
    cat >> Infrastructure/helm/korenet-umbrella/Chart.yaml <<UMBEOF
  - name: $NAME
    version: $VERSION
    repository: "file://./charts/$NAME"
    condition: ${NAME}.enabled
UMBEOF
done

cat > Infrastructure/helm/korenet-umbrella/values.yaml <<VALEOF
global:
  registry: $REGISTRY
  version: $VERSION
VALEOF

for PROJ in $WORKLOADS; do
    NAME=$(basename $(dirname "$PROJ") | sed 's/\.Module$//' | sed 's/\.API$//' | tr '[:upper:]' '[:lower:]')
    echo "${NAME}:" >> Infrastructure/helm/korenet-umbrella/values.yaml
    echo "  enabled: true" >> Infrastructure/helm/korenet-umbrella/values.yaml
done

echo "✅ Umbrella configured"

cd Infrastructure/helm/korenet-umbrella
helm dependency update || true

echo "🚀 Deploying to AKS..."
helm upgrade --install korenet . \
  --namespace $NAMESPACE \
  --create-namespace \
  --timeout 30m

cd ../../..

echo ""
echo "✅ Deployment initiated!"
kubectl get pods -n $NAMESPACE | head -30
echo ""
kubectl get ingress -n $NAMESPACE | head -30
echo ""
echo "🎉 Done! Total workloads: $(kubectl get pods -n $NAMESPACE --no-headers | wc -l)"
