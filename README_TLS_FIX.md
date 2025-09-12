Azure AKS TLS fix for api.korenet.cloud

Prereqs
- Azure service principal JSON in env Azure_Service_Principal
- AKS: korenetprod/akskoreneet
- cert-manager with AKV issuer available

Steps
1) Fix TLS and bind wildcard cert
   env KORENET_API_HOST=api.korenet.cloud \
   KORENET_API_NAMESPACE=default \
   CERT_ISSUER_KIND=ClusterIssuer \
   CERT_ISSUER_NAME=akv-issuer \
   KORENET_API_TLS_SECRET=korenet-api-tls \
   Azure_Service_Principal='{"clientId":"","clientSecret":"","tenantId":"","subscriptionId":""}' \
   bash scripts/fix_api_tls.sh

2) Verify TLS and endpoints
   bash scripts/verify_api_tls.sh

3) Health script
   chmod +x scripts/check_api_access.sh
   scripts/check_api_access.sh
