#!/bin/bash

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${GREEN}🐳 Building KoreNet Docker Images for Azure - API First Deployment${NC}"
echo "==============================================================="

VERSION="77.7.7"
REGISTRY="korenetsacr.azurecr.io"
NAMESPACE="korenet"

echo -e "${BLUE}🚀 Building korenet-api first (priority deployment)${NC}"

# Build korenet-api first for immediate Azure deployment
docker build -t $REGISTRY/$NAMESPACE/korenet-api:$VERSION -f ../../KoreNet.API/Dockerfile ../../
echo -e "${GREEN}✅ korenet-api build completed${NC}"

echo -e "${YELLOW}📤 Pushing korenet-api to Azure Container Registry...${NC}"
docker push $REGISTRY/$NAMESPACE/korenet-api:$VERSION
echo -e "${GREEN}✅ korenet-api pushed to registry${NC}"

echo -e "${YELLOW}🔄 Building required services: cryptohost, stripehook, globalmesh${NC}"

# Build required services as per user specification
docker build -t $REGISTRY/$NAMESPACE/cryptohost:$VERSION -f ../../CryptoHostService.Module/Dockerfile ../../
echo -e "${GREEN}✅ cryptohost build completed${NC}"

docker build -t $REGISTRY/$NAMESPACE/globalmesh:$VERSION -f ../../GlobalMesh.Dashboard/Dockerfile ../../
echo -e "${GREEN}✅ globalmesh build completed${NC}"

docker build -t $REGISTRY/$NAMESPACE/stripehook:$VERSION -f ../../KoreNet.StripeWebhook/Dockerfile ../../
echo -e "${GREEN}✅ stripehook build completed${NC}"

echo -e "${YELLOW}📤 Pushing required services to Azure Container Registry...${NC}"
docker push $REGISTRY/$NAMESPACE/cryptohost:$VERSION
docker push $REGISTRY/$NAMESPACE/globalmesh:$VERSION
docker push $REGISTRY/$NAMESPACE/stripehook:$VERSION

echo -e "${GREEN}✅ All required services pushed to registry successfully!${NC}"
echo -e "${GREEN}🎉 Azure deployment build completed: korenet-api, cryptohost, stripehook, globalmesh${NC}"
