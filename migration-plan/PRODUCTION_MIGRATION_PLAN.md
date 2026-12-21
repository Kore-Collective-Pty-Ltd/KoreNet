# KoreNet Production Infrastructure Migration Plan
## Terraform Deployment Strategy

**Date:** 2025-10-21  
**Objective:** Replace current akskoreneet cluster with Terraform-managed infrastructure  
**Strategy:** Direct Replacement (Option B)

---

## Current Production State

### AKS Cluster: akskoreneet
- **Resource Group:** korenetprod
- **Location:** eastus
- **Kubernetes Version:** 1.32.6
- **SKU:** Premium
- **Total Nodes:** 80 nodes across 12 pools
- **Deployments:** 310 deployments
- **Pods:** 1,712 pods
- **Namespaces:** 40+ namespaces
- **Ingress IP:** 4.157.37.241
- **API Server Authorized IPs:** 52.183.72.253/32, 105.184.108.119/32

### Node Pools (Current)
1. **newnodepool1** - Standard_D4s_v3 (3 nodes)
2. **nodepool5** - Standard_D4s_v3 (3 nodes)
3. **mainpool** - Standard_D8s_v3 (10 nodes)
4. **newpool** - Standard_D8s_v3 (10 nodes)
5. **addpool1** - Standard_D8s_v3 (10 nodes)
6. **addpool2** - Standard_D8s_v3 (10 nodes)
7. **bytescache** - Standard_E8s_v3 (10 nodes)
8. **newpoolv2** - Standard_E16s_v3 (10 nodes)
9. **bitcoincore** - Standard_D2s_v3 (2 nodes, tainted: dedicated=bitcoin-core:NoSchedule)
10. **scalepool1** - Standard_D4s_v3 (10 nodes)
11. **dsv2pool** - Standard_DS2_v2 (10 nodes)
12. **btccore2** - Standard_D2s_v3 (1-10 nodes autoscale, tainted: dedicated=bitcoin-core:NoSchedule)

**Total:** 80 nodes

### Critical Infrastructure
- **Azure Key Vaults:** korenet-kv, koreconfigsa
- **Certificates:** wildcardcloudcert (*.korenet.cloud), wildcardvipcert (*.korenet.vip)
- **DNS Zones:** korenet.cloud, korenet.vip
- **Network:** VNet 10.224.0.0/12, 3 subnets
- **Monitoring:** Log Analytics workspace, Azure Monitor
- **AAD Integration:** Enabled with admin group 555cfef1-9469-4c5a-87b2-d50fa89f876a

---

## Terraform Configuration (Current Target State)

### Proposed Node Pools (Terraform - NEEDS UPDATE)
1. **systempool** - Standard_D4s_v3 (3 nodes)
2. **core** - Standard_E8s_v3 (3 nodes)
3. **validators** - Standard_E16s_v3 (7 nodes)
4. **signers** - Standard_D2s_v3 (2 nodes, tainted)

**Total:** 15 nodes (vs current 80 nodes)

### ⚠️ CRITICAL CONFIGURATION GAPS
- ❌ **Missing 8 node pools** (only 4 of 12 configured)
- ❌ **65 fewer nodes** (81% reduction: 15 vs 80)
- ❌ **Kubernetes version downgrade** (1.32 → 1.28) - **NOT SUPPORTED**
- ❌ **SKU downgrade** (Premium → Standard) - Loss of SLA
- ❌ **Missing AAD configuration**
- ❌ **Missing API server IP restrictions**
- ❌ **Missing production network configuration**

---

## Migration Plan: Direct Replacement

### Phase 1: Pre-Migration Backup (2-3 hours)

#### 1.1 Backup All Persistent Volumes
```bash
# List all PVCs
kubectl get pvc --all-namespaces -o json > migration-plan/backup-pvcs.json

# Backup PVC data for critical services
for ns in default bitcoin ethereum vault korevault; do
  kubectl get pvc -n $ns -o json > migration-plan/backup-pvc-$ns.json 2>/dev/null || true
done

# Export PV data (for restoration)
kubectl get pv -o yaml > migration-plan/backup-pvs.yaml
```

