#!/bin/bash

set -e

if [ -z "$Azure_Service_Principal" ]; then
    echo "❌ Azure_Service_Principal environment variable not set"
    exit 1
fi

echo "$Azure_Service_Principal" > /tmp/azure_creds.json

python3 << 'PYTHON_EXTRACT'
import json
import os

with open('/tmp/azure_creds.json', 'r') as f:
    creds = json.load(f)

print(f"export AZURE_CLIENT_ID='{creds.get('clientId', '')}'")
print(f"export AZURE_CLIENT_SECRET='{creds.get('clientSecret', '')}'")
print(f"export AZURE_TENANT_ID='{creds.get('tenantId', '')}'")
print(f"export AZURE_SUBSCRIPTION_ID='{creds.get('subscriptionId', '')}'")
PYTHON_EXTRACT

eval $(python3 << 'PYTHON_EXTRACT'
import json
import os

with open('/tmp/azure_creds.json', 'r') as f:
    creds = json.load(f)

print(f"export AZURE_CLIENT_ID='{creds.get('clientId', '')}'")
print(f"export AZURE_CLIENT_SECRET='{creds.get('clientSecret', '')}'")
print(f"export AZURE_TENANT_ID='{creds.get('tenantId', '')}'")
print(f"export AZURE_SUBSCRIPTION_ID='{creds.get('subscriptionId', '')}'")
PYTHON_EXTRACT
)

rm -f /tmp/azure_creds.json

echo "✅ Azure environment variables configured"
echo "Client ID: ${AZURE_CLIENT_ID:0:20}..."
echo "Tenant ID: ${AZURE_TENANT_ID:0:20}..."
echo ""

if [ -z "$KORENET_PROD_TOKEN" ] && [ -n "$UNIVERSAL_SETTLEMENT_TOKEN" ]; then
    export KORENET_PROD_TOKEN="$UNIVERSAL_SETTLEMENT_TOKEN"
    echo "✅ Using UNIVERSAL_SETTLEMENT_TOKEN as KORENET_PROD_TOKEN"
fi

echo "🚀 Starting payment execution..."
echo ""

python3 execute_6_payments_lick_authenticated.py
