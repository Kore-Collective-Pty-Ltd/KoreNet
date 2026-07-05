#!/bin/bash
set -e

echo "=========================================="
echo "KoreNet Full Blockchain Production Deploy"
echo "Version: 7.7.7"
echo "=========================================="

GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}Enabling all blockchain services...${NC}"

cd /home/ubuntu/repos/KoreNet/Infrastructure/helm/korenet-umbrella

cat > blockchain-production-values.yaml <<'EOF'
global:
  productionMode: true
  blockchainMode: "PRODUCTION"
  enableAllBridges: true
  enableAllOracles: true
  enableAllValidators: true

bitcoin-node:
  enabled: true
  replicas: 3
  storage: 16Ti
  mode: mainnet
  
bitcoin-service:
  enabled: true
  replicas: 3

ethereum-node:
  enabled: true
  replicas: 3
  mode: mainnet
  
ethereum-service:
  enabled: true
  replicas: 3

validators:
  bitcoin:
    enabled: true
    network: mainnet
  ethereum:
    enabled: true
    network: mainnet
  tron:
    enabled: true
    network: mainnet
  bsc:
    enabled: true
    network: mainnet
  polygon:
    enabled: true
    network: mainnet
  avalanche:
    enabled: true
    network: mainnet
  arbitrum:
    enabled: true
    network: mainnet
  optimism:
    enabled: true
    network: mainnet
  base:
    enabled: true
    network: mainnet
  fantom:
    enabled: true
    network: mainnet

korebridge:
  enabled: true
  replicas: 3
  bridges:
    ethereum-bitcoin: true
    tron-ethereum: true
    bsc-polygon: true
    avalanche-ethereum: true
    arbitrum-ethereum: true
    optimism-ethereum: true
  mode: production

koreoracle:
  enabled: true
  replicas: 3
  feeds:
    - chainlink
    - pyth
    - band
    - tellor
  mode: production

atomicswap:
  enabled: true
  replicas: 3
  
smartcontract:
  enabled: true
  replicas: 3

governance:
  enabled: true
  replicas: 3

compliance:
  enabled: true
  replicas: 3
  
flashloan:
  enabled: true
  replicas: 3
  
flashmint:
  enabled: true
  replicas: 3

explorer:
  enabled: true
  replicas: 2
  chains:
    - bitcoin
    - ethereum
    - tron
    - bsc
    - polygon

productionSettings:
  disableMocks: true
  disableSimulations: true
  disableTestMode: true
  disableDevelopmentMode: true
  enableRealBlockchainTransactions: true
  enableRealSettlement: true
  enableProductionAPIs: true
EOF

echo -e "${GREEN}Created blockchain-production-values.yaml${NC}"

echo -e "${BLUE}Deploying full blockchain infrastructure...${NC}"

helm upgrade korenet . \
  --namespace korenet \
  --create-namespace \
  -f override-values.yaml \
  -f blockchain-production-values.yaml \
  --set global.productionMode=true \
  --set global.blockchainMode=PRODUCTION \
  --timeout 30m \
  --wait

echo -e "${GREEN}✅ Full blockchain infrastructure deployed!${NC}"

echo -e "${BLUE}Verifying blockchain services...${NC}"

kubectl get pods -n korenet | grep -E "bitcoin|ethereum|tron|bsc|polygon|avalanche|bridge|oracle|validator|chain" || true

echo -e "${GREEN}=========================================="
echo "Deployment Complete!"
echo "=========================================${NC}"