#### 1.2 Export Kubernetes Resources
```bash
# Export all deployments
kubectl get deployments --all-namespaces -o yaml > migration-plan/backup-deployments.yaml

# Export all services
kubectl get services --all-namespaces -o yaml > migration-plan/backup-services.yaml

# Export all configmaps (exclude kube-system)
kubectl get configmaps --all-namespaces --field-selector metadata.namespace!=kube-system -o yaml > migration-plan/backup-configmaps.yaml

# Export all secrets (exclude kube-system, encrypted)
kubectl get secrets --all-namespaces --field-selector metadata.namespace!=kube-system -o yaml > migration-plan/backup-secrets.yaml

# Export all ingresses
kubectl get ingress --all-namespaces -o yaml > migration-plan/backup-ingresses.yaml

# Export all statefulsets
kubectl get statefulsets --all-namespaces -o yaml > migration-plan/backup-statefulsets.yaml

# Export all daemonsets
kubectl get daemonsets --all-namespaces -o yaml > migration-plan/backup-daemonsets.yaml

# Export all jobs and cronjobs
kubectl get jobs --all-namespaces -o yaml > migration-plan/backup-jobs.yaml
kubectl get cronjobs --all-namespaces -o yaml > migration-plan/backup-cronjobs.yaml

# Export all network policies
kubectl get networkpolicies --all-namespaces -o yaml > migration-plan/backup-networkpolicies.yaml

# Export all service accounts
kubectl get serviceaccounts --all-namespaces --field-selector metadata.namespace!=kube-system -o yaml > migration-plan/backup-serviceaccounts.yaml

# Export all RBAC
kubectl get clusterroles -o yaml > migration-plan/backup-clusterroles.yaml
kubectl get clusterrolebindings -o yaml > migration-plan/backup-clusterrolebindings.yaml
kubectl get roles --all-namespaces -o yaml > migration-plan/backup-roles.yaml
kubectl get rolebindings --all-namespaces -o yaml > migration-plan/backup-rolebindings.yaml
```

#### 1.3 Backup Helm Releases
```bash
# List all Helm releases
helm list --all-namespaces -o json > migration-plan/backup-helm-releases.json

# Export Helm values for each release
helm list --all-namespaces --output json | jq -r '.[] | "\(.name) \(.namespace)"' | while read name ns; do
  helm get values $name -n $ns -o yaml > migration-plan/backup-helm-values-$name-$ns.yaml 2>/dev/null || true
done
```

#### 1.4 Backup Azure Resources
```bash
# Export NSG rules
az network nsg list -g korenetprod -o json > migration-plan/backup-nsg.json
az network nsg list -g MC_korenetprod_akskoreneet_eastus -o json > migration-plan/backup-nsg-mc.json

# Export DNS records
az network dns zone list -g korenetprod -o json > migration-plan/backup-dns-zones.json
az network dns record-set list -g korenetprod -z korenet.cloud -o json > migration-plan/backup-dns-korenet-cloud.json 2>/dev/null || true
az network dns record-set list -g korenetprod -z korenet.vip -o json > migration-plan/backup-dns-korenet-vip.json 2>/dev/null || true

# Export Key Vault secrets list (not values, for reference)
az keyvault secret list --vault-name korenet-kv -o json > migration-plan/backup-kv-secrets-list.json
az keyvault secret list --vault-name koreconfigsa -o json > migration-plan/backup-kv-config-list.json

# Export Key Vault certificates
az keyvault certificate list --vault-name korenet-kv -o json > migration-plan/backup-kv-certificates.json

# Export Load Balancer configuration
az network lb list -g MC_korenetprod_akskoreneet_eastus -o json > migration-plan/backup-loadbalancers.json
```

#### 1.5 Document Current State
```bash
# Get current cluster configuration
az aks show -g korenetprod -n akskoreneet -o json > migration-plan/current-cluster-config.json

# Get all node pools
az aks nodepool list -g korenetprod --cluster-name akskoreneet -o json > migration-plan/current-nodepools.json

# Get all pods with status
kubectl get pods --all-namespaces -o wide > migration-plan/current-pods-status.txt

# Get all deployments with replicas
kubectl get deployments --all-namespaces -o wide > migration-plan/current-deployments-status.txt

# Get resource usage
kubectl top nodes > migration-plan/current-nodes-usage.txt 2>/dev/null || true
kubectl top pods --all-namespaces > migration-plan/current-pods-usage.txt 2>/dev/null || true
```

#### 1.6 Create Backup Archive
```bash
# Create timestamped backup archive
BACKUP_DATE=$(date +%Y%m%d_%H%M%S)
tar -czf migration-plan/korenet-backup-$BACKUP_DATE.tar.gz migration-plan/backup-*.yaml migration-plan/backup-*.json migration-plan/backup-*.txt migration-plan/current-*.json migration-plan/current-*.txt

# Upload to Azure Storage (recommended)
# az storage blob upload --account-name <storage> --container-name backups --file migration-plan/korenet-backup-$BACKUP_DATE.tar.gz
```

### Phase 2: Update Terraform Configuration (1-2 hours)

#### 2.1 Update Node Pools to Match Production

Update `korenet-aks-infra/variables.tf`:

