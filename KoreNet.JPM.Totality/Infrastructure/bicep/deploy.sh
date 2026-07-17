#!/bin/bash
# JPM Totality Infrastructure Deployment Script
# Version: 7.7.7
# Kore Collective Pty Ltd (2020/118214/07)

set -e

# Configuration
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
LOCATION="${LOCATION:-southafricanorth}"
ENVIRONMENT="${ENVIRONMENT:-production}"
TEMPLATE_FILE="main.bicep"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}JPM Totality Infrastructure Deployment${NC}"
echo -e "${GREEN}Version: 7.7.7${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# Check Azure CLI
if ! command -v az &> /dev/null; then
    echo -e "${RED}Error: Azure CLI is not installed${NC}"
    exit 1
fi

# Check login status
echo -e "${YELLOW}Checking Azure login status...${NC}"
if ! az account show &> /dev/null; then
    echo -e "${RED}Error: Not logged in to Azure. Please run 'az login'${NC}"
    exit 1
fi

SUBSCRIPTION=$(az account show --query name -o tsv)
echo -e "${GREEN}Logged in to subscription: ${SUBSCRIPTION}${NC}"
echo ""

# Validate template
echo -e "${YELLOW}Validating Bicep template...${NC}"
az deployment group validate \
    --resource-group "$RESOURCE_GROUP" \
    --template-file "$TEMPLATE_FILE" \
    --parameters environment="$ENVIRONMENT" \
    --parameters location="$LOCATION"

if [ $? -eq 0 ]; then
    echo -e "${GREEN}Template validation successful${NC}"
else
    echo -e "${RED}Template validation failed${NC}"
    exit 1
fi
echo ""

# Deploy infrastructure
echo -e "${YELLOW}Deploying infrastructure...${NC}"
DEPLOYMENT_NAME="jpm-totality-$(date +%Y%m%d%H%M%S)"

az deployment group create \
    --name "$DEPLOYMENT_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --template-file "$TEMPLATE_FILE" \
    --parameters environment="$ENVIRONMENT" \
    --parameters location="$LOCATION" \
    --verbose

if [ $? -eq 0 ]; then
    echo -e "${GREEN}Infrastructure deployment successful${NC}"
else
    echo -e "${RED}Infrastructure deployment failed${NC}"
    exit 1
fi
echo ""

# Get outputs
echo -e "${YELLOW}Retrieving deployment outputs...${NC}"
OUTPUTS=$(az deployment group show \
    --name "$DEPLOYMENT_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query properties.outputs)

echo -e "${GREEN}Deployment Outputs:${NC}"
echo "$OUTPUTS" | jq .
echo ""

# Store outputs in Key Vault
echo -e "${YELLOW}Storing outputs in Key Vault...${NC}"
KEY_VAULT_NAME="korenet-kv"

APP_INSIGHTS_KEY=$(echo "$OUTPUTS" | jq -r '.appInsightsInstrumentationKey.value')
APP_INSIGHTS_CONN=$(echo "$OUTPUTS" | jq -r '.appInsightsConnectionString.value')
REDIS_HOST=$(echo "$OUTPUTS" | jq -r '.redisHostName.value')
SERVICE_BUS_ENDPOINT=$(echo "$OUTPUTS" | jq -r '.serviceBusEndpoint.value')

az keyvault secret set --vault-name "$KEY_VAULT_NAME" --name "jpm-totality-appinsights-key" --value "$APP_INSIGHTS_KEY" > /dev/null
az keyvault secret set --vault-name "$KEY_VAULT_NAME" --name "jpm-totality-appinsights-conn" --value "$APP_INSIGHTS_CONN" > /dev/null
az keyvault secret set --vault-name "$KEY_VAULT_NAME" --name "jpm-totality-redis-host" --value "$REDIS_HOST" > /dev/null
az keyvault secret set --vault-name "$KEY_VAULT_NAME" --name "jpm-totality-servicebus-endpoint" --value "$SERVICE_BUS_ENDPOINT" > /dev/null

echo -e "${GREEN}Secrets stored in Key Vault${NC}"
echo ""

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Deployment Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "Deployment Name: ${DEPLOYMENT_NAME}"
echo -e "Resource Group: ${RESOURCE_GROUP}"
echo -e "Environment: ${ENVIRONMENT}"
echo ""
