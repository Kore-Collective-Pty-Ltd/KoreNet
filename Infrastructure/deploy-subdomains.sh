#!/bin/bash
set -e

echo "Deploying KoreNet subdomains..."
az account set --subscription "5ebb02ce-71f3-409b-91d3-e33bd7352b03"

echo "Deploying payment services..."
az deployment group create \
  --resource-group KoreNet-RG \
  --template-file bicep/payment-services.bicep \
  --parameters domainName=pay.korenet.cloud \
  --parameters appServicePlan=korenet-payment-plan \
  --parameters location=australiaeast

echo "Deploying banking services..."
az deployment group create \
  --resource-group KoreNet-RG \
  --template-file bicep/banking-services.bicep \
  --parameters domainName=bank.korenet.cloud \
  --parameters appServicePlan=korenet-banking-plan \
  --parameters location=australiaeast

echo "Deploying connection services..."
az deployment group create \
  --resource-group KoreNet-RG \
  --template-file bicep/connection-services.bicep \
  --parameters domainName=connect.korenet.cloud \
  --parameters appServicePlan=korenet-connection-plan \
  --parameters location=australiaeast

echo "Deploying rails services..."
az deployment group create \
  --resource-group KoreNet-RG \
  --template-file bicep/rails-services.bicep \
  --parameters domainName=rails.korenet.cloud \
  --parameters appServicePlan=korenet-rails-plan \
  --parameters location=australiaeast

echo "Deploying wealth management services..."
az deployment group create \
  --resource-group KoreNet-RG \
  --template-file bicep/wealth-services.bicep \
  --parameters domainName=wealth.korenet.cloud \
  --parameters appServicePlan=korenet-wealth-plan \
  --parameters location=australiaeast

echo "All KoreNet subdomains deployed successfully"