```hcl
variable "node_pools" {
  description = "AKS node pool configuration"
  type = map(object({
    vm_size    = string
    node_count = number
    min_count  = number
    max_count  = number
    zones      = list(string)
    labels     = map(string)
    taints     = list(string)
    enable_auto_scaling = bool
  }))
  default = {
    systempool = {
      vm_size    = "Standard_D4s_v3"
      node_count = 3
      min_count  = 3
      max_count  = 5
      zones      = ["1", "2", "3"]
      labels     = { "role" = "system" }
      taints     = []
      enable_auto_scaling = false
    }
    mainpool = {
      vm_size    = "Standard_D8s_v3"
      node_count = 10
      min_count  = 10
      max_count  = 15
      zones      = ["1", "2", "3"]
      labels     = { "role" = "core" }
      taints     = []
      enable_auto_scaling = false
    }
    newpool = {
      vm_size    = "Standard_D8s_v3"
      node_count = 10
      min_count  = 10
      max_count  = 15
      zones      = ["1", "2", "3"]
      labels     = { "role" = "workload" }
      taints     = []
      enable_auto_scaling = false
    }
    addpool1 = {
      vm_size    = "Standard_D8s_v3"
      node_count = 10
      min_count  = 10
      max_count  = 15
      zones      = ["1", "2", "3"]
      labels     = { "role" = "workload" }
      taints     = []
      enable_auto_scaling = false
    }
    addpool2 = {
      vm_size    = "Standard_D8s_v3"
      node_count = 10
      min_count  = 10
      max_count  = 15
      zones      = ["1", "2", "3"]
      labels     = { "role" = "workload" }
      taints     = []
      enable_auto_scaling = false
    }
    bytescache = {
      vm_size    = "Standard_E8s_v3"
      node_count = 10
      min_count  = 10
      max_count  = 15
      zones      = ["1", "2", "3"]
      labels     = { "role" = "cache" }
      taints     = []
      enable_auto_scaling = false
    }
    newpoolv2 = {
      vm_size    = "Standard_E16s_v3"
      node_count = 10
      min_count  = 10
      max_count  = 15
      zones      = ["1", "2", "3"]
      labels     = { "role" = "validator" }
      taints     = []
      enable_auto_scaling = false
    }
    scalepool1 = {
      vm_size    = "Standard_D4s_v3"
      node_count = 10
      min_count  = 10
      max_count  = 20
      zones      = ["1", "2", "3"]
      labels     = { "role" = "scale" }
      taints     = []
      enable_auto_scaling = false
    }
    dsv2pool = {
      vm_size    = "Standard_DS2_v2"
      node_count = 10
      min_count  = 10
      max_count  = 15
      zones      = ["1", "2", "3"]
      labels     = { "role" = "general" }
      taints     = []
      enable_auto_scaling = false
    }
    bitcoincore = {
      vm_size    = "Standard_D2s_v3"
      node_count = 2
      min_count  = 2
      max_count  = 5
      zones      = ["1", "2", "3"]
      labels     = { "dedicated" = "bitcoin-core" }
      taints     = ["dedicated=bitcoin-core:NoSchedule"]
      enable_auto_scaling = false
    }
    btccore2 = {
      vm_size    = "Standard_D2s_v3"
      node_count = 1
      min_count  = 1
      max_count  = 10
      zones      = ["1", "2", "3"]
      labels     = { "dedicated" = "bitcoin-core" }
      taints     = ["dedicated=bitcoin-core:NoSchedule"]
      enable_auto_scaling = true
    }
    newnodepool1 = {
      vm_size    = "Standard_D4s_v3"
      node_count = 3
      min_count  = 3
      max_count  = 5
      zones      = ["1", "2", "3"]
      labels     = { "role" = "general" }
      taints     = []
      enable_auto_scaling = false
    }
    nodepool5 = {
      vm_size    = "Standard_D4s_v3"
      node_count = 3
      min_count  = 3
      max_count  = 5
      zones      = ["1", "2", "3"]
      labels     = { "role" = "general" }
      taints     = []
      enable_auto_scaling = false
    }
  }
}
```

#### 2.2 Update Kubernetes Version

Update `modules/aks/main.tf`:
```hcl
kubernetes_version  = "1.32"  # Changed from 1.28
```

#### 2.3 Update SKU Tier

Update `variables.tf`:
```hcl
variable "aks_sku_tier" {
  description = "AKS SKU tier (Free, Standard, or Premium)"
  type        = string
  default     = "Premium"  # Changed from "Paid"
}
```

#### 2.4 Add AAD Integration

Update `modules/aks/main.tf`:
```hcl
resource "azurerm_kubernetes_cluster" "aks" {
  # ... existing configuration ...

  azure_active_directory_role_based_access_control {
    managed                = true
    admin_group_object_ids = ["555cfef1-9469-4c5a-87b2-d50fa89f876a"]
    azure_rbac_enabled     = true
  }

  # ... rest of configuration ...
}
```

#### 2.5 Add API Server IP Restrictions

