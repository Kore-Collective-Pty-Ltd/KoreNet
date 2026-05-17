#!/bin/bash

set -e

NAMESPACE="korenet"
RELEASE_NAME="korenet"
CHART_PATH="./korenet-umbrella"
VALUES_FILE="./korenet-umbrella/values.yaml"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}🚀 KoreNet Helm Umbrella Deployment${NC}"
echo "=================================================="

if ! command -v kubectl &> /dev/null; then
    echo -e "${RED}❌ kubectl is not installed or not in PATH${NC}"
    exit 1
fi

if ! command -v helm &> /dev/null; then
    echo -e "${RED}❌ Helm is not installed or not in PATH${NC}"
    exit 1
fi

if ! kubectl cluster-info &> /dev/null; then
    echo -e "${RED}❌ Not connected to a Kubernetes cluster${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Prerequisites check passed${NC}"

echo -e "${YELLOW}📦 Creating namespace: ${NAMESPACE}${NC}"
kubectl create namespace ${NAMESPACE} --dry-run=client -o yaml | kubectl apply -f -

echo -e "${YELLOW}📚 Adding Helm repositories${NC}"
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo add cert-manager https://charts.jetstack.io
helm repo update

if ! kubectl get namespace cert-manager &> /dev/null; then
    echo -e "${YELLOW}🔐 Installing cert-manager${NC}"
    helm install cert-manager cert-manager/cert-manager \
        --namespace cert-manager \
        --create-namespace \
        --set installCRDs=true
fi

if ! kubectl get namespace ingress-nginx &> /dev/null; then
    echo -e "${YELLOW}🌐 Installing ingress-nginx${NC}"
    helm install ingress-nginx ingress-nginx/ingress-nginx \
        --namespace ingress-nginx \
        --create-namespace \
        --set controller.service.type=LoadBalancer
fi

echo -e "${YELLOW}🔑 Removing any existing secrets to let Helm manage them${NC}"
kubectl delete secret korenet-secrets -n ${NAMESPACE} --ignore-not-found=true
echo -e "${YELLOW}🔐 Checking for TLS secret creation prerequisites${NC}"
if [ -n "${KORENET_KEYVAULT:-}" ] && [ -n "${TLS_PFX_PASSWORD:-}" ]; then
  echo -e "${YELLOW}🔐 Creating TLS secrets from Azure Key Vault${NC}"
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  bash "${SCRIPT_DIR}/scripts/create-tls-secrets-from-keyvault.sh" "${KORENET_KEYVAULT}" "wildcardcloudcert" "korenetvip" "" "${NAMESPACE}" "korenetcloud" "korenetvip" || true
else
  echo -e "${YELLOW}ℹ️  Skipping TLS secret creation, KORENET_KEYVAULT or TLS_PFX_PASSWORD not set${NC}"
fi


echo -e "${YELLOW}📋 Skipping local Docker image builds (using prebuilt images from ACR)${NC}"

echo -e "${YELLOW}🔑 Creating secrets${NC}"
echo -e "${YELLOW}⚠️  Please set the following environment variables before deployment:${NC}"
echo "  DATABASE_CONNECTION_STRING, JWT_SECRET_KEY, ENCRYPTION_KEY, PAYLOCKX_API_KEY, RABBITMQ_PASSWORD"

if [ -z "$DATABASE_CONNECTION_STRING" ]; then
    DATABASE_CONNECTION_STRING="Host=postgresql;Port=5432;Database=korenet_fabric;Username=korenet;Password=korenet-password"
fi
if [ -z "$JWT_SECRET_KEY" ]; then
    JWT_SECRET_KEY="korenet-JWT-Secret-Key-2024-Production-Grade"
fi
if [ -z "$ENCRYPTION_KEY" ]; then
    ENCRYPTION_KEY="S29yZU5ldC1FbnRlcnByaXNlLUVuY3J5cHRpb24tS2V5LTIwMjQ="
