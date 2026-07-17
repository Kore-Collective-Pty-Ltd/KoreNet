#!/bin/bash


set -e

ENVIRONMENT=${1:-prod}
RESOURCE_GROUP="korenetprod"
LOCATION="South Africa North"
DEPLOYMENT_NAME="stripehook-${ENVIRONMENT}-$(date +%Y%m%d-%H%M%S)"

echo "🚀 Deploying Stripe Webhook infrastructure for environment: $ENVIRONMENT"

if ! az account show &> /dev/null; then
    echo "❌ Please login to Azure CLI first: az login"
    exit 1
fi

if ! az group show --name "$RESOURCE_GROUP" &> /dev/null; then
    echo "❌ Resource group $RESOURCE_GROUP does not exist"
    exit 1
fi

echo "🔐 Please provide Stripe configuration:"
read -s -p "Stripe Webhook Secret: " STRIPE_WEBHOOK_SECRET
echo
read -s -p "Stripe Secret Key: " STRIPE_SECRET_KEY
echo

if [[ -z "$STRIPE_WEBHOOK_SECRET" || -z "$STRIPE_SECRET_KEY" ]]; then
    echo "❌ Stripe secrets are required"
    exit 1
fi

echo "📦 Deploying Bicep template..."
az deployment group create \
    --resource-group "$RESOURCE_GROUP" \
    --name "$DEPLOYMENT_NAME" \
    --template-file "stripehook-bicep/main.bicep" \
    --parameters \
        environment="$ENVIRONMENT" \
        location="$LOCATION" \
        stripeWebhookSecret="$STRIPE_WEBHOOK_SECRET" \
        stripeSecretKey="$STRIPE_SECRET_KEY" \
    --verbose

echo "📋 Getting deployment outputs..."
OUTPUTS=$(az deployment group show \
    --resource-group "$RESOURCE_GROUP" \
    --name "$DEPLOYMENT_NAME" \
    --query properties.outputs \
    --output json)

APP_INSIGHTS_KEY=$(echo "$OUTPUTS" | jq -r '.appInsightsInstrumentationKey.value')
APP_INSIGHTS_CONNECTION=$(echo "$OUTPUTS" | jq -r '.appInsightsConnectionString.value')
LOG_ANALYTICS_ID=$(echo "$OUTPUTS" | jq -r '.logAnalyticsWorkspaceId.value')

echo "✅ Deployment completed successfully!"
echo "📊 Application Insights Key: $APP_INSIGHTS_KEY"
echo "🔗 Connection String: $APP_INSIGHTS_CONNECTION"
echo "📝 Log Analytics ID: $LOG_ANALYTICS_ID"

echo "🔧 Updating Kubernetes secrets..."
kubectl create secret generic stripehook-secrets \
    --from-literal=stripehook-secret="$STRIPE_WEBHOOK_SECRET" \
    --from-literal=stripe-secret-key="$STRIPE_SECRET_KEY" \
    --from-literal=app-insights-key="$APP_INSIGHTS_KEY" \
    --from-literal=app-insights-connection="$APP_INSIGHTS_CONNECTION" \
    --dry-run=client -o yaml | kubectl apply -f -

echo "🎉 Stripe webhook infrastructure deployment completed!"
echo "🔗 Next steps:"
echo "   1. Deploy the Helm chart: helm upgrade --install korenet-umbrella Infrastructure/helm/korenet-umbrella/"
echo "   2. Verify ingress: kubectl get ingress"
echo "   3. Test webhook endpoint: curl https://stripe.korenet.cloud/api/v1/webhooks/stripe-payment-webhook/test"