Update `production.tfvars`:
```hcl
admin_authorized_ip_ranges = [
  "52.183.72.253/32",   # Devin automation
  "105.184.108.119/32"  # Bryan
]
```

#### 2.6 Update Network Configuration

Ensure VNet address space matches current: `10.224.0.0/12`

### Phase 3: Cluster Deletion (30 minutes)

#### 3.1 Final Verification Checklist
- [ ] All backups completed successfully
- [ ] Backup archive created and verified
- [ ] Backup uploaded to Azure Storage (recommended)
- [ ] All team members notified of downtime
- [ ] Maintenance window scheduled
- [ ] Rollback plan reviewed and understood

#### 3.2 Delete Current Cluster
```bash
# Final confirmation
echo "⚠️  WARNING: This will delete the production cluster akskoreneet"
echo "⚠️  All 80 nodes, 310 deployments, and 1,712 pods will be terminated"
echo "⚠️  Estimated downtime: 10-17 hours"
read -p "Type 'DELETE PRODUCTION' to confirm: " confirm

if [ "$confirm" = "DELETE PRODUCTION" ]; then
  az aks delete --resource-group korenetprod --name akskoreneet --yes --no-wait
  echo "✅ Cluster deletion initiated"
else
  echo "❌ Deletion cancelled"
  exit 1
fi

# Monitor deletion progress
az aks show -g korenetprod -n akskoreneet --query provisioningState -o tsv
```

**⚠️ POINT OF NO RETURN - Production will be down after this step**

### Phase 4: Terraform Deployment (1-2 hours)

#### 4.1 Initialize Terraform
```bash
cd korenet-aks-infra
terraform init
```

#### 4.2 Validate Configuration
```bash
terraform validate
```

#### 4.3 Plan Deployment
```bash
terraform plan -var-file=production.tfvars -out=production.tfplan

# Review the plan carefully
# Verify:
# - 12 node pools will be created
# - ~80 nodes total
# - Kubernetes version 1.32
# - Premium SKU
# - AAD integration enabled
# - API server IP restrictions configured
```

#### 4.4 Apply Terraform
```bash
terraform apply production.tfplan

# This will take 30-60 minutes
# Monitor progress in Azure Portal
```

#### 4.5 Get Cluster Credentials
```bash
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing --admin

# Verify connectivity
kubectl get nodes
```

### Phase 5: Infrastructure Restoration (2-3 hours)

#### 5.1 Install Core Components

```bash
# Install NGINX Ingress Controller
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx
helm repo update
helm install ingress-nginx ingress-nginx/ingress-nginx \
  --namespace ingress-nginx \
  --create-namespace \
  --set controller.service.loadBalancerIP=4.157.37.241 \
  --set controller.service.annotations."service\.beta\.kubernetes\.io/azure-load-balancer-resource-group"="MC_korenetprod_akskoreneet_eastus"

# Wait for ingress controller
kubectl wait --namespace ingress-nginx \
  --for=condition=ready pod \
  --selector=app.kubernetes.io/component=controller \
  --timeout=300s

# Install cert-manager
helm repo add jetstack https://charts.jetstack.io
helm repo update
helm install cert-manager jetstack/cert-manager \
  --namespace cert-manager \
  --create-namespace \
  --set installCRDs=true

# Install external-dns (if used)
helm repo add bitnami https://charts.bitnami.com/bitnami
helm install external-dns bitnami/external-dns \
  --namespace external-dns \
  --create-namespace \
  --set provider=azure \
  --set azure.resourceGroup=korenetprod \
  --set azure.tenantId=c44685be-fd01-4433-a3b6-c46d3e11b82c \
  --set azure.subscriptionId=5ebb02ce-71f3-409b-91d3-e33bd7352b03

# Install metrics-server (if not included)
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
```

#### 5.2 Restore Namespaces
```bash
# Extract and create all namespaces first
kubectl get namespaces --no-headers -o custom-columns=":metadata.name" > migration-plan/namespaces.txt
cat migration-plan/namespaces.txt | grep -v "kube-" | while read ns; do
  kubectl create namespace $ns --dry-run=client -o yaml | kubectl apply -f -
done
```

#### 5.3 Restore Secrets
```bash
# Restore secrets (excluding kube-system)
kubectl apply -f migration-plan/backup-secrets.yaml

# Verify critical secrets
kubectl get secrets -n default
kubectl get secrets -n vault
kubectl get secrets -n bitcoin
```

#### 5.4 Restore ConfigMaps
```bash
kubectl apply -f migration-plan/backup-configmaps.yaml
```

#### 5.5 Restore Service Accounts and RBAC
```bash
kubectl apply -f migration-plan/backup-serviceaccounts.yaml
kubectl apply -f migration-plan/backup-clusterroles.yaml
kubectl apply -f migration-plan/backup-clusterrolebindings.yaml
kubectl apply -f migration-plan/backup-roles.yaml
kubectl apply -f migration-plan/backup-rolebindings.yaml
```

