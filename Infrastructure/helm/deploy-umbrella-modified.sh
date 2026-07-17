#!/bin/bash

set -e

NAMESPACE="korenet"
RELEASE_NAME="korenet-enterprise"
CHART_PATH="./korenet-umbrella"
VALUES_FILE="./korenet-umbrella/values.yaml"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}🚀 KoreNet Enterprise Helm Umbrella Deployment (Modified)${NC}"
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

echo -e "${YELLOW}🔑 Creating secrets${NC}"
echo -e "${YELLOW}⚠️  Using environment variables for deployment:${NC}"

# FAIL-CLOSED: secrets must be supplied via the environment (sourced from Azure Key Vault
# by the deploy pipeline). No hardcoded fallback - refuse to deploy with baked credentials.
: "${DATABASE_CONNECTION_STRING:?DATABASE_CONNECTION_STRING must be set (Key Vault) - refusing to deploy with a baked default}"
: "${JWT_SECRET_KEY:?JWT_SECRET_KEY must be set (Key Vault) - refusing to deploy with a baked default}"
: "${ENCRYPTION_KEY:?ENCRYPTION_KEY must be set (Key Vault) - refusing to deploy with a baked default}"
: "${PAYLOCKX_API_KEY:?PAYLOCKX_API_KEY must be set (Key Vault) - refusing to deploy with a baked default}"
: "${RABBITMQ_PASSWORD:?RABBITMQ_PASSWORD must be set (Key Vault) - refusing to deploy with a baked default}"

if [ -z "$CONTROLCENTER_ENABLED" ]; then
    CONTROLCENTER_ENABLED="true"
fi

: "${CONTROLCENTER_AUTH_TOKEN:?CONTROLCENTER_AUTH_TOKEN must be set (Key Vault) - refusing to deploy with a baked default}"

echo -e "${YELLOW}📋 Note: Secrets will be managed by Helm during deployment${NC}"
echo -e "${YELLOW}📋 Note: Skipping Docker builds - using existing images${NC}"

echo -e "${YELLOW}📋 Updating Helm dependencies${NC}"
cd ${CHART_PATH}
helm dependency update
cd -

echo -e "${YELLOW}🚀 Deploying KoreNet Enterprise${NC}"
helm upgrade --install ${RELEASE_NAME} ${CHART_PATH} \
    --namespace=${NAMESPACE} \
    --values=${VALUES_FILE} \
    --set controlcenter.enabled=$CONTROLCENTER_ENABLED \
    --timeout=7m \
    --wait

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
echo "  admin.korenet.cloud  A/CNAME    ${EXTERNAL_IP}"
echo "  vault.korenet.cloud  A/CNAME    ${EXTERNAL_IP}"
echo "  payments.korenet.cloud A/CNAME  ${EXTERNAL_IP}"
echo "  command.korenet.cloud A/CNAME   ${EXTERNAL_IP}"
echo "  monitor.korenet.cloud A/CNAME   ${EXTERNAL_IP}"
echo "  api.korecollective.co.za A/CNAME ${EXTERNAL_IP}"

echo -e "${GREEN}✅ KoreNet Enterprise deployment completed successfully!${NC}"
