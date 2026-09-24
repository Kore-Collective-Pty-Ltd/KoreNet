#!/usr/bin/env bash
# =============================================================================
# KoreNet-Deploy identity — OIDC federated credentials (NO CLIENT SECRETS)
# -----------------------------------------------------------------------------
# Doctrine: OIDC federation only. No client secret is ever created, stored, or
# echoed. Every mutating step is commented out — uncomment to run after review.
#
# Verified values used in the FIC JSON files (this directory):
#   tenantId      : c44685be-fd01-4433-a3b6-c46d3e11b82c
#   GitHub repo   : Kore-Collective-Pty-Ltd/KoreNet
#   AKS OIDC iss. : https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/
#   K8s SA        : korenet-deploy (namespaces: default, korenet, korenetprod, satellite-network, universal-core, validators)
# =============================================================================
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TENANT_ID="c44685be-fd01-4433-a3b6-c46d3e11b82c"
APP_NAME="KoreNet-Deploy"

echo "== Resolve (or create) the KoreNet-Deploy app registration =="
# APP_ID=$(az ad app list --display-name "$APP_NAME" --query "[0].appId" -o tsv)
# if [ -z "$APP_ID" ]; then
#   APP_ID=$(az ad app create --display-name "$APP_NAME" --query appId -o tsv)
#   az ad sp create --id "$APP_ID" >/dev/null     # service principal, NO secret/password
# fi
# echo "APP_ID=$APP_ID"

echo "== Attach OIDC federated credentials (no secrets) =="
# GitHub Actions — main branch:
# az ad app federated-credential create --id "$APP_ID" --parameters @"$HERE/fic-github-main.json"
# GitHub Actions — 'production' environment (recommended; gated by env protection):
# az ad app federated-credential create --id "$APP_ID" --parameters @"$HERE/fic-github-environment-production.json"
# GitHub Actions — 'benjii-controlplane-production' environment (Benjii control-plane gated deploy):
# az ad app federated-credential create --id "$APP_ID" --parameters @"$HERE/fic-github-environment-benjii-controlplane-production.json"
# AKS Workload Identity — korenet-deploy SA (korenetprod):
# az ad app federated-credential create --id "$APP_ID" --parameters @"$HERE/fic-aks-sa-korenetprod.json"
# AKS Workload Identity — korenet-deploy SA (default):
# az ad app federated-credential create --id "$APP_ID" --parameters @"$HERE/fic-aks-sa-default.json"

echo "== Least-privilege role assignments (scope to exactly what deploy needs) =="
# ACR_ID=$(az acr show --name korenetsacr --query id -o tsv)
# az role assignment create --assignee "$APP_ID" --role "AcrPush"               --scope "$ACR_ID"
# AKS_ID=$(az aks show -g korenetprod -n akskoreneet --query id -o tsv)
# az role assignment create --assignee "$APP_ID" --role "Azure Kubernetes Service Cluster User Role" --scope "$AKS_ID"
# Key Vault (only if the deploy identity must read deploy-time secrets):
# VAULT_ID=$(az keyvault show --name koreconfigsa --query id -o tsv)
# az role assignment create --assignee "$APP_ID" --role "Key Vault Secrets User" --scope "$VAULT_ID"

echo "== For AKS Workload Identity: annotate the korenet-deploy ServiceAccount =="
echo "   (run once APP_ID is known; binds the SA to the federated app)"
# kubectl annotate sa korenet-deploy -n korenetprod azure.workload.identity/client-id="$APP_ID" --overwrite
# kubectl annotate sa korenet-deploy -n default     azure.workload.identity/client-id="$APP_ID" --overwrite

echo "== For GitHub Actions: store NON-SECRET ids as repo variables (vars.*), never secrets =="
echo "   AZURE_CLIENT_ID=<APP_ID>   AZURE_TENANT_ID=$TENANT_ID   AZURE_SUBSCRIPTION_ID=<sub-id>"
echo "   Workflow auth uses azure/login@v2 with these vars + permissions: id-token: write."

echo "Done (read-only). No client secret was created, stored, or printed."