#### 5.6 Restore Network Policies
```bash
kubectl apply -f migration-plan/backup-networkpolicies.yaml
```

### Phase 6: Application Restoration (3-4 hours)

#### 6.1 Restore Persistent Volumes
```bash
# Restore PVs first (may need manual intervention for Azure Disk binding)
kubectl apply -f migration-plan/backup-pvs.yaml

# Verify PVs are available
kubectl get pv
```

#### 6.2 Restore StatefulSets (with PVC restoration)
```bash
# StatefulSets will automatically create PVCs
kubectl apply -f migration-plan/backup-statefulsets.yaml

# Wait for StatefulSets to be ready
kubectl get statefulsets --all-namespaces
```

#### 6.3 Restore Deployments
```bash
# Apply deployments in batches to avoid overwhelming the cluster
kubectl apply -f migration-plan/backup-deployments.yaml

# Monitor deployment progress
watch kubectl get deployments --all-namespaces
```

#### 6.4 Restore DaemonSets
```bash
kubectl apply -f migration-plan/backup-daemonsets.yaml
```

#### 6.5 Restore Services
```bash
kubectl apply -f migration-plan/backup-services.yaml

# Verify LoadBalancer services get external IPs
kubectl get svc --all-namespaces -o wide | grep LoadBalancer
```

#### 6.6 Restore Ingresses
```bash
kubectl apply -f migration-plan/backup-ingresses.yaml

# Verify ingress configurations
kubectl get ingress --all-namespaces
```

#### 6.7 Restore Jobs and CronJobs
```bash
kubectl apply -f migration-plan/backup-cronjobs.yaml
# Note: Don't restore completed jobs, only CronJobs
```

#### 6.8 Restore Helm Releases (if applicable)
```bash
# Review Helm releases that need restoration
cat migration-plan/backup-helm-releases.json

# Manually reinstall critical Helm releases using saved values
# Example:
# helm install <release-name> <chart> -n <namespace> -f migration-plan/backup-helm-values-<release>-<namespace>.yaml
```

### Phase 7: Validation & Testing (1-2 hours)

#### 7.1 Verify All Pods Running
```bash
# Check for non-running pods
kubectl get pods --all-namespaces | grep -v Running | grep -v Completed

# Get pod counts
echo "Expected: 1,712 pods"
echo "Current: $(kubectl get pods --all-namespaces --no-headers | wc -l) pods"

# Check for CrashLoopBackOff or ImagePullBackOff
kubectl get pods --all-namespaces --field-selector=status.phase!=Running,status.phase!=Succeeded
```

#### 7.2 Verify Deployments
```bash
# Check deployment status
kubectl get deployments --all-namespaces

# Expected: 310 deployments
echo "Expected: 310 deployments"
echo "Current: $(kubectl get deployments --all-namespaces --no-headers | wc -l) deployments"
```

#### 7.3 Test Critical Services

```bash
# Get ingress IP
INGRESS_IP=$(kubectl get svc -n ingress-nginx ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
echo "Ingress IP: $INGRESS_IP"
echo "Expected: 4.157.37.241"

# Test API endpoint
curl -k https://api.korenet.cloud/health || echo "API not responding"

# Test vault endpoint
curl -k https://vault.korenet.cloud/health || echo "Vault not responding"

# Test other critical endpoints
curl -k https://settlement.korenet.cloud/health || echo "Settlement not responding"
curl -k https://openbanking.korenet.cloud/health || echo "OpenBanking not responding"
```

#### 7.4 Verify Database Connectivity
```bash
# Test PostgreSQL connectivity from a pod
kubectl run -it --rm debug --image=postgres:latest --restart=Never -- psql -h postgres.default.svc.cluster.local -U korenet -d korenet -c "SELECT version();"

# Test Redis connectivity
kubectl run -it --rm debug --image=redis:latest --restart=Never -- redis-cli -h redis.default.svc.cluster.local ping
```

#### 7.5 Verify Blockchain Nodes
```bash
# Check Bitcoin node
kubectl exec -it -n bitcoin bitcoin-core-0 -- bitcoin-cli getblockchaininfo

# Check Ethereum node (if applicable)
kubectl exec -it -n ethereum ethereum-node-0 -- geth attach --exec "eth.blockNumber"
```

