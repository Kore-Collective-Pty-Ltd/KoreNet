#!/bin/bash

set -e

YELLOW='\033[1;33m'
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}🚀 Deploying KoreNet to local Kubernetes cluster${NC}"

echo -e "${YELLOW}🔧 Configuring Azure authentication${NC}"
python3 configure_azure_auth.py
if [ $? -ne 0 ]; then
    echo -e "${RED}❌ Azure authentication failed${NC}"
    exit 1
fi

echo -e "${YELLOW}📦 Creating namespace${NC}"
kubectl create namespace korenet --dry-run=client -o yaml | kubectl apply -f -

echo -e "${YELLOW}🔐 Deploying wildcard certificates from koreconfigsa${NC}"
export KORENET_KEYVAULT="koreconfigsa"
export TLS_PFX_PASSWORD="${TLS_PFX_PASSWORD:?TLS_PFX_PASSWORD must be set from Key Vault}"
export NAMESPACE="korenet"

bash Infrastructure/helm/scripts/create-tls-secrets-from-keyvault.sh \
  koreconfigsa wildcardcloudcert wildcardvipcert "$TLS_PFX_PASSWORD" korenet \
  korenet-api-tls paylockx-monitor-tls

if [ $? -ne 0 ]; then
    echo -e "${RED}❌ Certificate deployment failed${NC}"
    exit 1
fi

echo -e "${YELLOW}📚 Updating Helm dependencies${NC}"
cd Infrastructure/helm
helm dependency update korenet-umbrella

echo -e "${YELLOW}🚀 Deploying KoreNet umbrella chart${NC}"
helm upgrade --install korenet-local korenet-umbrella \
  --namespace=korenet \
  --values=../../local-values.yaml \
  --timeout=10m \
  --wait

echo -e "${GREEN}✅ KoreNet deployed successfully to local cluster${NC}"

echo -e "${YELLOW}🔍 Verifying deployment${NC}"
kubectl get pods -n korenet
kubectl get secrets -n korenet | grep tls
kubectl get ingress -n korenet

echo -e "${GREEN}🎉 Local KoreNet cluster is ready!${NC}"
echo -e "${YELLOW}📝 To access services locally:${NC}"
echo "  kubectl port-forward -n korenet svc/korenet-api 8080:80"
echo "  kubectl port-forward -n korenet svc/paylockx-monitor 8081:80"
