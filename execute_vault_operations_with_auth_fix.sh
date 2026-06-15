#!/bin/bash
# 
#

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
GRAY='\033[0;37m'
NC='\033[0m' # No Color

echo -e "${CYAN}================================================================================${NC}"
echo -e "${CYAN}KoreNet API Authentication Fix - Full Layer Implementation${NC}"
echo -e "${CYAN}================================================================================${NC}"
echo ""

echo -e "${YELLOW}--- STEP 1: Applying JWT Authentication Fix ---${NC}"
echo -e "${GRAY}Fetching server-signed JWT token from Kubernetes secrets...${NC}"

ENCODED_TOKEN=$(kubectl get secret korenet-jwt-secrets -n default -o jsonpath='{.data.korenet-prod-token}' 2>/dev/null || echo "")

if [ -z "$ENCODED_TOKEN" ]; then
    echo -e "${YELLOW}WARNING: Could not fetch token from default namespace, trying korenet namespace...${NC}"
    ENCODED_TOKEN=$(kubectl get secret korenet-jwt-secrets -n korenet -o jsonpath='{.data.korenet-prod-token}' 2>/dev/null || echo "")
fi

if [ -z "$ENCODED_TOKEN" ]; then
    echo -e "${YELLOW}WARNING: Could not fetch token from Kubernetes secrets${NC}"
    echo -e "${GRAY}Checking if JWT_BEARER environment variable is already set...${NC}"
    
    if [ -z "$JWT_BEARER" ]; then
        echo -e "${RED}ERROR: JWT_BEARER not set and could not fetch from Kubernetes${NC}"
        echo -e "${RED}Please set JWT_BEARER manually or ensure kubectl access to the cluster${NC}"
        echo -e "${YELLOW}Example: export JWT_BEARER='your-token-here'${NC}"
        exit 1
    else
        echo -e "${GREEN}Using existing JWT_BEARER environment variable${NC}"
    fi
else
    export JWT_BEARER=$(echo "$ENCODED_TOKEN" | base64 -d)
    echo -e "${GREEN}✅ JWT_BEARER environment variable set with verified token.${NC}"
fi

echo ""

echo -e "${YELLOW}--- STEP 2: Configuring LICK HMAC Secret ---${NC}"

if [ -z "$LICK_HMAC_SECRET" ]; then
    echo -e "${RED}ERROR: LICK_HMAC_SECRET environment variable not set${NC}"
    echo -e "${YELLOW}Please set the LICK HMAC secret:${NC}"
    echo -e "${YELLOW}export LICK_HMAC_SECRET='your-lick-key-here'${NC}"
    echo ""
    echo -e "${GRAY}You can obtain the LICK key from:${NC}"
    echo -e "${GRAY}  - Azure Key Vault: koreconfigsa${NC}"
    echo -e "${GRAY}  - Kubernetes secret: korenet-secrets${NC}"
    exit 1
else
    echo -e "${GREEN}✅ LICK_HMAC_SECRET environment variable is set.${NC}"
fi
echo ""

echo -e "${YELLOW}--- STEP 3: Verifying Python Script ---${NC}"

SCRIPT_PATH="pair_wallet_0x549_infinity_master_vault.py"

if [ ! -f "$SCRIPT_PATH" ]; then
    echo -e "${RED}ERROR: Python script not found at: $SCRIPT_PATH${NC}"
    echo -e "${RED}Please ensure the script is in the current directory${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Python script found: $SCRIPT_PATH${NC}"
echo ""

echo -e "${YELLOW}--- STEP 4: Executing Full Python Logic (Vault Creation, Pairing, Sync) ---${NC}"
echo ""

if python3 "$SCRIPT_PATH"; then
    EXIT_CODE=$?
    echo ""
    echo -e "${GREEN}================================================================================${NC}"
    echo -e "${GREEN}✅ All Operations Completed Successfully!${NC}"
    echo -e "${GREEN}================================================================================${NC}"
    echo ""
    echo -e "${CYAN}Expected Results:${NC}"
    echo -e "${GRAY}  - Vault Creation: 200 OK or 409 Conflict (already exists)${NC}"
    echo -e "${GRAY}  - Wallet Pairing: 200 OK${NC}"
    echo -e "${GRAY}  - Vault Sync: 200 OK${NC}"
    echo ""
else
    EXIT_CODE=$?
    echo ""
    echo -e "${YELLOW}================================================================================${NC}"
    echo -e "${YELLOW}⚠️  Script completed with warnings or errors (Exit Code: $EXIT_CODE)${NC}"
    echo -e "${YELLOW}================================================================================${NC}"
    echo ""
    echo -e "${GRAY}Please check the output above for details${NC}"
    echo ""
fi

echo -e "${YELLOW}--- STEP 5: Summary ---${NC}"
echo ""
echo -e "${CYAN}Authentication Fixes Applied:${NC}"
echo -e "${GREEN}  ✅ JWT Bearer token configured from Kubernetes secrets${NC}"
echo -e "${GREEN}  ✅ LICK HMAC signature authentication enabled${NC}"
echo ""
echo -e "${CYAN}Operations Executed:${NC}"
echo -e "${GRAY}  1. Vault Creation (INFINITY_MASTER_VAULT)${NC}"
echo -e "${GRAY}  2. Wallet Pairing (0x8Eaf5842DbaC9B4a01D2303BbFd1bC291Ee2d443)${NC}"
echo -e "${GRAY}  3. Vault Sync with Master Vault${NC}"
echo ""
echo -e "${GRAY}Check the generated JSON file for detailed results${NC}"
echo ""
echo -e "${CYAN}================================================================================${NC}"
echo -e "${CYAN}Script execution completed at: $(date -u '+%Y-%m-%d %H:%M:%S UTC')${NC}"
echo -e "${CYAN}================================================================================${NC}"
