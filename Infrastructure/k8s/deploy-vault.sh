#!/bin/bash
set -e


SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TEMPLATE_FILE="${SCRIPT_DIR}/vault-deployment-job-template.yaml"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}=========================================="
echo "KoreNet Universal Vault Deployment"
echo "Deployment Method: Fabric gRPC (Server-Side)"
echo -e "==========================================${NC}"
echo ""

if [ -z "$1" ]; then
  echo -e "${RED}ERROR: No vault configuration file provided${NC}"
  echo "Usage: $0 <vault-config.json>"
  echo ""
  echo "Example:"
  echo "  $0 /path/to/abn-amro-vault-config.json"
  exit 1
fi

CONFIG_FILE="$1"

if [ ! -f "$CONFIG_FILE" ]; then
  echo -e "${RED}ERROR: Configuration file not found: $CONFIG_FILE${NC}"
  exit 1
fi

echo -e "${GREEN}✓ Configuration file found: $CONFIG_FILE${NC}"

VAULT_ID=$(jq -r '.vaultId' "$CONFIG_FILE")
VAULT_NAME=$(jq -r '.vaultName' "$CONFIG_FILE")
VAULT_TYPE=$(jq -r '.vaultType' "$CONFIG_FILE")
BANK_NAME=$(jq -r '.bankName' "$CONFIG_FILE")
ACCOUNT_NUMBER=$(jq -r '.accountNumber' "$CONFIG_FILE")
SWIFT_CODE=$(jq -r '.swiftCode' "$CONFIG_FILE")
ACCOUNT_HOLDER=$(jq -r '.accountHolder' "$CONFIG_FILE")
CUSTODIAN_NAME=$(jq -r '.custodian' "$CONFIG_FILE")
CUSTODIAN_EMAIL=$(jq -r '.custodianEmail' "$CONFIG_FILE")
INITIAL_BALANCE=$(jq -r '.initialBalance' "$CONFIG_FILE")
CURRENCY=$(jq -r '.currency' "$CONFIG_FILE")
ESCROW_ENABLED=$(jq -r '.escrow.enabled' "$CONFIG_FILE")
ESCROW_NAME=$(jq -r '.escrow.escrowName' "$CONFIG_FILE")
ESCROW_AMOUNT=$(jq -r '.escrow.escrowAmount' "$CONFIG_FILE")
ESCROW_CURRENCY=$(jq -r '.escrow.escrowCurrency' "$CONFIG_FILE")
ESCROW_SIGNATORIES=$(jq -c '.escrow.signatories' "$CONFIG_FILE")
REQUIRED_SIGNATURES=$(jq -r '.escrow.requiredSignatures' "$CONFIG_FILE")
DEPLOYMENT_TIMESTAMP=$(date -u +%Y-%m-%dT%H:%M:%SZ)

echo ""
echo -e "${BLUE}Vault Configuration:${NC}"
echo "  Vault ID: $VAULT_ID"
echo "  Vault Name: $VAULT_NAME"
echo "  Type: $VAULT_TYPE"
echo "  Bank: $BANK_NAME"
echo "  Account: $ACCOUNT_NUMBER"
echo "  SWIFT: $SWIFT_CODE"
echo "  Holder: $ACCOUNT_HOLDER"
echo "  Custodian: $CUSTODIAN_NAME ($CUSTODIAN_EMAIL)"
echo "  Initial Balance: $CURRENCY $INITIAL_BALANCE"
echo ""
echo -e "${BLUE}Escrow Configuration:${NC}"
echo "  Enabled: $ESCROW_ENABLED"
echo "  Name: $ESCROW_NAME"
echo "  Amount: $ESCROW_CURRENCY $ESCROW_AMOUNT"
echo "  Required Signatures: $REQUIRED_SIGNATURES"
echo ""

read -p "Deploy this vault? (yes/no): " CONFIRM
if [ "$CONFIRM" != "yes" ]; then
  echo -e "${YELLOW}Deployment cancelled${NC}"
  exit 0
fi

echo ""
echo -e "${BLUE}Preparing deployment...${NC}"

TEMP_MANIFEST=$(mktemp)

export VAULT_ID VAULT_NAME VAULT_TYPE BANK_NAME ACCOUNT_NUMBER SWIFT_CODE
export ACCOUNT_HOLDER CUSTODIAN_NAME CUSTODIAN_EMAIL INITIAL_BALANCE CURRENCY
export ESCROW_ENABLED ESCROW_NAME ESCROW_AMOUNT ESCROW_CURRENCY
export ESCROW_SIGNATORIES REQUIRED_SIGNATURES DEPLOYMENT_TIMESTAMP