fi
if [ -z "$PAYLOCKX_API_KEY" ]; then
    PAYLOCKX_API_KEY="your-paylockx-api-key"
fi
if [ -z "$RABBITMQ_PASSWORD" ]; then
    RABBITMQ_PASSWORD="korenet-rabbitmq-password"
fi

if [ -z "$TEAMS_WEBHOOK_URL" ]; then
    TEAMS_WEBHOOK_URL="https://outlook.office.com/webhook/PLACEHOLDER"
fi
if [ -z "$LEDGER_API_KEY" ]; then
    LEDGER_API_KEY="your-ledger-api-key"
fi
if [ -z "$BANK_API_KEY" ]; then
    BANK_API_KEY="your-bank-api-key"
fi
if [ -z "$SIGNATURE_API_KEY" ]; then
    SIGNATURE_API_KEY="your-signature-api-key"
fi

if [ -z "$CONTROLCENTER_ENABLED" ]; then
    CONTROLCENTER_ENABLED="true"
fi

if [ -z "$CONTROLCENTER_AUTH_TOKEN" ]; then
    CONTROLCENTER_AUTH_TOKEN="test_superadmin_token_bryan_korenet_cloud"
fi

echo -e "${YELLOW}📋 Note: Secrets will be managed by Helm during deployment${NC}"

echo -e "${YELLOW}📋 Note: Docker images should be built separately using ./build-images.sh${NC}"
echo -e "${YELLOW}📋 Skipping Docker builds in deployment phase for faster startup${NC}"

echo -e "${YELLOW}📋 Updating Helm dependencies${NC}"
cd ${CHART_PATH}
helm dependency update
cd -

echo -e "${YELLOW}🚀 Deploying KoreNet ${NC}"
helm upgrade --install ${RELEASE_NAME} ${CHART_PATH} \
    --namespace=${NAMESPACE} \
    --values=${VALUES_FILE} \
    --set controlcenter.enabled=${CONTROLCENTER_ENABLED:-true} \
    --set sentinel-inbound-worker.enabled=true \
    --set global.postgresql.auth.postgresPassword="${POSTGRES_PASSWORD}" \
    --set postgresql.auth.postgresPassword="${POSTGRES_PASSWORD}" \
    --set rabbitmq.auth.password="${RABBITMQ_PASSWORD}" \
    --timeout=7m \
    --wait

echo -e "${YELLOW}🚀 Deploying Sentinel Inbound Worker (standalone)${NC}"
helm upgrade --install sentinel-inbound-worker ${CHART_PATH}/charts/sentinel-inbound-worker \
    --namespace=${NAMESPACE} \
    --set image.repository=korenetsacr.azurecr.io/sentinel-inbound-worker \
    --set image.tag=7.7.7 \
    --set serviceAccount.create=false \
    --set serviceAccount.name=Korenet-deploy \
    --timeout=5m \
    --wait || echo -e "${YELLOW}⚠️  Sentinel Inbound Worker deployment skipped (may already be deployed via umbrella)${NC}"

echo -e "${YELLOW}⏳ Waiting for deployments to be ready${NC}"
kubectl wait --for=condition=available --timeout=240s deployment --all -n ${NAMESPACE}

echo -e "${GREEN}📊 Deployment Status${NC}"
echo "===================="
kubectl get pods -n ${NAMESPACE}
echo ""
kubectl get services -n ${NAMESPACE}
echo ""
kubectl get ingress -n ${NAMESPACE}

