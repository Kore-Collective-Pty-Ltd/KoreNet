# KoreNet v77777.7.7 Comprehensive Deployment Playbook

## Overview
This playbook builds, pushes, and deploys ALL containerizable workloads in KoreNet as version 77777.7.7 with complete secret management and infrastructure configuration.

## Prerequisites
- Azure Service Principal credentials
- Access to korenetsacr.azurecr.io
- Access to koreconfigsa Azure Key Vault
- Access to korenet-kv Azure Key Vault
- AKS cluster akskoreneet access
- GitHub repository secrets access

## Execution Steps

### 1. Authentication
```bash
az login --service-principal \
  -u "${AZURE_CLIENT_ID}" \
  -p "${AZURE_CLIENT_SECRET}" \
  --tenant "${AZURE_TENANT_ID}"
az acr login --name korenetsacr
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
```

### 2. Discovery
Find all containerizable workloads:
- C# projects: `*.csproj` files
- Node.js projects: `package.json` with service/dashboard/frontend
- Dockerfiles: Existing Docker configurations

### 3. Parallel Building (15 concurrent)
For each discovered workload:
1. Create Dockerfile if missing
2. Build as `korenetsacr.azurecr.io/{name}:77777.7.7`
3. Push to ACR
4. Add to module list

### 4. Secret Management
For each module:
1. Extract required secrets from code/config
2. Add to koreconfigsa Key Vault
3. Create AKS secrets in korenet namespace
4. Add to Devin secrets (if needed)
5. Add to GitHub repo secrets
6. Update .env files

### 5. Module List Management
```bash
# Get existing list
EXISTING=$(az keyvault secret show --vault-name koreconfigsa --name base-modules-list --query value -o tsv)

# Append new modules
NEW_MODULES=$(cat /tmp/module-list.txt)
COMBINED=$(echo "$EXISTING $NEW_MODULES" | tr ' ' '\n' | sort -u | jq -R -s 'split("\n") | map(select(length > 0))')

# Save back
az keyvault secret set --vault-name koreconfigsa --name base-modules-list --value "$COMBINED"
```

### 6. Helm Chart Generation
For each module:
1. Create chart under `Infrastructure/helm/korenet-umbrella/charts/{name}`
2. Configure with:
   - Image: `korenetsacr.azurecr.io/{name}:77777.7.7`
   - Ingress: `{name}.korenet.cloud`
   - TLS secret: `wildcardcloudcert` from korenet-kv
   - gRPC/HTTP2 enabled
   - SignalR support
   - Auto-scaling 2-10 replicas

### 7. Certificate Management
For each ingress:
```bash
# Check if cert exists in korenet-kv
az keyvault certificate show --vault-name korenet-kv --name wildcardcloudcert

# If DNS needs updating, create A record pointing to ingress IP
# (Done via Azure DNS or external provider)
```

### 8. Umbrella Chart Update
```yaml
# Add to Chart.yaml dependencies
dependencies:
  - name: {module-name}
    version: 77777.7.7
    repository: "file://./charts/{module-name}"
    condition: {module-name}.enabled

# Enable in values.yaml
{module-name}:
  enabled: true
```

### 9. Deployment
```bash
cd Infrastructure/helm/korenet-umbrella
helm dependency update
helm upgrade --install korenet-production . \
  --namespace korenet \
  --create-namespace \
  --timeout 30m \
  --wait
```

### 10. Verification
```bash
kubectl get pods -n korenet
kubectl get ingress -n korenet
kubectl get services -n korenet
```

## Module Categories

### Core Infrastructure
- fabric, korenet-api, fabric-data, korenet-data

### Security & Compliance
- lick, verify, governance, compliance, certificates

### Financial Services
- bonds, crypto, treasury, vale, isdo

### Exchange & Trading
- dex, exchange, spot-commodity-exchange

### Platform Services
- one, quest, korehq, korenation

### Non-Profit Ecosystem
- fux-token, help-token, afri-token, nomfc-community

### Card Management
- card-issuing, card-management

### Repatriation & Resources
- getback-sahara, rrr-registry, afri-commodity-nexus

### Environmental & Sustainability
- carbon-credits, energy-credits, green-bonds, sustainable-gold
- bullion-backed-carbon

### Repository & Verification
- skr-issuance, satellite-verification, diamond-certification
- form-43-101, iot-rfid-tracking

### Storage & Vault
- physical-storage-network, shadow-balancing

### Ledger & Messaging
- ull-sync, balkc-ledger, mt199-iso20022

### Monitoring
- grafana-dashboard, prometheus, event-grid-integration

### Smart Contracts
- escrow, atomic-swap, flash-loan, flash-mint

### Bridges
- bridge-eth-btc, bridge-tron-eth, bridge-bsc-polygon

### Experience & Tourism
- gold-tourism, community-projects-tax

### Tokenization
- gfv-tokens

## Secret Types Required

### Database Secrets
- PostgreSQL connection strings
- Redis connection strings
- MongoDB connection strings (if used)

### API Keys
- External service API keys
- Payment processor keys
- Blockchain node RPC keys

### Authentication
- JWT secrets
- LICK HMAC keys
- OAuth client secrets

### Azure Integration
- Storage account keys
- Event Grid keys
- Application Insights keys

### External Services
- SWIFT credentials
- Banking API keys
- Satellite API keys

## Parallel Execution Strategy

Use xargs with -P 15 for:
1. Building images
2. Pushing images
3. Creating Helm charts
4. Adding secrets
5. Generating ingresses

Example:
```bash
cat module-list.txt | xargs -I {} -P 15 bash -c 'process_module "{}"'
```

## Success Criteria

✅ All images built and pushed to korenetsacr.azurecr.io:77777.7.7
✅ All secrets in koreconfigsa Key Vault
✅ All secrets in AKS korenet namespace
✅ Module list updated in Key Vault
✅ Helm charts created for all modules
✅ Ingresses configured with TLS
✅ Umbrella chart deployed
✅ All pods running
✅ All ingresses accessible

## Rollback Procedure

If deployment fails:
```bash
helm rollback korenet-production -n korenet
kubectl delete namespace korenet
# Restore from backup if needed
```

## Maintenance

### Adding New Module
1. Build and push image
2. Add to module list in Key Vault
3. Create Helm chart
4. Add to umbrella dependencies
5. Deploy

### Updating Module
1. Build new image with new tag
2. Update Helm chart image tag
3. Upgrade umbrella release

### Secret Rotation
1. Update in koreconfigsa
2. Update in AKS secrets
3. Restart affected pods

## Notes

- All modules use version 77777.7.7
- All ingresses use wildcardcloudcert wildcard certificate
- All services support gRPC, HTTP/2, SignalR
- All deployments have auto-scaling enabled
- Production mode: NO mocks, stubs, or simulations
- All bridges and smart contracts are LIVE

## Troubleshooting

### Image Pull Errors
- Verify ACR authentication
- Check image exists with correct tag
- Verify network connectivity

### Pod Crashes
- Check logs: `kubectl logs -n korenet {pod-name}`
- Verify secrets are present
- Check resource limits

### Ingress Not Working
- Verify DNS points to ingress IP
- Check certificate in korenet-kv
- Verify ingress controller is running

## Contact

For issues or questions, refer to KoreNet documentation or contact the infrastructure team.

---
**Last Updated:** 2025-10-13
**Version:** 77777.7.7
**Status:** Production Ready
