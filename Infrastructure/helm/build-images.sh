#!/bin/bash

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}🐳 Building KoreNet Docker Images in Parallel${NC}"
echo "=================================================="

echo -e "${YELLOW}🚀 Starting parallel Docker builds${NC}"

<<<<<<< HEAD
VERSION="7.7.7"
REGISTRY="korenetsacr.azurecr.io"

docker build -t $REGISTRY/korenet/api:$VERSION -f ../../KoreNet.API/Dockerfile ../../ &
API_PID=$!

docker build -t $REGISTRY/fabric-data:$VERSION -f ../../Fabric.Data/Dockerfile ../../ &
DATA_PID=$!

docker build -t $REGISTRY/koreid:$VERSION -f ../../KoreID.Module/Dockerfile ../../ &
KOREID_PID=$!

docker build -t $REGISTRY/lick:$VERSION -f ../../LICK.Module/Dockerfile ../../ &
LICK_PID=$!

docker build -t $REGISTRY/korepulse:$VERSION -f ../../KorePulse.Module/Dockerfile ../../ &
PULSE_PID=$!

docker build -t $REGISTRY/stablecoin:$VERSION -f ../../Stablecoin.Module/Dockerfile ../../ &
STABLE_PID=$!

docker build -t $REGISTRY/controlcenter-backend:$VERSION -f /home/ubuntu/repos/ControlCenter/backend/Dockerfile /home/ubuntu/repos/ControlCenter/backend &
CONTROLCENTER_PID=$!

docker build -t $REGISTRY/korevalues:$VERSION -f ../../KoreValues.Module/Dockerfile ../../ &
VALUES_PID=$!

docker build -t $REGISTRY/koredoctor:$VERSION -f ../../KoreDoctor.Module/Dockerfile ../../ &
DOCTOR_PID=$!

docker build -t $REGISTRY/bitcoin-service:$VERSION -f ../../BitcoinService.Module/Dockerfile ../../ &
BITCOIN_PID=$!

docker build -t $REGISTRY/cryptohost-service:$VERSION -f ../../CryptoHostService.Module/Dockerfile ../../ &
CRYPTO_PID=$!

docker build -t $REGISTRY/globalmesh-dashboard:$VERSION -f ../../GlobalMesh.Dashboard/Dockerfile ../../ &
MESH_PID=$!

docker build -t $REGISTRY/stripe-webhook:$VERSION -f ../../KoreNet.StripeWebhook/Dockerfile ../../ &
STRIPE_PID=$!

=======
docker build -t korenet/api:1.0.0 -f ../../KoreNet.API/Dockerfile ../../ &
API_PID=$!

docker build -t korenet/fabric-data:1.0.0 -f ../../Fabric.Data/Dockerfile ../../ &
DATA_PID=$!

docker build -t korenet/koreid-module:1.0.0 -f ../../KoreID.Module/Dockerfile ../../ &
KOREID_PID=$!

docker build -t korenet/lick-module:1.0.0 -f ../../LICK.Module/Dockerfile ../../ &
LICK_PID=$!

docker build -t korenet/korepulse-module:1.0.0 -f ../../KorePulse.Module/Dockerfile ../../ &
PULSE_PID=$!

docker build -t korenet/stablecoin-module:1.0.0 -f ../../Stablecoin.Module/Dockerfile ../../ &

STABLE_PID=$!

<<<<<<< HEAD
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
=======
docker build -t korenet/korevault-master:1.0.0 -f ../../KoreVault.Master/Dockerfile ../../ &
KOREVAULT_PID=$!

docker build -t korenet/controlcenter:1.0.0 -f /home/ubuntu/repos/ConotrolCenter/backend/Dockerfile /home/ubuntu/repos/ConotrolCenter/backend &
CONTROLCENTER_PID=$!

>>>>>>> devin/1755443104-korevault-production-deployment
echo -e "${YELLOW}⏳ Waiting for builds to complete${NC}"

BUILD_FAILED=0

wait $API_PID && echo -e "${GREEN}✅ API build completed${NC}" || { echo -e "${RED}❌ API build failed${NC}"; BUILD_FAILED=1; }
wait $DATA_PID && echo -e "${GREEN}✅ Data build completed${NC}" || { echo -e "${RED}❌ Data build failed${NC}"; BUILD_FAILED=1; }
wait $KOREID_PID && echo -e "${GREEN}✅ KoreID build completed${NC}" || { echo -e "${RED}❌ KoreID build failed${NC}"; BUILD_FAILED=1; }
wait $VALUES_PID && echo -e "${GREEN}✅ Values build completed${NC}" || { echo -e "${RED}❌ Values build failed${NC}"; BUILD_FAILED=1; }
wait $LICK_PID && echo -e "${GREEN}✅ LICK build completed${NC}" || { echo -e "${RED}❌ LICK build failed${NC}"; BUILD_FAILED=1; }
wait $PULSE_PID && echo -e "${GREEN}✅ Pulse build completed${NC}" || { echo -e "${RED}❌ Pulse build failed${NC}"; BUILD_FAILED=1; }
wait $STABLE_PID && echo -e "${GREEN}✅ Stablecoin build completed${NC}" || { echo -e "${RED}❌ Stablecoin build failed${NC}"; BUILD_FAILED=1; }
<<<<<<< HEAD
<<<<<<< HEAD
=======
wait $KOREVAULT_PID && echo -e "${GREEN}✅ KoreVault build completed${NC}" || { echo -e "${RED}❌ KoreVault build failed${NC}"; BUILD_FAILED=1; }
>>>>>>> devin/1755443104-korevault-production-deployment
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
    docker push $REGISTRY/koreid:$VERSION
    docker push $REGISTRY/lick:$VERSION
    docker push $REGISTRY/korepulse:$VERSION
    docker push $REGISTRY/stablecoin:$VERSION
    docker push $REGISTRY/controlcenter-backend:$VERSION
    docker push $REGISTRY/korevalues:$VERSION
    docker push $REGISTRY/koredoctor:$VERSION
    docker push $REGISTRY/bitcoin-service:$VERSION
    docker push $REGISTRY/cryptohost-service:$VERSION
    docker push $REGISTRY/globalmesh-dashboard:$VERSION
    docker push $REGISTRY/stripe-webhook:$VERSION
    
    echo -e "${GREEN}✅ All images pushed to registry successfully!${NC}"
=======

if [ $BUILD_FAILED -eq 0 ]; then
    echo -e "${GREEN}🎉 All Docker images built successfully!${NC}"
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
else
    echo -e "${RED}💥 Some Docker builds failed. Check compilation errors above.${NC}"
    exit 1
fi