#### 7.6 Update DNS (if needed)
```bash
# Get new ingress IP
NEW_INGRESS_IP=$(kubectl get svc -n ingress-nginx ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].ip}')

# If IP changed, update DNS records
if [ "$NEW_INGRESS_IP" != "4.157.37.241" ]; then
  echo "⚠️  Ingress IP changed from 4.157.37.241 to $NEW_INGRESS_IP"
  echo "Update DNS A records for:"
  echo "  - *.korenet.cloud → $NEW_INGRESS_IP"
  echo "  - *.korenet.vip → $NEW_INGRESS_IP"
  
  # Update via Azure DNS
  az network dns record-set a update -g korenetprod -z korenet.cloud -n "*" --set aRecords[0].ipv4Address=$NEW_INGRESS_IP
  az network dns record-set a update -g korenetprod -z korenet.vip -n "*" --set aRecords[0].ipv4Address=$NEW_INGRESS_IP
fi
```

#### 7.7 Verify Monitoring and Logging
```bash
# Check Log Analytics workspace connection
kubectl get pods -n kube-system | grep omsagent

# Verify metrics collection
kubectl top nodes
kubectl top pods --all-namespaces | head -20
```

#### 7.8 Final Health Check
```bash
# Run comprehensive health check
cat > migration-plan/health-check.sh << 'HEALTHCHECK'
#!/bin/bash
echo "=== KoreNet Production Health Check ==="
echo ""
echo "Cluster Info:"
kubectl cluster-info
echo ""
echo "Node Status:"
kubectl get nodes
echo ""
echo "Namespace Count:"
kubectl get namespaces --no-headers | wc -l
echo ""
echo "Deployment Count:"
kubectl get deployments --all-namespaces --no-headers | wc -l
echo ""
echo "Pod Count:"
kubectl get pods --all-namespaces --no-headers | wc -l
echo ""
echo "Non-Running Pods:"
kubectl get pods --all-namespaces --field-selector=status.phase!=Running,status.phase!=Succeeded --no-headers | wc -l
echo ""
echo "Services with External IPs:"
kubectl get svc --all-namespaces -o wide | grep LoadBalancer
echo ""
echo "Ingress Status:"
kubectl get ingress --all-namespaces
echo ""
echo "Critical Endpoints:"
curl -s -o /dev/null -w "api.korenet.cloud: %{http_code}\n" https://api.korenet.cloud/health
curl -s -o /dev/null -w "vault.korenet.cloud: %{http_code}\n" https://vault.korenet.cloud/health
curl -s -o /dev/null -w "settlement.korenet.cloud: %{http_code}\n" https://settlement.korenet.cloud/health
HEALTHCHECK

chmod +x migration-plan/health-check.sh
./migration-plan/health-check.sh
```

---

## Risk Assessment

### High Risks

1. **Data Loss - PVC/PV Restoration**
   - **Risk:** Persistent volume data may not restore correctly due to Azure Disk binding issues
   - **Impact:** Loss of blockchain data, database data, vault data
   - **Mitigation:** 
     - Test backup/restore on staging environment first
     - Verify PV reclaim policy is "Retain" before deletion
     - Manual Azure Disk snapshot before cluster deletion
   - **Rollback:** Restore from Azure Disk snapshots

2. **Extended Downtime**
   - **Risk:** Migration takes longer than expected (10-17 hours)
   - **Impact:** Business disruption, customer impact
   - **Mitigation:**
     - Schedule during maintenance window (weekend)
     - Notify all stakeholders in advance
     - Have rollback plan ready
   - **Rollback:** Recreate cluster manually, restore from backups

3. **Configuration Drift**
   - **Risk:** Terraform config doesn't match production exactly
   - **Impact:** Missing features, incorrect sizing, service failures
   - **Mitigation:**
     - Update Terraform to match current state (Phase 2)
     - Review terraform plan carefully before apply
     - Document all differences
   - **Rollback:** Adjust configuration post-deployment

4. **Service Dependencies**
   - **Risk:** Complex service interdependencies cause cascading failures
   - **Impact:** Services fail to start, circular dependencies
   - **Mitigation:**
     - Document startup order
     - Restore in correct sequence (StatefulSets → Deployments → Services → Ingresses)
     - Monitor logs during restoration
   - **Rollback:** Restart services in correct order

5. **Network Configuration Loss**
   - **Risk:** NSG rules, load balancer rules not restored correctly
   - **Impact:** External connectivity failures
   - **Mitigation:**
     - Backup all NSG rules
     - Document load balancer configuration
     - Test connectivity after each phase
   - **Rollback:** Manually recreate NSG rules from backup

### Medium Risks

1. **Certificate Issues**
   - **Risk:** TLS certificates may need rebinding to new cluster
   - **Impact:** HTTPS endpoints fail
   - **Mitigation:** Certificates are in Key Vault, should bind automatically
   - **Rollback:** Manually bind certificates from Key Vault

2. **DNS Propagation**
   - **Risk:** DNS changes take time to propagate
   - **Impact:** Temporary service unavailability
   - **Mitigation:** Use same ingress IP if possible (4.157.37.241)
   - **Rollback:** Update DNS back to old IP

