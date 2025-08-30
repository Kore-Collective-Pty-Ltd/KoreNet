AKS rollout (KoreNet production)

Synopsis
- Script: aks-rollout.sh
- Purpose: Deploy KoreNet umbrella to existing AKS cluster using Azure SP auth and Key Vault TLS (no ACME/DNS changes).

Pre-reqs
- az, kubectl, helm, openssl installed
- jq installed if supplying service principal via JSON env var
- Access to AKS: korenetprod / akskoreneet
- TLS_PFX_PASSWORD set for Key Vault PFX extraction
- Images built and pushed to korenetsacr.azurecr.io

Auth options
1) Environment variables
   export AZURE_CLIENT_ID="..."
   export AZURE_CLIENT_SECRET="..."
   export AZURE_TENANT_ID="..."
   export AZURE_SUBSCRIPTION_ID="..."

2) Single JSON env var
   export AZURE_SERVICE_PRINCIPAL_JSON='{
     "clientId": "...",
     "clientSecret": "...",
     "subscriptionId": "...",
     "tenantId": "..."
   }'

Required runtime vars
- export TLS_PFX_PASSWORD="<pfx-password>"  # can be empty "" for passwordless PFX

Run
- bash aks-rollout.sh

What it does
- az login --service-principal and sets subscription
- Gets AKS credentials for akskoreneet in korenetprod
- Ensures namespace korenet
- Ensures ingress-nginx is installed (does not change DNS)
- Imports TLS from Key Vault (koreconfigsa) into secrets:
  - korenet-api-tls (wildcardcloudcert)
  - paylockx-monitor-tls (wildcardvipcert)
- helm dependency update + helm upgrade --install korenet-enterprise using:
  - ./Infrastructure/helm/korenet-umbrella
  - ./Infrastructure/helm/korenet-umbrella/values.yaml
  - ./Infrastructure/helm/prod-values-akskoreneet.yaml

Notes
- No Let’s Encrypt/ACME or Azure DNS operations are performed.
- DNS is managed via GoDaddy; A records should point to the ingress controller IP.
- Critical services expected: command.korenet.cloud, koretreasury.korenet.cloud, watchdog.korenet.cloud, doctor.korenet.cloud.
