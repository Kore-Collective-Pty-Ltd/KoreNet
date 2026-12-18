# KoreNet AKS Production Helm Guide

This repository deploys KoreNet Enterprise to AKS using ingress-nginx and Azure Key Vault wildcard TLS certificates.

Core requirements
- AKS: Resource group korenetprod, cluster akskoreneet
- Ingress: ingress-nginx controller with LoadBalancer public IP 4.236.240.87
- Azure Key Vault: koreconfigsa with certificates
  - wildcardcloudcert for *.korenet.cloud
  - wildcardvipcert for *.korenet.vip
- Kubernetes namespace: korenet

TLS and certificates
- Production uses Key Vault wildcard certs only. ACME/Let’s Encrypt is not used in prod.
- TLS secrets created in the cluster:
  - korenet-api-tls for *.korenet.cloud
  - paylockx-monitor-tls for *.korenet.vip
- Create/update secrets from Key Vault:
  Infrastructure/helm/scripts/create-tls-secrets-from-keyvault.sh koreconfigsa wildcardcloudcert wildcardvipcert "$TLS_PFX_PASSWORD" korenet korenet-api-tls paylockx-monitor-tls

Ingress
- All public ingresses use class nginx.
- Stripe Webhook, KoreVault, KoreLedger, KoreNow, Treasury, API, etc. bind to korenet-api-tls.
- PayLockX Monitor binds to paylockx-monitor-tls.
- Optional sahara ingress is gated behind values.saharaIngress.enabled (default false) and is not used in prod by default.

DNS
- Point required korenet.cloud subdomains A records to 4.236.240.87 (ingress LB).
- Do not change nameservers unless there is explicit evidence they are wrong.

Required environment variables (production)
- DATABASE_CONNECTION_STRING
- JWT_SECRET_KEY
- ENCRYPTION_KEY
- PAYLOCKX_API_KEY (plx_live_sk_…)
- RABBITMQ_PASSWORD
- Optional: CONTROLCENTER_AUTH_TOKEN
- JWT shape for Azure identity integrations:
  {"JWT": {"SecretKey": "...", "Issuer": "korenet.cloud", "Audience": "korenet.api"}}

Deploy steps (CI-friendly)
1) Authenticate to Azure and get AKS credentials:
   az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
2) Ensure ingress-nginx exists and has a public IP:
   kubectl -n ingress-nginx get svc ingress-nginx-controller
3) Create TLS secrets from Key Vault:
   Infrastructure/helm/scripts/create-tls-secrets-from-keyvault.sh koreconfigsa wildcardcloudcert wildcardvipcert "$TLS_PFX_PASSWORD" korenet korenet-api-tls paylockx-monitor-tls
4) Deploy umbrella chart:
   Infrastructure/helm/run-prod-deploy.sh
5) Verify:
   kubectl get pods,svc,ingress -n korenet
   kubectl -n ingress-nginx get svc ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].ip}'
   kubectl -n korenet get secret korenet-api-tls
   az keyvault certificate show --vault-name koreconfigsa --name wildcardcloudcert
   az keyvault certificate show --vault-name koreconfigsa --name wildcardvipcert

Scaling and resources
- If pods are Pending or upgrades time out, scale nodepool:
  az aks scale --resource-group korenetprod --name akskoreneet --node-count 10 --nodepool-name nodepool1
- Bitcoin Core node (mainnet) requires ~16TB Premium SSD PVC (configured via prod values as 16384Gi).

Security
- Prefer application-level rate limiting and signature verification for webhooks (no ingress IP allowlists required for Stripe).
- Do not commit secrets to the repo. Provide sensitive values via environment variables or Key Vault.

Troubleshooting
- Ensure ingress class is nginx on all public ingresses.
- Verify TLS secrets exist before applying the chart.
- Confirm DNS A records resolve to 4.236.240.87.
- Avoid any nameserver changes unless verified necessary.
