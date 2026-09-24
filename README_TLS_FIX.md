Azure TLS and ingress guidance

Policy
- api.korenet.cloud and hooks.* are not served by AKS. Do not bind these hosts to Kubernetes ingress.
- DNS is managed at GoDaddy. Do not create Azure DNS zones for korenet.cloud or korenet.vip.

Prereqs
- Azure service principal JSON in env Azure_Service_Principal
- AKS: korenetprod/akskoreneet
- cert-manager with ClusterIssuer letsencrypt-prod available for other subdomains

For other subdomains (not api or hooks)
1) Bind TLS and cert on ingress
   export KORENET_API_HOST=subdomain.korenet.cloud
   export KORENET_API_NAMESPACE=korenet
   export CERT_ISSUER_KIND=ClusterIssuer
   export CERT_ISSUER_NAME=letsencrypt-prod
   export KORENET_API_TLS_SECRET=subdomain-tls
   export Azure_Service_Principal='{"clientId":"","clientSecret":"","tenantId":"","subscriptionId":""}'
   bash scripts/fix_api_tls.sh

2) Verify TLS and endpoints
   bash scripts/verify_api_tls.sh

3) Health script
   chmod +x scripts/check_api_access.sh
   KORENET_API_BASE="https://subdomain.korenet.cloud" KORENET_VERIFY_TLS=1 scripts/check_api_access.sh

To unbind api.korenet.cloud from AKS
- Use scripts/unbind_api_from_aks.sh to remove Certificate and clear TLS from ingress korenet/korenet-api.
