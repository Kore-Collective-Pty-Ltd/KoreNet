#!/bin/bash

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}🐳 Building KoreNet Docker Images in Parallel${NC}"
echo "=================================================="

echo -e "${YELLOW}🚀 Starting parallel Docker builds${NC}"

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

docker build -t korenet/korevault-master:1.0.0 -f ../../KoreVault.Master/Dockerfile ../../ &
KOREVAULT_PID=$!

docker build -t korenet/controlcenter:1.0.0 -f /home/ubuntu/repos/ConotrolCenter/backend/Dockerfile /home/ubuntu/repos/ConotrolCenter/backend &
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

if [ $BUILD_FAILED -eq 0 ]; then
    echo -e "${GREEN}🎉 All Docker images built successfully!${NC}"
else
    echo -e "${RED}💥 Some Docker builds failed. Check compilation errors above.${NC}"
    exit 1
fi
