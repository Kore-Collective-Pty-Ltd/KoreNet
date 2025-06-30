#!/bin/bash

set -e

NAMESPACE="korenet"
RELEASE_NAME="korenet-enterprise"
CHART_PATH="./helm/korenet-umbrella"
VALUES_FILE="./helm/korenet-umbrella/values.yaml"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}🚀 KoreNet Enterprise Helm Umbrella Deployment${NC}"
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

echo -e "${YELLOW}🔑 Creating secrets${NC}"
kubectl create secret generic korenet-secrets \
    --namespace=${NAMESPACE} \
    --from-literal=database-connection-string="Host=postgresql;Port=5432;Database=korenet_fabric;Username=korenet;Password=korenet-password" \
    --from-literal=jwt-secret-key="KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade" \
    --from-literal=encryption-key="S29yZU5ldC1FbnRlcnByaXNlLUVuY3J5cHRpb24tS2V5LTIwMjQ=" \
    --from-literal=paylockx-api-key="your-paylockx-api-key" \
    --from-literal=rabbitmq-password="korenet-rabbitmq-password" \
    --dry-run=client -o yaml | kubectl apply -f -

echo -e "${YELLOW}🐳 Building Docker images${NC}"
cd ..
docker build -t korenet/api:1.0.0 -f KoreNet.API/Dockerfile .
docker build -t korenet/fabric-data:1.0.0 -f Fabric.Data/Dockerfile .
docker build -t korenet/koreid-module:1.0.0 -f KoreID.Module/Dockerfile .
docker build -t korenet/korevalues-module:1.0.0 -f KoreValues.Module/Dockerfile .
docker build -t korenet/lick-module:1.0.0 -f LICK.Module/Dockerfile .
docker build -t korenet/korepulse-module:1.0.0 -f KorePulse.Module/Dockerfile .
docker build -t korenet/stablecoin-module:1.0.0 -f Stablecoin.Module/Dockerfile .
cd Infrastructure

echo -e "${YELLOW}📋 Updating Helm dependencies${NC}"
cd ${CHART_PATH}
helm dependency update
cd -

echo -e "${YELLOW}🚀 Deploying KoreNet Enterprise${NC}"
helm upgrade --install ${RELEASE_NAME} ${CHART_PATH} \
    --namespace=${NAMESPACE} \
    --values=${VALUES_FILE} \
    --timeout=10m \
    --wait

echo -e "${YELLOW}⏳ Waiting for deployments to be ready${NC}"
kubectl wait --for=condition=available --timeout=300s deployment --all -n ${NAMESPACE}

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

echo -e "${GREEN}✅ KoreNet Enterprise deployment completed successfully!${NC}"
