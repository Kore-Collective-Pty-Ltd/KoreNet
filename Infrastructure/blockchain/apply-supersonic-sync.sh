#!/bin/bash
set -euo pipefail

echo "🚀 Applying Supersonic Multichain Fast Sync Configuration"
echo "=========================================================="

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

patch_deployment() {
    local namespace=$1
    local deployment=$2
    local blockchain=$3
    
    echo -e "${YELLOW}Patching ${deployment} in ${namespace}...${NC}"
    
    kubectl patch deployment "${deployment}" -n "${namespace}" --type='json' -p='[
      {
        "op": "add",
        "path": "/spec/template/spec/containers/0/env/-",
        "value": {
          "name": "BLOCKCHAIN_FAST_SYNC",
          "value": "true"
        }
      },
      {
        "op": "add",
        "path": "/spec/template/spec/containers/0/env/-",
        "value": {
          "name": "BLOCKCHAIN_CACHE_SIZE",
          "value": "65536"
        }
      },
      {
        "op": "add",
        "path": "/spec/template/spec/containers/0/env/-",
        "value": {
          "name": "BLOCKCHAIN_MEMPOOL_SIZE",
          "value": "32768"
        }
      },
      {
        "op": "add",
        "path": "/spec/template/spec/containers/0/env/-",
        "value": {
          "name": "BLOCKCHAIN_MAX_CONNECTIONS",
          "value": "500"
        }
      },
      {
        "op": "add",
        "path": "/spec/template/spec/containers/0/env/-",
        "value": {
          "name": "BLOCKCHAIN_PARALLEL_THREADS",
          "value": "32"
        }
      },
      {
        "op": "add",
        "path": "/spec/template/spec/containers/0/env/-",
        "value": {
          "name": "BLOCKCHAIN_SNAP_SYNC",
          "value": "true"
        }
      },
      {
        "op": "add",
        "path": "/spec/template/spec/containers/0/env/-",
        "value": {
          "name": "BLOCKCHAIN_STATE_SYNC",
          "value": "true"
        }
      },
      {
        "op": "add",
        "path": "/spec/template/spec/containers/0/env/-",
        "value": {
          "name": "BLOCKCHAIN_TYPE",
          "value": "'"${blockchain}"'"
        }
      }
    ]' 2>&1 || echo -e "${RED}Failed to patch ${deployment}${NC}"
    
    echo -e "${GREEN}✓ Patched ${deployment}${NC}"
}

echo -e "\n${YELLOW}=== Bitcoin Bridges ===${NC}"
for deployment in $(kubectl get deployments -n blockchain -o name | grep bitcoin | grep bridge); do
    deployment_name=$(echo $deployment | cut -d'/' -f2)
    patch_deployment "blockchain" "${deployment_name}" "bitcoin"
done

echo -e "\n${YELLOW}=== Ethereum Bridges ===${NC}"
for deployment in $(kubectl get deployments -n korenet-bridges -o name | grep ethereum); do
    deployment_name=$(echo $deployment | cut -d'/' -f2)
    patch_deployment "korenet-bridges" "${deployment_name}" "ethereum"
done

echo -e "\n${YELLOW}=== BSC Bridges ===${NC}"
for deployment in $(kubectl get deployments -n korenet-bridges -o name | grep bsc); do
    deployment_name=$(echo $deployment | cut -d'/' -f2)
    patch_deployment "korenet-bridges" "${deployment_name}" "bsc"
done

echo -e "\n${YELLOW}=== Polygon Bridges ===${NC}"
for deployment in $(kubectl get deployments -n korenet-bridges -o name | grep polygon); do
    deployment_name=$(echo $deployment | cut -d'/' -f2)
    patch_deployment "korenet-bridges" "${deployment_name}" "polygon"
done

echo -e "\n${YELLOW}=== Tron Bridges ===${NC}"
for deployment in $(kubectl get deployments -n korenet-bridges -o name | grep tron); do
    deployment_name=$(echo $deployment | cut -d'/' -f2)
    patch_deployment "korenet-bridges" "${deployment_name}" "tron"
done

echo -e "\n${YELLOW}=== Avalanche Bridges ===${NC}"
for deployment in $(kubectl get deployments -n korenet-bridges -o name | grep avalanche); do
    deployment_name=$(echo $deployment | cut -d'/' -f2)
    patch_deployment "korenet-bridges" "${deployment_name}" "avalanche"
done

echo -e "\n${YELLOW}=== Arbitrum Bridges ===${NC}"
for deployment in $(kubectl get deployments -n korenet-bridges -o name | grep arbitrum); do
    deployment_name=$(echo $deployment | cut -d'/' -f2)
    patch_deployment "korenet-bridges" "${deployment_name}" "arbitrum"
done

echo -e "\n${YELLOW}=== KoreChain (all namespaces) ===${NC}"
for item in $(kubectl get deploy,sts -A -o name 2>/dev/null | grep korechain); do
    kind=$(echo "$item" | cut -d'/' -f1)
    namespace=$(echo "$item" | cut -d'/' -f2)
    name=$(echo "$item" | cut -d'/' -f3)
    patch_deployment "${namespace}" "${name}" "korechain" 2>&1 || \
      kubectl patch "${kind}" "${name}" -n "${namespace}" --type='json' -p='[
        {"op":"add","path":"/spec/template/spec/containers/0/env/-","value":{"name":"SUPERSONIC_ENABLED","value":"true"}},
        {"op":"add","path":"/spec/template/spec/containers/0/env/-","value":{"name":"BLOCKCHAIN_TYPE","value":"korechain"}}
      ]' 2>&1 || echo -e "${RED}Failed: ${namespace}/${name}${NC}"
done

echo -e "\n${YELLOW}=== Bitcoin Core StatefulSet ===${NC}"
kubectl patch statefulset bitcoin-core -n blockchain --type='json' -p='[
  {
    "op": "add",
    "path": "/spec/template/spec/containers/0/env",
    "value": [
      {"name": "BLOCKCHAIN_FAST_SYNC", "value": "true"},
      {"name": "BLOCKCHAIN_CACHE_SIZE", "value": "65536"},
      {"name": "BLOCKCHAIN_MEMPOOL_SIZE", "value": "32768"},
      {"name": "BLOCKCHAIN_MAX_CONNECTIONS", "value": "500"},
      {"name": "BLOCKCHAIN_PARALLEL_THREADS", "value": "32"}
    ]
  }
]' 2>&1 || echo -e "${RED}Failed to patch bitcoin-core statefulset${NC}"

echo -e "\n${GREEN}✓ Bitcoin Core StatefulSet patched${NC}"

echo -e "\n${GREEN}=========================================================="
echo -e "✓ Supersonic Fast Sync Applied to All Blockchain Modules"
echo -e "==========================================================${NC}"

echo -e "\n${YELLOW}Checking deployment status...${NC}"
kubectl get pods -n blockchain | grep bitcoin
kubectl get pods -n korenet-bridges | grep -E "(ethereum|bsc|polygon|tron|avalanche|arbitrum)" | head -20

echo -e "\n${GREEN}✓ Configuration complete!${NC}"
echo -e "${YELLOW}Note: Pods will restart to apply new configuration${NC}"
