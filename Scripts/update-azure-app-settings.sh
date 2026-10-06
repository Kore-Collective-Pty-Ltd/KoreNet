#!/bin/bash

echo "Starting combined app settings & connection strings update via Azure CLI"

RESOURCE_GROUP="korenet-prod"
WEBAPP_NAME="korenetapi-prod"

echo "Fetching existing app settings & connection strings"
EXISTING_APP_SETTINGS=$(az webapp config appsettings list --resource-group $RESOURCE_GROUP --name $WEBAPP_NAME --output json)
EXISTING_CONN_STRINGS=$(az webapp config connection-string list --resource-group $RESOURCE_GROUP --name $WEBAPP_NAME --output json)

echo "Converting app settings array to object format"
APP_SETTINGS_OBJECT=$(echo "$EXISTING_APP_SETTINGS" | jq 'reduce .[] as $item ({}; .[$item.name] = $item.value)')

echo "Updating App Settings"
UPDATED_APP_SETTINGS=$(echo "$APP_SETTINGS_OBJECT" | jq '. + { "DOTNET_RUNNING_IN_CONTAINER": "true", "WEBSITES_PORT": "80" }')

echo "Converting to Azure CLI format"
APP_SETTINGS_ARGS=$(echo "$UPDATED_APP_SETTINGS" | jq -r 'to_entries | map("\(.key)=\(.value)") | .[]')

echo "Applying updated App Settings"
while IFS= read -r setting; do
  SETTINGS_ARRAY+=("$setting")
done <<< "$APP_SETTINGS_ARGS"

az webapp config appsettings set \
  --resource-group $RESOURCE_GROUP \
  --name $WEBAPP_NAME \
  --settings "${SETTINGS_ARRAY[@]}"

echo "Completed safely updating App Settings"
