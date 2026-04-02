#!/usr/bin/env bash
# deploy-logic-apps.sh — Deploy all KoreNet Logic Apps via Bicep
# Usage: ./deploy-logic-apps.sh [--resource-group <rg>] [--location <loc>] [--api-base-url <url>]
# Secrets are resolved from Azure Key Vault (koreconfigsa) at deploy time.
set -euo pipefail
IFS=$'\n\t'

# ── Defaults ────────────────────────────────────────────────────────────────
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"
LOCATION="${LOCATION:-southafricanorth}"
API_BASE_URL="${API_BASE_URL:-https://api.korenet.cloud}"
KEYVAULT_NAME="${KEYVAULT_NAME:-koreconfigsa}"
BICEP_DIR="$(cd "$(dirname "$0")/../bicep/logic-apps" && pwd)"
DEPLOY_NAME="korenet-logic-apps-$(date -u +%Y%m%dT%H%M%S)"

# ── Argument parsing ─────────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
  case "$1" in
    --resource-group) RESOURCE_GROUP="$2"; shift 2 ;;
    --location)       LOCATION="$2";       shift 2 ;;
    --api-base-url)   API_BASE_URL="$2";   shift 2 ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

echo "============================================================"
echo "  KoreNet Logic Apps Deployment"
echo "  Resource Group : $RESOURCE_GROUP"
echo "  Location       : $LOCATION"
echo "  API Base URL   : $API_BASE_URL"
echo "  Bicep Dir      : $BICEP_DIR"
echo "  Deployment     : $DEPLOY_NAME"
echo "============================================================"

# ── Verify az login ──────────────────────────────────────────────────────────
if ! az account show &>/dev/null; then
  echo "ERROR: Not logged in to Azure. Run 'az login' first."
  exit 1
fi

# ── Resolve secrets from Key Vault ───────────────────────────────────────────
echo "Fetching secrets from Key Vault: $KEYVAULT_NAME"

fetch_secret() {
  local name="$1"
  az keyvault secret show --vault-name "$KEYVAULT_NAME" --name "$name" --query value -o tsv 2>/dev/null || echo ""
}

SERVICE_BUS_CONN=$(fetch_secret "ServiceBus--ConnectionString")
TEAMS_WEBHOOK=$(fetch_secret "TeamsWebhookUrl")
SWIFT_API_TOKEN=$(fetch_secret "SwiftApiToken")
KORENET_CALLBACK_TOKEN=$(fetch_secret "KorenetCallbackToken")

if [[ -z "$SERVICE_BUS_CONN" ]]; then
  echo "WARNING: ServiceBus--ConnectionString not found in Key Vault — Service Bus triggers may not connect"
fi
if [[ -z "$TEAMS_WEBHOOK" ]]; then
  echo "WARNING: TeamsWebhookUrl not found in Key Vault — Teams notifications will be skipped"
fi
if [[ -z "$SWIFT_API_TOKEN" ]]; then
  echo "WARNING: SwiftApiToken not found in Key Vault — SWIFT dispatch will not authenticate"
fi

# ── Ensure resource group exists ─────────────────────────────────────────────
if ! az group show --name "$RESOURCE_GROUP" &>/dev/null; then
  echo "Creating resource group: $RESOURCE_GROUP in $LOCATION"
  az group create --name "$RESOURCE_GROUP" --location "$LOCATION"
fi

# ── Ensure managed identity exists ───────────────────────────────────────────
IDENTITY_NAME="korenet-la-identity"
if ! az identity show --name "$IDENTITY_NAME" --resource-group "$RESOURCE_GROUP" &>/dev/null; then
  echo "Creating user-assigned managed identity: $IDENTITY_NAME"
  az identity create --name "$IDENTITY_NAME" --resource-group "$RESOURCE_GROUP" --location "$LOCATION"
fi
echo "Managed identity '$IDENTITY_NAME' confirmed."

# ── Deploy all Logic Apps ─────────────────────────────────────────────────────
echo ""
echo "Deploying all Logic Apps via: $BICEP_DIR/deploy-all-logic-apps.bicep"

az deployment group create \
  --name "$DEPLOY_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --template-file "$BICEP_DIR/deploy-all-logic-apps.bicep" \
  --parameters \
    location="$LOCATION" \
    apiBaseUrl="$API_BASE_URL" \
    serviceBusConnectionString="$SERVICE_BUS_CONN" \
    teamsWebhookUrl="$TEAMS_WEBHOOK" \
    swiftApiToken="$SWIFT_API_TOKEN" \
    korenetCallbackToken="$KORENET_CALLBACK_TOKEN" \
  --output table

echo ""
echo "============================================================"
echo "  Logic Apps deployment complete: $DEPLOY_NAME"
echo "============================================================"

# ── Print deployed Logic App names and states ─────────────────────────────────
echo ""
echo "Deployed Logic Apps:"
az logic workflow list \
  --resource-group "$RESOURCE_GROUP" \
  --query "[?contains(name, 'korenet') || contains(name, 'la-sa')].{Name:name, State:state, Location:location}" \
  --output table
