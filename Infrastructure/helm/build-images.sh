#!/bin/bash

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}🐳 Building KoreNet Docker Images in Parallel${NC}"
echo "=================================================="

echo -e "${YELLOW}🚀 Starting parallel Docker builds${NC}"

docker build -t korenet/api:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
API_PID=$!

docker build -t korenet/fabric-data:2.0.5 -f ../../Fabric.Data/Dockerfile ../../ &
DATA_PID=$!

docker build -t korenet/koreid-module:2.0.5 -f ../../KoreID.Module/Dockerfile ../../ &
KOREID_PID=$!

docker build -t korenet/lick-module:2.0.5 -f ../../LICK.Module/Dockerfile ../../ &
LICK_PID=$!

docker build -t korenet/korepulse-module:2.0.5 -f ../../KorePulse.Module/Dockerfile ../../ &
PULSE_PID=$!

docker build -t korenet/stablecoin-module:2.0.5 -f ../../Stablecoin.Module/Dockerfile ../../ &
STABLE_PID=$!

docker build -t korenet/governance-module:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
GOVERNANCE_PID=$!

docker build -t korenet/compliance-module:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
COMPLIANCE_PID=$!

docker build -t korenet/mesh-module:2.0.5 -f ../../KoreMesh.Module/Dockerfile ../../ &
MESH_PID=$!

docker build -t korenet/ledger-module:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
LEDGER_PID=$!

docker build -t korenet/service-module:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
SERVICE_PID=$!

docker build -t korenet/secure-module:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
SECURE_PID=$!

docker build -t korenet/verify-module:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
VERIFY_PID=$!

docker build -t korenet/onekore-module:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
ONEKORE_PID=$!

docker build -t korenet/cryptohost-module:2.0.5 -f ../../CryptoHostService.Module/Dockerfile ../../ &
CRYPTOHOST_PID=$!

docker build -t korenet/crypto-module:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
CRYPTO_PID=$!

docker build -t korenet/treasury-module:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
TREASURY_PID=$!

docker build -t korenet/security-module:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
SECURITY_PID=$!

docker build -t korenet/oracle-module:2.0.5 -f ../../KoreOracle.Module/Dockerfile ../../ &
ORACLE_PID=$!

docker build -t korenet/bridge-module:2.0.5 -f ../../KoreBridge.Module/Dockerfile ../../ &
BRIDGE_PID=$!

docker build -t korenet/router-module:2.0.5 -f ../../KoreRouter.Module/Dockerfile ../../ &
ROUTER_PID=$!

docker build -t korenet/settlement-module:2.0.5 -f ../../KoreSettlement.Module/Dockerfile ../../ &
SETTLEMENT_PID=$!

docker build -t korenet/values-module:2.0.5 -f ../../KoreValues.Module/Dockerfile ../../ &
VALUES_PID=$!

docker build -t korenet/tunnel-module:2.0.5 -f ../../KoreTunnel.Module/Dockerfile ../../ &
TUNNEL_PID=$!

docker build -t korenet/guard-module:2.0.5 -f ../../KoreGuard.Module/Dockerfile ../../ &
GUARD_PID=$!

docker build -t korenet/doctor-module:2.0.5 -f ../../KoreDoctor.Module/Dockerfile ../../ &
DOCTOR_PID=$!

docker build -t korenet/benjii-module:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
BENJII_PID=$!

docker build -t korenet/globalmesh-dashboard:2.0.5 -f ../../GlobalMesh.Dashboard/Dockerfile ../../ &
DASHBOARD_PID=$!

docker build -t korenet/sentinel-console:2.0.5 -f ../../KoreNet.API/Dockerfile ../../ &
SENTINEL_PID=$!

docker build -t korenet/controlcenter:2.0.5 -f /home/ubuntu/repos/ControlCenter/backend/Dockerfile /home/ubuntu/repos/ControlCenter/backend &
CONTROLCENTER_PID=$!

echo -e "${YELLOW}⏳ Waiting for builds to complete${NC}"

BUILD_FAILED=0