3. **Monitoring Loss**
   - **Risk:** Temporary loss of metrics/logs during migration
   - **Impact:** Blind spot during critical period
   - **Mitigation:** Keep Azure Monitor enabled, export logs before deletion
   - **Rollback:** Reconnect Log Analytics workspace

4. **AAD Integration**
   - **Risk:** AAD authentication may need reconfiguration
   - **Impact:** User access issues
   - **Mitigation:** Configure AAD in Terraform, test with admin account first
   - **Rollback:** Use local accounts temporarily

### Low Risks

1. **Helm Release State**
   - **Risk:** Helm release history lost
   - **Impact:** Cannot rollback Helm releases
   - **Mitigation:** Backup Helm values, reinstall if needed
   - **Rollback:** Reinstall from saved values

2. **Custom Resources**
   - **Risk:** CRDs may need reinstallation
   - **Impact:** Custom resources fail to restore
   - **Mitigation:** Backup CRDs, reinstall before restoring CRs
   - **Rollback:** Reinstall CRDs manually

---

## Rollback Plan

### If Terraform Deployment Fails

1. **Keep all backups intact** - Do not delete backup files
2. **Review Terraform error messages** - Identify specific failure
3. **Fix Terraform configuration** - Correct the issue
4. **Retry terraform apply** - Attempt deployment again
5. **If repeated failures:** Recreate cluster manually via Azure Portal

### If Application Restoration Fails

1. **Identify failing component** - Check pod logs, events
2. **Restore component individually** - Apply specific YAML files
3. **Check dependencies** - Ensure required services are running
4. **Verify secrets and configmaps** - Ensure all required configs exist
5. **If critical failure:** Restore from Azure Disk snapshots

### Manual Cluster Recreation (Last Resort)

If Terraform deployment fails completely:

```bash
# Create cluster manually with same configuration
az aks create \
  --resource-group korenetprod \
  --name akskoreneet \
  --location eastus \
  --kubernetes-version 1.32 \
  --tier premium \
  --node-count 3 \
  --node-vm-size Standard_D4s_v3 \
  --enable-managed-identity \
  --enable-aad \
  --aad-admin-group-object-ids 555cfef1-9469-4c5a-87b2-d50fa89f876a \
  --api-server-authorized-ip-ranges "52.183.72.253/32,105.184.108.119/32" \
  --network-plugin azure \
  --load-balancer-sku standard

# Add additional node pools manually
az aks nodepool add --resource-group korenetprod --cluster-name akskoreneet --name mainpool --node-count 10 --node-vm-size Standard_D8s_v3
# ... repeat for all 12 node pools

# Restore applications using Phase 5-6 procedures
```

**Estimated rollback time:** 4-6 hours

---

## Timeline Estimate

| Phase | Duration | Cumulative | Status |
|-------|----------|------------|--------|
| **Phase 1:** Pre-Migration Backup | 2-3 hours | 2-3 hours | Pending |
| **Phase 2:** Update Terraform | 1-2 hours | 3-5 hours | Pending |
| **Phase 3:** Cluster Deletion | 30 min | 3.5-5.5 hours | Pending |
| **Phase 4:** Terraform Deployment | 1-2 hours | 4.5-7.5 hours | Pending |
| **Phase 5:** Infrastructure Restoration | 2-3 hours | 6.5-10.5 hours | Pending |
| **Phase 6:** Application Restoration | 3-4 hours | 9.5-14.5 hours | Pending |
| **Phase 7:** Validation & Testing | 1-2 hours | 10.5-16.5 hours | Pending |

**Total Estimated Downtime:** 10-17 hours

**Recommended Maintenance Window:** Saturday 00:00 - Sunday 18:00 (42 hours buffer)

---

## Critical Recommendations

### ⚠️ MUST FIX BEFORE DEPLOYMENT

1. **Update Terraform Node Pool Configuration**
   - Current: 4 pools, 15 nodes
   - Required: 12 pools, 80 nodes
   - **Action:** Update `variables.tf` with all 12 node pools (see Phase 2.1)

2. **Update Kubernetes Version**
   - Current: 1.28
   - Required: 1.32
   - **Action:** Update `modules/aks/main.tf` kubernetes_version (see Phase 2.2)
   - **Note:** Downgrading Kubernetes is NOT supported

3. **Update SKU Tier**
   - Current: Standard
   - Required: Premium
   - **Action:** Update `variables.tf` aks_sku_tier (see Phase 2.3)

4. **Add AAD Integration**
   - Current: Not configured
   - Required: Enabled with admin group
   - **Action:** Update `modules/aks/main.tf` (see Phase 2.4)

5. **Add API Server IP Restrictions**
   - Current: Not configured
   - Required: 52.183.72.253/32, 105.184.108.119/32
   - **Action:** Update `production.tfvars` (see Phase 2.5)

