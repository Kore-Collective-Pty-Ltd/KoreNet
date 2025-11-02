#!/bin/bash
set -e


RESOURCE_GROUP="${1:-KoreNet}"
LOGIC_APP_NAME="${2:-swift-treasury-dispatch}"
SWIFT_API_ENDPOINT="${3}"
SWIFT_API_TOKEN="${4}"
LOCATION="eastus2"

echo "Deploying Logic App: $LOGIC_APP_NAME to Resource Group: $RESOURCE_GROUP"

az logicapp create \
  --resource-group "$RESOURCE_GROUP" \
  --name "$LOGIC_APP_NAME" \
  --location "$LOCATION" \
  --definition @swift-treasury-dispatch-workflow.json

az logicapp update \
  --resource-group "$RESOURCE_GROUP" \
  --name "$LOGIC_APP_NAME" \
  --set "parameters.SWIFT_API_ENDPOINT.value=$SWIFT_API_ENDPOINT" \
  --set "parameters.SWIFT_API_TOKEN.value=$SWIFT_API_TOKEN" \
  --set "parameters.KORENET_CALLBACK_URL.value=https://api.korenet.cloud/api/settlement/callback/logicapps"

TRIGGER_URL=$(az logicapp show \
  --resource-group "$RESOURCE_GROUP" \
  --name "$LOGIC_APP_NAME" \
  --query "accessEndpoint" -o tsv)

echo ""
echo "✓ Logic App deployed successfully!"
echo "Trigger URL: $TRIGGER_URL"
echo ""
echo "Add this URL to your Helm values as:"
echo "  LOGICAPP_SWIFT_DISPATCH_URL: \"$TRIGGER_URL\""