wait $API_PID && echo -e "${GREEN}✅ API build completed${NC}" || { echo -e "${RED}❌ API build failed${NC}"; BUILD_FAILED=1; }
wait $DATA_PID && echo -e "${GREEN}✅ Data build completed${NC}" || { echo -e "${RED}❌ Data build failed${NC}"; BUILD_FAILED=1; }
wait $KOREID_PID && echo -e "${GREEN}✅ KoreID build completed${NC}" || { echo -e "${RED}❌ KoreID build failed${NC}"; BUILD_FAILED=1; }
wait $LICK_PID && echo -e "${GREEN}✅ LICK build completed${NC}" || { echo -e "${RED}❌ LICK build failed${NC}"; BUILD_FAILED=1; }
wait $PULSE_PID && echo -e "${GREEN}✅ Pulse build completed${NC}" || { echo -e "${RED}❌ Pulse build failed${NC}"; BUILD_FAILED=1; }
wait $STABLE_PID && echo -e "${GREEN}✅ Stablecoin build completed${NC}" || { echo -e "${RED}❌ Stablecoin build failed${NC}"; BUILD_FAILED=1; }
wait $GOVERNANCE_PID && echo -e "${GREEN}✅ Governance build completed${NC}" || { echo -e "${RED}❌ Governance build failed${NC}"; BUILD_FAILED=1; }
wait $COMPLIANCE_PID && echo -e "${GREEN}✅ Compliance build completed${NC}" || { echo -e "${RED}❌ Compliance build failed${NC}"; BUILD_FAILED=1; }
wait $MESH_PID && echo -e "${GREEN}✅ Mesh build completed${NC}" || { echo -e "${RED}❌ Mesh build failed${NC}"; BUILD_FAILED=1; }
wait $LEDGER_PID && echo -e "${GREEN}✅ Ledger build completed${NC}" || { echo -e "${RED}❌ Ledger build failed${NC}"; BUILD_FAILED=1; }
wait $SERVICE_PID && echo -e "${GREEN}✅ Service build completed${NC}" || { echo -e "${RED}❌ Service build failed${NC}"; BUILD_FAILED=1; }
wait $SECURE_PID && echo -e "${GREEN}✅ Secure build completed${NC}" || { echo -e "${RED}❌ Secure build failed${NC}"; BUILD_FAILED=1; }
wait $VERIFY_PID && echo -e "${GREEN}✅ Verify build completed${NC}" || { echo -e "${RED}❌ Verify build failed${NC}"; BUILD_FAILED=1; }
wait $ONEKORE_PID && echo -e "${GREEN}✅ OneKore build completed${NC}" || { echo -e "${RED}❌ OneKore build failed${NC}"; BUILD_FAILED=1; }
wait $CRYPTOHOST_PID && echo -e "${GREEN}✅ CryptoHost build completed${NC}" || { echo -e "${RED}❌ CryptoHost build failed${NC}"; BUILD_FAILED=1; }
wait $CRYPTO_PID && echo -e "${GREEN}✅ Crypto build completed${NC}" || { echo -e "${RED}❌ Crypto build failed${NC}"; BUILD_FAILED=1; }
wait $TREASURY_PID && echo -e "${GREEN}✅ Treasury build completed${NC}" || { echo -e "${RED}❌ Treasury build failed${NC}"; BUILD_FAILED=1; }
wait $SECURITY_PID && echo -e "${GREEN}✅ Security build completed${NC}" || { echo -e "${RED}❌ Security build failed${NC}"; BUILD_FAILED=1; }
wait $ORACLE_PID && echo -e "${GREEN}✅ Oracle build completed${NC}" || { echo -e "${RED}❌ Oracle build failed${NC}"; BUILD_FAILED=1; }
wait $BRIDGE_PID && echo -e "${GREEN}✅ Bridge build completed${NC}" || { echo -e "${RED}❌ Bridge build failed${NC}"; BUILD_FAILED=1; }
wait $ROUTER_PID && echo -e "${GREEN}✅ Router build completed${NC}" || { echo -e "${RED}❌ Router build failed${NC}"; BUILD_FAILED=1; }
wait $SETTLEMENT_PID && echo -e "${GREEN}✅ Settlement build completed${NC}" || { echo -e "${RED}❌ Settlement build failed${NC}"; BUILD_FAILED=1; }
wait $VALUES_PID && echo -e "${GREEN}✅ Values build completed${NC}" || { echo -e "${RED}❌ Values build failed${NC}"; BUILD_FAILED=1; }
wait $TUNNEL_PID && echo -e "${GREEN}✅ Tunnel build completed${NC}" || { echo -e "${RED}❌ Tunnel build failed${NC}"; BUILD_FAILED=1; }
wait $GUARD_PID && echo -e "${GREEN}✅ Guard build completed${NC}" || { echo -e "${RED}❌ Guard build failed${NC}"; BUILD_FAILED=1; }
wait $DOCTOR_PID && echo -e "${GREEN}✅ Doctor build completed${NC}" || { echo -e "${RED}❌ Doctor build failed${NC}"; BUILD_FAILED=1; }
wait $BENJII_PID && echo -e "${GREEN}✅ Benjii build completed${NC}" || { echo -e "${RED}❌ Benjii build failed${NC}"; BUILD_FAILED=1; }
wait $DASHBOARD_PID && echo -e "${GREEN}✅ Dashboard build completed${NC}" || { echo -e "${RED}❌ Dashboard build failed${NC}"; BUILD_FAILED=1; }
wait $SENTINEL_PID && echo -e "${GREEN}✅ Sentinel Console build completed${NC}" || { echo -e "${RED}❌ Sentinel Console build failed${NC}"; BUILD_FAILED=1; }
wait $CONTROLCENTER_PID && echo -e "${GREEN}✅ ControlCenter build completed${NC}" || { echo -e "${RED}❌ ControlCenter build failed${NC}"; BUILD_FAILED=1; }

if [ $BUILD_FAILED -eq 0 ]; then
    echo -e "${GREEN}🎉 All Docker images built successfully!${NC}"
else
    echo -e "${RED}💥 Some Docker builds failed. Check compilation errors above.${NC}"
    exit 1
fi
