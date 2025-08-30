# KoreNet Production Deployment Package

This package contains scripts and configuration to deploy KoreNet to AKS using korenetsacr Azure Container Registry.

Prerequisites
- Azure CLI logged in with a service principal that has access to the subscription
- kubectl and Helm installed
- AKS cluster: name "akskoreneet" in resource group "korenetprod"
- Azure Key Vault certificates:
  - wildcardcloudcert for *.korenet.cloud
  - wildcardvipcert for *.korenet.vip
- GitHub Actions repository secrets:
  - AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_SUBSCRIPTION_ID, AZURE_CLIENT_SECRET
- Slack webhook URL configured in environment variable SLACK_WEBHOOK_URL:
  - https://hooks.slack.com/triggers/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

Image Tags
- Use 4.5.2 for KoreNet API and all modules’ images.

Deployment Order
1) fabric
2) korenet
3) PostgreSQL
4) vault ID
5) pulse
6) values
7) blockchains (last)

Usage
- Ensure kubectl context points to akskoreneet:
  az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
- Deploy:
  chmod +x deploy_korenet.sh
  ./deploy_korenet.sh ./config/values.yaml

Pairing
- After core deployment, pair Capitec master vault:
  python3 pair_capitec_master_vault.py

Notes
- For module-by-module deployments, prefer kubectl apply over Helm install for production granularity.
- Ensure all services use production endpoints (e.g., https://api.korenet.cloud) and no mock/stub code paths remain enabled in production.