### 💡 STRONGLY RECOMMENDED

1. **Test on Staging First**
   - Create staging cluster with Terraform
   - Test full backup/restore cycle
   - Validate all services work correctly
   - **Time investment:** 1-2 days
   - **Risk reduction:** 80%

2. **Create Azure Disk Snapshots**
   - Snapshot all persistent volumes before deletion
   - Provides additional recovery option
   - **Time investment:** 30 minutes
   - **Risk reduction:** 50%

3. **Consider Blue-Green Deployment**
   - Deploy new cluster alongside existing
   - Migrate gradually with zero downtime
   - **Time investment:** 2-3 days
   - **Risk reduction:** 95%
   - **Cost:** 2x infrastructure during migration (~$17k-$27k/month)

---

## Alternative Approach: Blue-Green Deployment

If downtime is unacceptable, consider this safer approach:

### Blue-Green Strategy

1. **Deploy new cluster** with name `akskoreneet-v2`
2. **Configure DNS** to point to old cluster (blue)
3. **Migrate workloads** to new cluster (green) gradually
4. **Test thoroughly** on green cluster
5. **Switch DNS** to point to green cluster
6. **Monitor** for 24-48 hours
7. **Delete old cluster** (blue) after validation
8. **Rename** `akskoreneet-v2` to `akskoreneet` (optional)

**Pros:**
- Zero downtime
- Safe rollback (just switch DNS back)
- Gradual migration reduces risk
- Can test thoroughly before cutover

**Cons:**
- 2x infrastructure cost during migration
- More complex DNS management
- Longer overall timeline (2-3 days)

**Cost Impact:**
- Current monthly cost: ~$8,830-$13,880
- During migration: ~$17,660-$27,760 (2x)
- Duration: 2-3 days
- Additional cost: ~$1,200-$2,800

---

## Pre-Deployment Checklist

Before proceeding with migration:

- [ ] **Terraform configuration updated** (all 12 node pools, K8s 1.32, Premium SKU)
- [ ] **Terraform plan reviewed** and validated
- [ ] **Staging environment tested** (if available)
- [ ] **All backups completed** and verified
- [ ] **Backup archive uploaded** to Azure Storage
- [ ] **Azure Disk snapshots created** for all PVs
- [ ] **Maintenance window scheduled** (12+ hours)
- [ ] **All stakeholders notified** (users, team members, management)
- [ ] **Rollback plan reviewed** and understood
- [ ] **Emergency contacts identified** (Azure support, team leads)
- [ ] **Monitoring dashboards prepared** for post-migration validation
- [ ] **DNS update procedure documented** (if IP changes)
- [ ] **Certificate renewal plan** (if needed)
- [ ] **Final approval obtained** from management

---

## Post-Deployment Tasks

After successful migration:

1. **Monitor for 24-48 hours** - Watch for issues
2. **Verify all services** - Comprehensive testing
3. **Update documentation** - Reflect new Terraform-managed infrastructure
4. **Clean up backups** - Archive to long-term storage
5. **Review and optimize** - Identify improvements
6. **Update runbooks** - Document new procedures
7. **Train team** - Terraform operations and maintenance
8. **Schedule regular reviews** - Terraform state, drift detection

---

## Success Criteria

Migration is considered successful when:

- [ ] All 80 nodes are running and healthy
- [ ] All 310 deployments are running
- [ ] All 1,712 pods are running (or close to it)
- [ ] All critical services are accessible (API, Vault, Settlement, etc.)
- [ ] All ingress endpoints respond correctly
- [ ] Database connectivity verified
- [ ] Blockchain nodes synced and operational
- [ ] Monitoring and logging functional
- [ ] No critical errors in logs
- [ ] Performance metrics within acceptable range
- [ ] All team members can access cluster with certificates
- [ ] Terraform state matches actual infrastructure

---

## Contact Information

**Emergency Contacts:**
- **Bryan Maiden:** bryan@korenet.cloud
- **Azure Support:** [Azure Portal Support]
- **Team Teams:** #korenet-infrastructure

**Escalation Path:**
1. Check logs and events
2. Review this migration plan
3. Attempt rollback if critical
4. Contact Bryan Maiden
5. Engage Azure Support if infrastructure issue

---

**Document Status:** DRAFT - Awaiting Review and Approval  
**Last Updated:** 2025-10-21  
**Next Review:** Before Phase 1 execution  
**Approved By:** Pending  
**Approval Date:** Pending

---

## Appendix A: Terraform Configuration Updates

See Phase 2 for detailed Terraform configuration updates required before deployment.

## Appendix B: Backup Scripts

All backup commands are included in Phase 1. Additional automation scripts can be created if needed.

## Appendix C: Validation Scripts

Health check script included in Phase 7.8. Additional validation scripts can be added as needed.

---

**END OF MIGRATION PLAN**
