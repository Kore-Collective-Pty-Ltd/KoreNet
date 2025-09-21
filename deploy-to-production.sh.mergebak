#!/bin/bash


set -e

echo "🚀 Starting KoreNet Production Deployment to api.korenet.cloud"

echo "📋 Checking prerequisites..."
if ! command -v az &> /dev/null; then
    echo "❌ Azure CLI not found. Please install Azure CLI first."
    exit 1
fi

if ! command -v dotnet &> /dev/null; then
    echo "❌ .NET CLI not found. Please install .NET 9.0 SDK first."
    echo "❌ .NET CLI not found. Please install .NET 8.0 SDK first."
    exit 1
fi

echo "🔐 Checking Azure authentication..."
if ! az account show &> /dev/null; then
    echo "⚠️  Not authenticated with Azure. Please run 'az login' first."
    echo "   You can also use service principal authentication:"
    echo "   az login --service-principal -u <app-id> -p <password> --tenant <tenant-id>"
    exit 1
fi

RESOURCE_GROUP="korenet"
RESOURCE_GROUP="KoreNet-RG"
LOCATION="East US"
APP_SERVICE_PLAN="KoreNet-ASP"
APP_SERVICE_NAME="WebhooksAPI"

echo "📦 Building KoreNet API for production..."
dotnet publish KoreNet.API/KoreNet.API.csproj -c Release -o ./publish

echo "🏗️  Creating Azure resources..."

az group create --name $RESOURCE_GROUP --location "$LOCATION" --output table

echo "🚀 Deploying infrastructure with Bicep..."
az deployment group create \
    --resource-group $RESOURCE_GROUP \
    --template-file Infrastructure/bicep/app-service.bicep \
    --parameters location="$LOCATION" \
                appServicePlanName="$APP_SERVICE_PLAN" \
                appServiceName="$APP_SERVICE_NAME" \
    --output table

echo "📦 Creating deployment package..."
cd publish
zip -r ../korenet-api.zip .
cd ..

echo "🚀 Deploying KoreNet API to Azure App Service..."
az webapp deployment source config-zip \
    --resource-group $RESOURCE_GROUP \
    --name $APP_SERVICE_NAME \
    --src korenet-api.zip

echo "🌐 Configuring custom domains..."
az webapp config hostname add \
    --resource-group $RESOURCE_GROUP \
    --webapp-name $APP_SERVICE_NAME \
    --hostname api.korenet.cloud

echo "🔒 Enabling SSL certificates..."
az webapp config ssl bind \
    --resource-group $RESOURCE_GROUP \
    --name $APP_SERVICE_NAME \
    --certificate-thumbprint auto \
    --ssl-type SNI

echo "🔄 Restarting application..."
az webapp restart --resource-group $RESOURCE_GROUP --name $APP_SERVICE_NAME

echo "🧪 Testing deployment..."
sleep 30
HEALTH_URL="https://api.korenet.cloud/health"
if curl -f -s "$HEALTH_URL" > /dev/null; then
    echo "✅ Deployment successful! API is healthy at $HEALTH_URL"
else
    echo "⚠️  Deployment completed but health check failed. Please verify manually."
fi

echo "📊 Audit reports are available at:"
echo "   - Sasfin Bank: https://api.korenet.cloud/api/vault/verify-sasfin-ledger"
echo "   - Standard Bank: https://api.korenet.cloud/api/vault/verify-standard-bank-ledger"
echo ""
echo "🎉 KoreNet production deployment completed!"
echo "   API URL: https://api.korenet.cloud"
echo "   Health Check: https://api.korenet.cloud/health"
echo "   Swagger UI: https://api.korenet.cloud/swagger"