EXTERNAL_IP=$(kubectl get service ingress-nginx-controller -n ingress-nginx -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
if [ -z "$EXTERNAL_IP" ]; then
    EXTERNAL_IP=$(kubectl get service ingress-nginx-controller -n ingress-nginx -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')
fi

echo -e "${GREEN}🌐 Access Information${NC}"
echo "====================="
echo "External IP/Hostname: ${EXTERNAL_IP}"
echo "API Endpoint: https://api.korenet.cloud"
echo "Webhooks Endpoint: https://hooks.korenet.cloud"
echo ""
echo -e "${YELLOW}⚠️  DNS Configuration Required:${NC}"
echo "Point the following DNS records to ${EXTERNAL_IP}:"
echo "  api.korenet.cloud    A/CNAME    ${EXTERNAL_IP}"
echo "  hooks.korenet.cloud  A/CNAME    ${EXTERNAL_IP}"
echo "  openbanking.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  settlement.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  lick.korenet.cloud   A/CNAME    ${EXTERNAL_IP}"
echo "  pulse.korenet.cloud  A/CNAME    ${EXTERNAL_IP}"
echo "  ids.korenet.cloud    A/CNAME    ${EXTERNAL_IP}"
echo "  id.korenet.cloud     A/CNAME    ${EXTERNAL_IP}"
echo "  values.korenet.cloud A/CNAME    ${EXTERNAL_IP}"
echo "  rrr.korenet.cloud    A/CNAME    ${EXTERNAL_IP}"
echo "  sahara.korenet.cloud A/CNAME    ${EXTERNAL_IP}"
echo "  control.korenet.cloud A/CNAME   ${EXTERNAL_IP}"
echo "  onboarding.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  auth.korenet.cloud   A/CNAME    ${EXTERNAL_IP}"
echo "  chain.korenet.cloud  A/CNAME    ${EXTERNAL_IP}"
echo "  benjii.korenet.cloud A/CNAME    ${EXTERNAL_IP}"
echo "  docs.korenet.cloud   A/CNAME    ${EXTERNAL_IP}"
echo "  charts.korenet.cloud A/CNAME    ${EXTERNAL_IP}"
echo "  watchdog.korenet.cloud A/CNAME  ${EXTERNAL_IP}"
echo "  koretreasury.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  pay.korenet.cloud    A/CNAME    ${EXTERNAL_IP}"
echo "  connect.korenet.cloud A/CNAME   ${EXTERNAL_IP}"
echo "  rails.korenet.cloud  A/CNAME    ${EXTERNAL_IP}"
echo "  wealth.korenet.cloud A/CNAME    ${EXTERNAL_IP}"
echo "  bank.korenet.cloud   A/CNAME    ${EXTERNAL_IP}"
echo "  explorer.korenet.cloud A/CNAME  ${EXTERNAL_IP}"
echo "  backend.korenet.cloud A/CNAME   ${EXTERNAL_IP}"
echo "  admin.korenet.cloud  A/CNAME    ${EXTERNAL_IP}"
echo "  vault.korenet.cloud  A/CNAME    ${EXTERNAL_IP}"
echo "  nts.korenet.cloud      A/CNAME  ${EXTERNAL_IP}"
echo "  payments.korenet.cloud A/CNAME  ${EXTERNAL_IP}"
echo "  command.korenet.cloud A/CNAME   ${EXTERNAL_IP}"
echo "  monitor.korenet.cloud A/CNAME   ${EXTERNAL_IP}"
echo "  sovereign-escrow.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  benjii-allocation.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  benjii-commandcenter.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  usa.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  korechain-orchestration.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  okx.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  binance.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  kraken.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  nft.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  flashmint.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  flashloan-service.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  token-launch.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  bridge-deployment.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  atomic-settlement-service.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  supersonic.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  chain-deployment.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  smart-contract-deployment.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  banks.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  banking.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  toggle.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  corridor.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  settlement-clearing.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  nostro.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  nodes.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  accounts.korenet.cloud A/CNAME ${EXTERNAL_IP}"
echo "  api.korecollective.co.za A/CNAME ${EXTERNAL_IP}"
echo ""
echo -e "${YELLOW}Expected production IP: 4.236.240.87${NC}"
echo -e "${YELLOW}If IP differs from expected, verify deployment or update documentation.${NC}"

echo -e "${GREEN}✅ KoreNet deployment completed successfully!${NC}"
