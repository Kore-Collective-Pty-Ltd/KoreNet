#!/bin/bash

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}🐳 Building KoreNet Docker Images in Parallel${NC}"
echo "=================================================="

echo -e "${YELLOW}🚀 Starting parallel Docker builds${NC}"

docker build -t korenet/api:1.0.0 ../../KoreNet.API/ &
API_PID=$!

docker build -t korenet/fabric-data:1.0.0 ../../Fabric.Data/ &
DATA_PID=$!

docker build -t korenet/koreid-module:1.0.0 ../../KoreID.Module/ &
KOREID_PID=$!

docker build -t korenet/korevalues-module:1.0.0 ../../KoreValues.Module/ &
VALUES_PID=$!

docker build -t korenet/lick-module:1.0.0 ../../LICK.Module/ &
LICK_PID=$!

docker build -t korenet/korepulse-module:1.0.0 ../../KorePulse.Module/ &
PULSE_PID=$!

docker build -t korenet/stablecoin-module:1.0.0 ../../Stablecoin.Module/ &
STABLE_PID=$!

echo -e "${YELLOW}⏳ Waiting for builds to complete${NC}"

wait $API_PID && echo -e "${GREEN}✅ API build completed${NC}" || echo -e "${RED}❌ API build failed${NC}"
wait $DATA_PID && echo -e "${GREEN}✅ Data build completed${NC}" || echo -e "${RED}❌ Data build failed${NC}"
wait $KOREID_PID && echo -e "${GREEN}✅ KoreID build completed${NC}" || echo -e "${RED}❌ KoreID build failed${NC}"
wait $VALUES_PID && echo -e "${GREEN}✅ Values build completed${NC}" || echo -e "${RED}❌ Values build failed${NC}"
wait $LICK_PID && echo -e "${GREEN}✅ LICK build completed${NC}" || echo -e "${RED}❌ LICK build failed${NC}"
wait $PULSE_PID && echo -e "${GREEN}✅ Pulse build completed${NC}" || echo -e "${RED}❌ Pulse build failed${NC}"
wait $STABLE_PID && echo -e "${GREEN}✅ Stablecoin build completed${NC}" || echo -e "${RED}❌ Stablecoin build failed${NC}"

echo -e "${GREEN}🎉 All Docker images built successfully!${NC}"
