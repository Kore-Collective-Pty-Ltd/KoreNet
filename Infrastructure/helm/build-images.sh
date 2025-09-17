#!/bin/bash

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${GREEN}🐳 Building KoreNet Docker Images for Azure - API First Deployment${NC}"
echo "==============================================================="

VERSION="7.7.7"
REGISTRY="korenetsacr.azurecr.io"
NAMESPACE="korenet"

echo -e "${BLUE}🚀 Building korenet-api first (priority deployment)${NC}"

# Build korenet-api first for immediate Azure deployment
docker build -t $REGISTRY/$NAMESPACE/korenet-api:$VERSION -f ../../KoreNet.API/Dockerfile ../../
echo -e "${GREEN}✅ korenet-api build completed${NC}"

echo -e "${YELLOW}📤 Pushing korenet-api to Azure Container Registry...${NC}"
docker push $REGISTRY/$NAMESPACE/korenet-api:$VERSION
echo -e "${GREEN}✅ korenet-api pushed to registry${NC}"

echo -e "${YELLOW}🔄 Starting parallel builds for other services${NC}"

# Parallel builds for other services
docker build -t $REGISTRY/$NAMESPACE/fabric-data:$VERSION -f ../../Fabric.Data/Dockerfile ../../ &
DATA_PID=$!

docker build -t $REGISTRY/$NAMESPACE/koreid:$VERSION -f ../../KoreID.Module/Dockerfile ../../ &
KOREID_PID=$!

docker build -t $REGISTRY/$NAMESPACE/lick:$VERSION -f ../../LICK.Module/Dockerfile ../../ &
LICK_PID=$!

docker build -t $REGISTRY/$NAMESPACE/korepulse:$VERSION -f ../../KorePulse.Module/Dockerfile ../../ &
PULSE_PID=$!

docker build -t $REGISTRY/$NAMESPACE/stablecoin:$VERSION -f ../../Stablecoin.Module/Dockerfile ../../ &
STABLE_PID=$!

docker build -t $REGISTRY/$NAMESPACE/controlcenter-backend:$VERSION -f /home/ubuntu/repos/ControlCenter/backend/Dockerfile /home/ubuntu/repos/ControlCenter/backend &
CONTROLCENTER_PID=$!

docker build -t $REGISTRY/$NAMESPACE/korevalues:$VERSION -f ../../KoreValues.Module/Dockerfile ../../ &
VALUES_PID=$!

docker build -t $REGISTRY/$NAMESPACE/koredoctor:$VERSION -f ../../KoreDoctor.Module/Dockerfile ../../ &
DOCTOR_PID=$!

docker build -t $REGISTRY/$NAMESPACE/bitcoin-service:$VERSION -f ../../BitcoinService.Module/Dockerfile ../../ &
BITCOIN_PID=$!

docker build -t $REGISTRY/$NAMESPACE/cryptohost:$VERSION -f ../../CryptoHostService.Module/Dockerfile ../../ &
CRYPTO_PID=$!

docker build -t $REGISTRY/$NAMESPACE/globalmesh:$VERSION -f ../../GlobalMesh.Dashboard/Dockerfile ../../ &
MESH_PID=$!

docker build -t $REGISTRY/$NAMESPACE/stripehook:$VERSION -f ../../KoreNet.StripeWebhook/Dockerfile ../../ &
STRIPE_PID=$!

=======
docker build -t korenet-api:7.7.7 -f ../../KoreNet.API/Dockerfile ../../ &
API_PID=$!

docker build -t fabric-data:7.7.7 -f ../../Fabric.Data/Dockerfile ../../ &
DATA_PID=$!

docker build -t koreid:7.7.7 -f ../../KoreID.Module/Dockerfile ../../ &
KOREID_PID=$!

docker build -t lick:7.7.7 -f ../../LICK.Module/Dockerfile ../../ &
LICK_PID=$!

docker build -t korepulse:7.7.7 -f ../../KorePulse.Module/Dockerfile ../../ &
PULSE_PID=$!

docker build -t stablecoin:7.7.7 -f ../../Stablecoin.Module/Dockerfile ../../ &

STABLE_PID=$!

docker build -t korevault-master:7.7.7 -f ../../KoreVault.Master/Dockerfile ../../ &
KOREVAULT_PID=$!

