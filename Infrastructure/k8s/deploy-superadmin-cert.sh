#!/bin/bash
set -e


SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CERT_FILE="${SCRIPT_DIR}/../../korenet-superadmin.pfx"
SECRET_NAME="korenet-superadmin-cert"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}=========================================="
echo "KoreNet Superadmin Certificate Deployment"
echo "==========================================${NC}"
echo ""

if [ ! -f "$CERT_FILE" ]; then
  echo -e "${RED}ERROR: Certificate file not found: $CERT_FILE${NC}"
  exit 1
fi

echo -e "${GREEN}✓ Certificate file found: $CERT_FILE${NC}"
echo ""

deploy_to_cluster() {
  local RESOURCE_GROUP=$1
  local CLUSTER_NAME=$2
  local ENVIRONMENT=$3
  
  echo -e "${BLUE}Deploying to ${ENVIRONMENT} cluster...${NC}"
  echo "  Resource Group: $RESOURCE_GROUP"
  echo "  Cluster: $CLUSTER_NAME"
  echo ""
  
  echo "Getting AKS credentials..."
  if ! az aks get-credentials --resource-group "$RESOURCE_GROUP" --name "$CLUSTER_NAME" --overwrite-existing 2>&1 | grep -q "Merged"; then
    echo -e "${RED}✗ Failed to get AKS credentials${NC}"
    return 1
  fi
  echo -e "${GREEN}✓ AKS credentials obtained${NC}"
  
  echo ""
  echo "Deploying certificate to default namespace..."
  if kubectl get secret "$SECRET_NAME" -n default &>/dev/null; then
    echo -e "${YELLOW}Secret already exists in default namespace, deleting...${NC}"
    kubectl delete secret "$SECRET_NAME" -n default
  fi
  
  kubectl create secret generic "$SECRET_NAME" \
    --from-file=korenet-superadmin.pfx="$CERT_FILE" \
    --namespace=default
  
  if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Certificate deployed to default namespace${NC}"
  else
    echo -e "${RED}✗ Failed to deploy certificate to default namespace${NC}"
    return 1
  fi
  
  if kubectl get namespace korenet &>/dev/null; then
    echo ""
    echo "Deploying certificate to korenet namespace..."
    if kubectl get secret "$SECRET_NAME" -n korenet &>/dev/null; then
      echo -e "${YELLOW}Secret already exists in korenet namespace, deleting...${NC}"
      kubectl delete secret "$SECRET_NAME" -n korenet
    fi
    
    kubectl create secret generic "$SECRET_NAME" \
      --from-file=korenet-superadmin.pfx="$CERT_FILE" \
      --namespace=korenet
    
    if [ $? -eq 0 ]; then
      echo -e "${GREEN}✓ Certificate deployed to korenet namespace${NC}"
    else
      echo -e "${YELLOW}⚠ Failed to deploy certificate to korenet namespace${NC}"
    fi
  fi
  
  if kubectl get namespace korevault-prod &>/dev/null; then
    echo ""
    echo "Deploying certificate to korevault-prod namespace..."
    if kubectl get secret "$SECRET_NAME" -n korevault-prod &>/dev/null; then
      echo -e "${YELLOW}Secret already exists in korevault-prod namespace, deleting...${NC}"
      kubectl delete secret "$SECRET_NAME" -n korevault-prod
    fi
    
    kubectl create secret generic "$SECRET_NAME" \
      --from-file=korenet-superadmin.pfx="$CERT_FILE" \
      --namespace=korevault-prod
    
    if [ $? -eq 0 ]; then
      echo -e "${GREEN}✓ Certificate deployed to korevault-prod namespace${NC}"
    else
      echo -e "${YELLOW}⚠ Failed to deploy certificate to korevault-prod namespace${NC}"
    fi
  fi
  
  echo ""
  echo -e "${GREEN}✓✓✓ Certificate deployment to ${ENVIRONMENT} completed ✓✓✓${NC}"
  echo ""
  
  return 0
}

echo -e "${BLUE}=========================================="
echo "STAGING CLUSTER DEPLOYMENT"
echo "==========================================${NC}"
echo ""

if deploy_to_cluster "korenet-staging" "akskoreneet-staging" "STAGING"; then
  echo -e "${GREEN}✓ Staging deployment successful${NC}"
  STAGING_SUCCESS=true
else
  echo -e "${RED}✗ Staging deployment failed${NC}"
  STAGING_SUCCESS=false
fi

echo ""
echo ""

echo -e "${BLUE}=========================================="
echo "PRODUCTION CLUSTER DEPLOYMENT"
echo "==========================================${NC}"
echo ""

if deploy_to_cluster "korenetprod" "akskoreneet" "PRODUCTION"; then
  echo -e "${GREEN}✓ Production deployment successful${NC}"
  PRODUCTION_SUCCESS=true
else
  echo -e "${RED}✗ Production deployment failed${NC}"
  PRODUCTION_SUCCESS=false
fi

echo ""
echo ""

echo -e "${BLUE}=========================================="
echo "DEPLOYMENT SUMMARY"
echo "==========================================${NC}"
echo ""

if [ "$STAGING_SUCCESS" = true ]; then
  echo -e "${GREEN}✓ Staging Cluster: SUCCESS${NC}"
else
  echo -e "${RED}✗ Staging Cluster: FAILED${NC}"
fi

if [ "$PRODUCTION_SUCCESS" = true ]; then
  echo -e "${GREEN}✓ Production Cluster: SUCCESS${NC}"
else
  echo -e "${RED}✗ Production Cluster: FAILED${NC}"
fi

echo ""

if [ "$STAGING_SUCCESS" = true ] && [ "$PRODUCTION_SUCCESS" = true ]; then
  echo -e "${GREEN}✓✓✓ ALL DEPLOYMENTS SUCCESSFUL ✓✓✓${NC}"
  echo ""
  echo "Certificate deployed to:"
  echo "  - Staging: korenet-staging/akskoreneet-staging"
  echo "  - Production: korenetprod/akskoreneet"
  echo ""
  echo "Available in namespaces:"
  echo "  - default"
  echo "  - korenet (if exists)"
  echo "  - korevault-prod (if exists)"
  echo ""
  echo "Secret name: $SECRET_NAME"
  echo "Certificate file: korenet-superadmin.pfx"
  exit 0
else
  echo -e "${RED}✗✗✗ SOME DEPLOYMENTS FAILED ✗✗✗${NC}"
  exit 1
fi
