# AKS Operations Scripts

This directory contains operational scripts to assist with Azure AKS diagnostics, scaling, identity role assignments, DNS zone permissions, and emergency access.

Note: For production TLS, KoreNet prefers Azure Key Vault wildcard certificates from `korenet-kv` (`wildcardcloudcert`, `wildcardvipcert`). The cert-manager ClusterIssuer examples here are provided for non-prod or emergency use.

## Scripts

1) triage.sh
Collects comprehensive AKS/Kubernetes/Azure diagnostics and packages them into a .tgz bundle.

Usage:
./triage.sh <RESOURCE_GROUP> <AKS_NAME> <REGION> <DNS_ZONE_RG> <DNS_ZONE>

Outputs to triage_<AKS_NAME>_<timestamp>/ plus triage_<AKS_NAME>_<timestamp>.tgz

2) aks_scale.sh
Scales an AKS nodepool to the provided count and shows current status.

Usage:
./aks_scale.sh <RESOURCE_GROUP> <AKS_NAME> <NODEPOOL> <COUNT>

3) fix_monitoring_sp.sh
Assigns required roles for Azure Monitor metrics/logs to the cluster’s kubelet managed identity (preferred) or falls back to the service principal. Restarts monitoring pods to refresh tokens.

Usage:
./fix_monitoring_sp.sh <RESOURCE_GROUP> <AKS_NAME> <LOG_ANALYTICS_WORKSPACE_RESOURCE_ID> <SUBSCRIPTION_ID>

4) dns_zone_role_assignment.sh
Assigns DNS Zone Contributor role on a given DNS zone to a user-assigned managed identity or a service principal by client ID/appId.

Usage:
./dns_zone_role_assignment.sh <SUBSCRIPTION_ID> <DNS_ZONE_RG> <DNS_ZONE_NAME> <IDENTITY_CLIENT_ID_OR_APPID>

5) emergency_port_forward.sh
Helper for emergency access via kubectl port-forward.

Usage:
./emergency_port_forward.sh <NAMESPACE> <SERVICE_NAME> <LOCAL_PORT> <REMOTE_PORT>

## Cert-manager ClusterIssuer options (optional)
For environments using cert-manager with Azure DNS:

- Infrastructure/k8s/cert-manager/clusterissuer-dns01-mi.yaml
  - Uses a User Assigned Managed Identity with DNS Zone Contributor permission.

- Infrastructure/k8s/cert-manager/clusterissuer-dns01-sp.yaml
  - Uses a Service Principal via a Kubernetes Secret (azure-dns-creds).

Apply after updating placeholders:
kubectl apply -f Infrastructure/k8s/cert-manager/clusterissuer-dns01-mi.yaml
# or
kubectl apply -f Infrastructure/k8s/cert-manager/clusterissuer-dns01-sp.yaml


## MT199 sender: Key Vault & TLS client cert usage

The `mt199_sender` script in this directory can optionally fetch a PFX and its password from Azure Key Vault and extract a client certificate for TLS client authentication when calling your bank's SWIFT API.

Secret format expectations:
- PFX secret: store the PFX binary base64-encoded as the secret value (no surrounding JSON).
- Password secret: store the PFX password as a plain string secret.

Example (run locally with Key Vault):

  python -m scripts.mt199_sender \
    --keyvault-name myvault \
    --pfx-secret-name myPfxSecret \
    --pfx-password-secret myPfxPwdSecret \
    --use-client-cert \
    --swift-api-url https://api.hsbc.com/swift/send_mt199

If you run inside Azure (VM, App Service, Container Apps, Function, AKS) enable a Managed Identity with access to the Key Vault and the script will automatically use DefaultAzureCredential.

Install optional deps for Key Vault support:

  python -m pip install azure-identity azure-keyvault-secrets

Security notes:
- The script writes temporary PEM/PFX files only when required and attempts to remove them at the end of the run. Still prefer executing this script in a secure environment and grant minimal access to Key Vault (least privilege).
- Do not commit PFX or secret values into source control.

