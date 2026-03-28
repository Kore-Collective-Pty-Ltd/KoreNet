KoreNet AKS Deployment (Production)

Prereqs
- Azure Service Principal available via environment:
  - Azure_Service_Principal JSON or AZ_CLIENT_ID, AZ_CLIENT_SECRET, AZ_TENANT_ID, AZ_SUBSCRIPTION_ID
- Tools: az, kubectl, helm, docker
- AKS: Resource Group korenetprod, Cluster akskoreneet, Context akskoreneet
- Namespace: default
- Helm release: korenet
- ACR: korenetsacr.azurecr.io with images tagged 77777.7.7
- TLS secrets: wildcardcloudcert (*.korenet.cloud), korenetvip (*.korenet.vip)

Values override
- config/values.production.yaml pins image tag 77777.7.7:
  - global.imageTag: "77777.7.7"
  - korenet-api.image.tag: "77777.7.7"

Deploy
1) Export env (example)
   export NAMESPACE=default
   export HELM_RELEASE=korenet
   export IMAGE_TAG=77777.7.7
   # Optionally:
   export AKS_RG=korenetprod
   export AKS_CLUSTER=akskoreneet
   export KUBE_CONTEXT=akskoreneet
   export TLS_SECRET_CLOUD=wildcardcloudcert
   export TLS_SECRET_VIP=korenetvip

2) Run deployment script
   bash scripts/deploy_korenet.sh

Verification checklist
- kubectl get pods -n default -> all Ready
- kubectl get ing -n default -> ingresses created; TLS secrets bound (wildcardcloudcert/korenetvip)
- kubectl get deployments --all-namespaces -> counts across ALL namespaces
- No ImagePullBackOff; if seen, ensure images exist at 77777.7.7 in korenetsacr

Functional checks
- Trigger a payment:
  - MT103 Field 70 includes KoreID (Common.Fabric/Services/KoreIdService.cs)
  - Domestic vs international classification: South Africa = domestic; others = international
  - PDF auto-generated (KoreNet.API/Services/PdfConfirmationService.cs)
- ULL audit:
  - Exercise LiquidityService.ComputeUllSnapshotAsync and confirm “ULLSnapshotComputed” in audit

Troubleshooting
- If Helm release stuck/failed: helm uninstall korenet -n default, then rerun deploy
- If ingress unreachable: ensure ingress controller and cert-manager are installed/running; verify LoadBalancer IP and DNS
- If TLS issues: confirm secrets exist and are referenced; validate cert-manager Issuer/Certificate resources

Notes
- Do not enable mocks/stubs in production
- Use image tag 77777.7.7 uniformly
