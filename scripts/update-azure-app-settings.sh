#!/bin/bash

echo "Starting combined app settings & connection strings update via Azure CLI"

RESOURCE_GROUP="korenet-prod"
WEBAPP_NAME="korenetapi-prod"
RABBITMQ_SECRET_URI="https://koreconfigsa.vault.azure.net/secrets/RabbitMQ-ConnectionString"

echo "Fetching existing app settings & connection strings"
EXISTING_APP_SETTINGS=$(az webapp config appsettings list --resource-group $RESOURCE_GROUP --name $WEBAPP_NAME --output json)
EXISTING_CONN_STRINGS=$(az webapp config connection-string list --resource-group $RESOURCE_GROUP --name $WEBAPP_NAME --output json)

APP_SETTINGS_FILE=$(mktemp)
CONN_STRINGS_FILE=$(mktemp)
echo "$EXISTING_APP_SETTINGS" | jq '.' > "$APP_SETTINGS_FILE"
echo "$EXISTING_CONN_STRINGS" | jq '.' > "$CONN_STRINGS_FILE"

echo "Adding/updating RabbitMQ connection string"
jq --arg secret "@Microsoft.KeyVault(SecretUri=$RABBITMQ_SECRET_URI)" \
   '.RabbitMQ = { "value": $secret, "type": "Custom" }' \
   "$CONN_STRINGS_FILE" > "${CONN_STRINGS_FILE}_updated"

echo "Updating App Settings if needed"
jq '. + { "DOTNET_RUNNING_IN_CONTAINER": "true", "WEBSITES_PORT": "80" }' \
   "$APP_SETTINGS_FILE" > "${APP_SETTINGS_FILE}_updated"

echo "Applying updated App Settings"
az webapp config appsettings set \
  --resource-group $RESOURCE_GROUP \
  --name $WEBAPP_NAME \
  --settings @"${APP_SETTINGS_FILE}_updated" \
  --debug

echo "Applying updated Connection Strings"
az webapp config connection-string set \
  --resource-group $RESOURCE_GROUP \
  --name $WEBAPP_NAME \
  --settings @"${CONN_STRINGS_FILE}_updated" \
  --debug

rm -f "$APP_SETTINGS_FILE" "${APP_SETTINGS_FILE}_updated" "$CONN_STRINGS_FILE" "${CONN_STRINGS_FILE}_updated"

echo "Completed safely updating both App Settings and RabbitMQ Connection String"