envsubst < "$TEMPLATE_FILE" > "$TEMP_MANIFEST"

echo -e "${GREEN}✓ Deployment manifest prepared${NC}"

if ! command -v kubectl &> /dev/null; then
  echo -e "${RED}ERROR: kubectl not found. Please install kubectl.${NC}"
  rm "$TEMP_MANIFEST"
  exit 1
fi

echo ""
echo -e "${BLUE}Checking cluster connectivity...${NC}"
if ! kubectl cluster-info &> /dev/null; then
  echo -e "${RED}ERROR: Cannot connect to Kubernetes cluster${NC}"
  echo "Please configure kubectl with: az aks get-credentials -g korenetprod -n akskoreneet"
  rm "$TEMP_MANIFEST"
  exit 1
fi
echo -e "${GREEN}✓ Connected to Kubernetes cluster${NC}"

echo ""
echo -e "${BLUE}Checking Fabric service...${NC}"
if ! kubectl get service fabric-data -n default &> /dev/null; then
  echo -e "${YELLOW}WARNING: fabric-data service not found in default namespace${NC}"
  echo "The job may fail if Fabric service is not available"
  read -p "Continue anyway? (yes/no): " CONTINUE
  if [ "$CONTINUE" != "yes" ]; then
    echo -e "${YELLOW}Deployment cancelled${NC}"
    rm "$TEMP_MANIFEST"
    exit 0
  fi
else
  echo -e "${GREEN}✓ Fabric service found${NC}"
fi

echo ""
echo -e "${BLUE}Deploying vault to Kubernetes...${NC}"
if kubectl apply -f "$TEMP_MANIFEST"; then
  echo -e "${GREEN}✓ Vault deployment job created${NC}"
else
  echo -e "${RED}✗ Failed to create deployment job${NC}"
  rm "$TEMP_MANIFEST"
  exit 1
fi

rm "$TEMP_MANIFEST"

echo ""
echo -e "${BLUE}Monitoring deployment job...${NC}"
JOB_NAME="vault-deployment-${VAULT_ID}"

sleep 2

POD_NAME=$(kubectl get pods -l job-name=$JOB_NAME -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")

if [ -z "$POD_NAME" ]; then
  echo -e "${YELLOW}Waiting for pod to be created...${NC}"
  sleep 5
  POD_NAME=$(kubectl get pods -l job-name=$JOB_NAME -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || echo "")
fi

if [ -n "$POD_NAME" ]; then
  echo -e "${GREEN}✓ Pod created: $POD_NAME${NC}"
  echo ""
  echo -e "${BLUE}Streaming pod logs...${NC}"
  echo "=========================================="
  kubectl logs -f "$POD_NAME" 2>/dev/null || true
  echo "=========================================="
  echo ""
  
  JOB_STATUS=$(kubectl get job $JOB_NAME -o jsonpath='{.status.succeeded}' 2>/dev/null || echo "0")
  
  if [ "$JOB_STATUS" = "1" ]; then
    echo -e "${GREEN}✓✓✓ VAULT DEPLOYED SUCCESSFULLY ✓✓✓${NC}"
    echo ""
    echo "Vault Details:"
    echo "  Vault ID: $VAULT_ID"
    echo "  Vault Name: $VAULT_NAME"
    echo "  Type: $VAULT_TYPE"
    echo "  Balance: $CURRENCY $INITIAL_BALANCE"
    echo "  Escrow: $ESCROW_CURRENCY $ESCROW_AMOUNT"
    echo "  Deployment Method: Fabric gRPC (Server-Side)"
    echo "  Timestamp: $DEPLOYMENT_TIMESTAMP"
    echo ""
    echo -e "${BLUE}To view job details:${NC}"
    echo "  kubectl describe job $JOB_NAME"
    echo ""
    echo -e "${BLUE}To view pod logs again:${NC}"
    echo "  kubectl logs $POD_NAME"
    exit 0
  else
    echo -e "${RED}✗✗✗ VAULT DEPLOYMENT FAILED ✗✗✗${NC}"
    echo ""
    echo -e "${BLUE}To debug:${NC}"
    echo "  kubectl describe job $JOB_NAME"
    echo "  kubectl logs $POD_NAME"
    echo "  kubectl describe pod $POD_NAME"
    exit 1
  fi
else
  echo -e "${YELLOW}Could not find pod for job $JOB_NAME${NC}"
  echo ""
  echo -e "${BLUE}To monitor manually:${NC}"
  echo "  kubectl get jobs"
  echo "  kubectl get pods -l job-name=$JOB_NAME"
  echo "  kubectl logs -f <pod-name>"
fi
