#!/bin/bash
set -e

RESOURCE_GROUP="${1:-korenetprod}"
LOGIC_APP_NAME="${2:-swift-treasury-dispatch}"
SWIFT_API_ENDPOINT="${3}"
SWIFT_API_TOKEN="${4}"
LOCATION="australiaeast"
STORAGE_ACCOUNT="koreconfigsa"

echo "Deploying Logic App: $LOGIC_APP_NAME to Resource Group: $RESOURCE_GROUP"

if ! az storage account show --name "$STORAGE_ACCOUNT" --resource-group "$RESOURCE_GROUP" &>/dev/null; then
  echo "Creating storage account: $STORAGE_ACCOUNT"
  az storage account create \
    --name "$STORAGE_ACCOUNT" \
    --resource-group "$RESOURCE_GROUP" \
    --location "$LOCATION" \
    --sku Standard_LRS
fi

PLAN_NAME="${LOGIC_APP_NAME}-plan"
if ! az appservice plan show --name "$PLAN_NAME" --resource-group "$RESOURCE_GROUP" &>/dev/null; then
  echo "Creating App Service Plan: $PLAN_NAME"
  az appservice plan create \
    --name "$PLAN_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --location "$LOCATION" \
    --sku WS1 \
    --is-linux
fi

echo "Creating Logic App: $LOGIC_APP_NAME"
az logicapp create \
  --resource-group "$RESOURCE_GROUP" \
  --name "$LOGIC_APP_NAME" \
  --storage-account "$STORAGE_ACCOUNT" \
  --plan "$PLAN_NAME"

echo "Deploying workflow definition..."
az logicapp deployment source config-zip \
  --resource-group "$RESOURCE_GROUP" \
  --name "$LOGIC_APP_NAME" \
  --src swift-treasury-dispatch-workflow.json

echo "Configuring app settings..."
az logicapp config appsettings set \
  --resource-group "$RESOURCE_GROUP" \
  --name "$LOGIC_APP_NAME" \
  --settings \
    "SWIFT_API_ENDPOINT=$SWIFT_API_ENDPOINT" \
    "SWIFT_API_TOKEN=$SWIFT_API_TOKEN" \
    "KORENET_CALLBACK_URL=https://api.korenet.cloud/api/settlement/callback/logicapps"

TRIGGER_URL=$(az logicapp show \
  --resource-group "$RESOURCE_GROUP" \
  --name "$LOGIC_APP_NAME" \
  --query "defaultHostName" -o tsv)

if [ -n "$TRIGGER_URL" ]; then
  TRIGGER_URL="https://${TRIGGER_URL}/api/swift-treasury-dispatch/triggers/manual/invoke"
fi

echo ""
echo "✓ Logic App deployed successfully!"
echo "Trigger URL: $TRIGGER_URL"
echo ""
echo "Add this URL to your Helm values as:"
echo "  LOGICAPP_SWIFT_DISPATCH_URL: \"$TRIGGER_URL\""