docker build -t controlcenter:7.7.7 -f /home/ubuntu/repos/ConotrolCenter/backend/Dockerfile /home/ubuntu/repos/ConotrolCenter/backend &
CONTROLCENTER_PID=$!

echo -e "${YELLOW}⏳ Waiting for builds to complete${NC}"

BUILD_FAILED=0

wait $API_PID && echo -e "${GREEN}✅ API build completed${NC}" || { echo -e "${RED}❌ API build failed${NC}"; BUILD_FAILED=1; }
wait $DATA_PID && echo -e "${GREEN}✅ Data build completed${NC}" || { echo -e "${RED}❌ Data build failed${NC}"; BUILD_FAILED=1; }
wait $KOREID_PID && echo -e "${GREEN}✅ KoreID build completed${NC}" || { echo -e "${RED}❌ KoreID build failed${NC}"; BUILD_FAILED=1; }
wait $VALUES_PID && echo -e "${GREEN}✅ Values build completed${NC}" || { echo -e "${RED}❌ Values build failed${NC}"; BUILD_FAILED=1; }
wait $LICK_PID && echo -e "${GREEN}✅ LICK build completed${NC}" || { echo -e "${RED}❌ LICK build failed${NC}"; BUILD_FAILED=1; }
wait $PULSE_PID && echo -e "${GREEN}✅ Pulse build completed${NC}" || { echo -e "${RED}❌ Pulse build failed${NC}"; BUILD_FAILED=1; }
wait $STABLE_PID && echo -e "${GREEN}✅ Stablecoin build completed${NC}" || { echo -e "${RED}❌ Stablecoin build failed${NC}"; BUILD_FAILED=1; }
wait $KOREVAULT_PID && echo -e "${GREEN}✅ KoreVault build completed${NC}" || { echo -e "${RED}❌ KoreVault build failed${NC}"; BUILD_FAILED=1; }
wait $CONTROLCENTER_PID && echo -e "${GREEN}✅ ControlCenter build completed${NC}" || { echo -e "${RED}❌ ControlCenter build failed${NC}"; BUILD_FAILED=1; }
wait $DOCTOR_PID && echo -e "${GREEN}✅ Doctor build completed${NC}" || { echo -e "${RED}❌ Doctor build failed${NC}"; BUILD_FAILED=1; }
wait $BITCOIN_PID && echo -e "${GREEN}✅ Bitcoin build completed${NC}" || { echo -e "${RED}❌ Bitcoin build failed${NC}"; BUILD_FAILED=1; }
wait $CRYPTO_PID && echo -e "${GREEN}✅ CryptoHost build completed${NC}" || { echo -e "${RED}❌ CryptoHost build failed${NC}"; BUILD_FAILED=1; }
wait $MESH_PID && echo -e "${GREEN}✅ GlobalMesh build completed${NC}" || { echo -e "${RED}❌ GlobalMesh build failed${NC}"; BUILD_FAILED=1; }
wait $STRIPE_PID && echo -e "${GREEN}✅ Stripe build completed${NC}" || { echo -e "${RED}❌ Stripe build failed${NC}"; BUILD_FAILED=1; }

if [ $BUILD_FAILED -eq 0 ]; then
    echo -e "${GREEN}🎉 All Docker images built successfully!${NC}"
    echo -e "${YELLOW}📤 Pushing images to Azure Container Registry...${NC}"
    
    docker push $REGISTRY/korenet-api:$VERSION
    docker push $REGISTRY/fabric-data:$VERSION
    docker push $REGISTRY/koreid:$VERSION
    docker push $REGISTRY/lick:$VERSION
    docker push $REGISTRY/korepulse:$VERSION
    docker push $REGISTRY/stablecoin:$VERSION
    docker push $REGISTRY/controlcenter-backend:$VERSION
    docker push $REGISTRY/korevalues:$VERSION
    docker push $REGISTRY/koredoctor:$VERSION
    docker push $REGISTRY/bitcoin-service:$VERSION
    docker push $REGISTRY/cryptohost:$VERSION
    docker push $REGISTRY/globalmesh:$VERSION
    docker push $REGISTRY/stripehook:$VERSION
    
    echo -e "${GREEN}✅ All images pushed to registry successfully!${NC}"

if [ $BUILD_FAILED -eq 0 ]; then
    echo -e "${GREEN}🎉 All Docker images built successfully!${NC}"
else
    echo -e "${RED}💥 Some Docker builds failed. Check compilation errors above.${NC}"
    exit 1
fi
