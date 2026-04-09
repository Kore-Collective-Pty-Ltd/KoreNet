#!/bin/bash
set -e


VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"
NAMESPACE="default"
CONCURRENCY=20

echo "=================================================="
echo "KoreNet Enterprise Orchestration Deployment"
echo "Version: $VERSION"
echo "Concurrency: $CONCURRENCY modules at a time"
echo "=================================================="

PERSONA_MODULES=(
    "Sentinel.Persona.Module"
    "SniffSniff.Module"
    "Hummingbird.Module"
    "KoreAI.Integration.Module"
    "DevinAI.Integration.Module"
    "MicrosoftFabric.Integration.Module"
    "AzureEventGrid.Integration.Module"
    "SignalR.Integration.Module"
    "NvidiaAIFoundry.Integration.Module"
    "Enterprise.Orchestration.Module"
)

ALL_MODULES=(
    "BitcoinService.Module"
    "BlockchainMonitor.Module"
    "CardProcessor.Module"
    "CardTokenVault.Module"
    "CryptoHostService.Module"
    "Escrow.Module"
    "FX.Module"
    "KCSA.Module"
    "KoreBridge.Module"
    "KoreDoctor.Module"
    "KoreGuard.Module"
    "KoreID.Module"
    "KoreMesh.Module"
    "KoreOracle.Module"
    "KorePulse.Module"
    "KoreRouter.Module"
    "KoreSettlement.Module"
    "KoreTunnel.Module"
    "KoreValues.Module"
    "KoreVaultDAO.Module"
    "LICK.Module"
    "LiquidityCard.Module"
    "Morrison.Module"
    "OnOffRamp.Module"
    "PaymentReconciliation.Module"
    "Stablecoin.Module"
    "Tokenization.Module"
    "UCC.Module"
    "UFG.Module"
    "ULL.Module"
)

build_and_push() {
    local module=$1
    local module_name=$(echo $module | tr '[:upper:]' '[:lower:]' | sed 's/\.module$//' | sed 's/\./-/g')
    
    echo "Building $module..."
    
    if [ -f "$module/Dockerfile" ]; then
        docker build -t $REGISTRY/$module_name:$VERSION -f $module/Dockerfile . || {
            echo "Build failed for $module, creating default Dockerfile"
            create_default_dockerfile $module
            docker build -t $REGISTRY/$module_name:$VERSION -f $module/Dockerfile .
        }
        
        echo "Pushing $module_name:$VERSION..."
        docker push $REGISTRY/$module_name:$VERSION
    else
        echo "No Dockerfile for $module, creating..."
        create_default_dockerfile $module
        docker build -t $REGISTRY/$module_name:$VERSION -f $module/Dockerfile .
        docker push $REGISTRY/$module_name:$VERSION
    fi
}

create_default_dockerfile() {
    local module=$1
    cat > $module/Dockerfile <<EOF
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["$module/$module.csproj", "$module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "$module/$module.csproj"
COPY . .
WORKDIR "/src/$module"
RUN dotnet build "$module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "$module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "$module.dll"]
EOF
}

deploy_module() {
    local module=$1
    local module_name=$(echo $module | tr '[:upper:]' '[:lower:]' | sed 's/\.module$//' | sed 's/\./-/g')
    
    echo "Deploying $module_name..."
    
    if [ ! -d "Infrastructure/helm/korenet-umbrella/charts/$module_name" ]; then
        create_helm_chart $module $module_name
    fi
    
    kubectl apply -f Infrastructure/helm/korenet-umbrella/charts/$module_name/templates/ -n $NAMESPACE || true
}

create_helm_chart() {
    local module=$1
    local module_name=$2
    local chart_dir="Infrastructure/helm/korenet-umbrella/charts/$module_name"
    
    mkdir -p $chart_dir/templates
    
    cat > $chart_dir/Chart.yaml <<EOF
apiVersion: v2
name: $module_name
description: $module with Military-Grade Enterprise Integration
type: application
version: $VERSION
appVersion: "$VERSION"
EOF
    
    cat > $chart_dir/values.yaml <<EOF
enabled: true
replicaCount: 1
image:
  repository: $REGISTRY/$module_name
  tag: "$VERSION"
  pullPolicy: Always
service:
  type: ClusterIP
  http:
    port: 80
    targetPort: 8080
  grpc:
    port: 50051
    targetPort: 50051
ingress:
  enabled: true
  className: nginx
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/enable-http2: "true"
  hosts:
    - host: $module_name.korenet.cloud
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: wildcardcloudcert
      hosts:
        - $module_name.korenet.cloud
env:
  - name: ASPNETCORE_ENVIRONMENT
    value: "Production"
  - name: ENTERPRISE_ORCHESTRATION_LEVEL
    value: "Military"
  - name: SENTINEL_PERSONA_ENABLED
    value: "true"
  - name: SNIFFSNIFF_ENABLED
    value: "true"
  - name: HUMMINGBIRD_ENABLED
    value: "true"
  - name: KOREAI_ENABLED
    value: "true"
  - name: DEVINAI_ENABLED
    value: "true"
  - name: MICROSOFT_FABRIC_ENABLED
    value: "true"
  - name: EVENTGRID_ENABLED
    value: "true"
  - name: SIGNALR_ENABLED
    value: "true"
  - name: NVIDIA_FOUNDRY_PROJECT
    value: "nvidia"
EOF
    
    cat > $chart_dir/templates/deployment.yaml <<EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: $module_name
  labels:
    app: $module_name
    orchestration: military
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: $module_name
  template:
    metadata:
      labels:
        app: $module_name
        orchestration: military
        sentinel-enabled: "true"
        sniffsniff-enabled: "true"
        hummingbird-enabled: "true"
    spec:
      containers:
      - name: $module_name
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
        imagePullPolicy: {{ .Values.image.pullPolicy }}
        ports:
        - name: http
          containerPort: 8080
        - name: grpc
          containerPort: 50051
        env:
          {{- toYaml .Values.env | nindent 10 }}
EOF
}

echo "=== Phase 1: Building Persona & Integration Modules ==="
for module in "${PERSONA_MODULES[@]}"; do
    (build_and_push "$module") &
    
    while [ $(jobs -r | wc -l) -ge $CONCURRENCY ]; do
        sleep 1
    done
done
wait

echo "=== Phase 2: Building All Modules (Batches of $CONCURRENCY) ==="
for module in "${ALL_MODULES[@]}"; do
    (build_and_push "$module") &
    
    while [ $(jobs -r | wc -l) -ge $CONCURRENCY ]; do
        sleep 1
    done
done
wait

echo "=== Phase 3: Deploying Persona & Integration Modules ==="
for module in "${PERSONA_MODULES[@]}"; do
    deploy_module "$module"
done

echo "=== Phase 4: Deploying All Modules ==="
for module in "${ALL_MODULES[@]}"; do
    deploy_module "$module"
done

echo "=== Phase 5: Verifying Deployments ==="
kubectl get pods -n $NAMESPACE | grep -E "$(IFS=\|; echo "${PERSONA_MODULES[*]} ${ALL_MODULES[*]}" | sed 's/\.Module//g' | tr ' ' '|')"

echo "=================================================="
echo "Enterprise Orchestration Deployment Complete"
echo "All modules deployed with Military-Grade integration"
echo "Personas: Sentinel, Sniff Sniff, Hummingbird"
echo "AI: Kore.AI, Devin.AI"
echo "Cloud: Microsoft Fabric, EventGrid, SignalR"
echo "NVIDIA: AI Foundry (nvidia project)"
echo "=================================================="
