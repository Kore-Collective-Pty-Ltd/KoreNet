#!/bin/bash

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}🐳 Building KoreNet Docker Images in Parallel${NC}"
echo "=================================================="

echo -e "${YELLOW}🚀 Starting parallel Docker builds${NC}"

VERSION="4.5.1"
REGISTRY="korenetsacr.azurecr.io"

docker build -t $REGISTRY/korenet/api:$VERSION -f ../../KoreNet.API/Dockerfile ../../ &
API_PID=$!

docker build -t $REGISTRY/fabric-data:$VERSION -f ../../Fabric.Data/Dockerfile ../../ &
DATA_PID=$!

docker build -t $REGISTRY/korenet/koreid-module:$VERSION -f ../../KoreID.Module/Dockerfile ../../ &
KOREID_PID=$!

docker build -t $REGISTRY/korenet/lick-module:$VERSION -f ../../LICK.Module/Dockerfile ../../ &
LICK_PID=$!

docker build -t $REGISTRY/korenet/korepulse-module:$VERSION -f ../../KorePulse.Module/Dockerfile ../../ &
PULSE_PID=$!

docker build -t $REGISTRY/korenet/stablecoin-module:$VERSION -f ../../Stablecoin.Module/Dockerfile ../../ &
STABLE_PID=$!

docker build -t $REGISTRY/controlcenter-backend:$VERSION -f /home/ubuntu/repos/ControlCenter/backend/Dockerfile /home/ubuntu/repos/ControlCenter/backend &
CONTROLCENTER_PID=$!

docker build -t $REGISTRY/korenet/korevalues-module:$VERSION -f ../../KoreValues.Module/Dockerfile ../../ &
VALUES_PID=$!

docker build -t $REGISTRY/korenet/koredoctor-module:$VERSION -f ../../KoreDoctor.Module/Dockerfile ../../ &
DOCTOR_PID=$!

docker build -t $REGISTRY/korenet/bitcoin-service:$VERSION -f ../../BitcoinService.Module/Dockerfile ../../ &
BITCOIN_PID=$!

docker build -t $REGISTRY/cryptohost-service:$VERSION -f ../../CryptoHostService.Module/Dockerfile ../../ &
CRYPTO_PID=$!

docker build -t $REGISTRY/korenet/globalmesh-dashboard:$VERSION -f ../../GlobalMesh.Dashboard/Dockerfile ../../ &
MESH_PID=$!

docker build -t $REGISTRY/stripe-webhook:$VERSION -f ../../KoreNet.StripeWebhook/Dockerfile ../../ &
STRIPE_PID=$!

echo -e "${YELLOW}⏳ Waiting for builds to complete${NC}"

BUILD_FAILED=0

wait $API_PID && echo -e "${GREEN}✅ API build completed${NC}" || { echo -e "${RED}❌ API build failed${NC}"; BUILD_FAILED=1; }
wait $DATA_PID && echo -e "${GREEN}✅ Data build completed${NC}" || { echo -e "${RED}❌ Data build failed${NC}"; BUILD_FAILED=1; }
wait $KOREID_PID && echo -e "${GREEN}✅ KoreID build completed${NC}" || { echo -e "${RED}❌ KoreID build failed${NC}"; BUILD_FAILED=1; }
wait $VALUES_PID && echo -e "${GREEN}✅ Values build completed${NC}" || { echo -e "${RED}❌ Values build failed${NC}"; BUILD_FAILED=1; }
wait $LICK_PID && echo -e "${GREEN}✅ LICK build completed${NC}" || { echo -e "${RED}❌ LICK build failed${NC}"; BUILD_FAILED=1; }
wait $PULSE_PID && echo -e "${GREEN}✅ Pulse build completed${NC}" || { echo -e "${RED}❌ Pulse build failed${NC}"; BUILD_FAILED=1; }
wait $STABLE_PID && echo -e "${GREEN}✅ Stablecoin build completed${NC}" || { echo -e "${RED}❌ Stablecoin build failed${NC}"; BUILD_FAILED=1; }
wait $CONTROLCENTER_PID && echo -e "${GREEN}✅ ControlCenter build completed${NC}" || { echo -e "${RED}❌ ControlCenter build failed${NC}"; BUILD_FAILED=1; }
wait $DOCTOR_PID && echo -e "${GREEN}✅ Doctor build completed${NC}" || { echo -e "${RED}❌ Doctor build failed${NC}"; BUILD_FAILED=1; }
wait $BITCOIN_PID && echo -e "${GREEN}✅ Bitcoin build completed${NC}" || { echo -e "${RED}❌ Bitcoin build failed${NC}"; BUILD_FAILED=1; }
wait $CRYPTO_PID && echo -e "${GREEN}✅ CryptoHost build completed${NC}" || { echo -e "${RED}❌ CryptoHost build failed${NC}"; BUILD_FAILED=1; }
wait $MESH_PID && echo -e "${GREEN}✅ GlobalMesh build completed${NC}" || { echo -e "${RED}❌ GlobalMesh build failed${NC}"; BUILD_FAILED=1; }
wait $STRIPE_PID && echo -e "${GREEN}✅ Stripe build completed${NC}" || { echo -e "${RED}❌ Stripe build failed${NC}"; BUILD_FAILED=1; }

if [ $BUILD_FAILED -eq 0 ]; then
    echo -e "${GREEN}🎉 All Docker images built successfully!${NC}"
    echo -e "${YELLOW}📤 Pushing images to Azure Container Registry...${NC}"
    
    docker push $REGISTRY/korenet/api:$VERSION
    docker push $REGISTRY/fabric-data:$VERSION
    docker push $REGISTRY/korenet/koreid-module:$VERSION
    docker push $REGISTRY/korenet/lick-module:$VERSION
    docker push $REGISTRY/korenet/korepulse-module:$VERSION
    docker push $REGISTRY/korenet/stablecoin-module:$VERSION
    docker push $REGISTRY/controlcenter-backend:$VERSION
    docker push $REGISTRY/korenet/korevalues-module:$VERSION
    docker push $REGISTRY/korenet/koredoctor-module:$VERSION
    docker push $REGISTRY/korenet/bitcoin-service:$VERSION
    docker push $REGISTRY/cryptohost-service:$VERSION
    docker push $REGISTRY/korenet/globalmesh-dashboard:$VERSION
    docker push $REGISTRY/stripe-webhook:$VERSION
    
    echo -e "${GREEN}✅ All images pushed to registry successfully!${NC}"
else
    echo -e "${RED}💥 Some Docker builds failed. Check compilation errors above.${NC}"
    exit 1
fi
