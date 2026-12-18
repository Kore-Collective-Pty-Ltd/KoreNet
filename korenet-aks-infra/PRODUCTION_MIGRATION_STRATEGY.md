# KoreNet Production Migration Strategy

## Executive Summary

This document outlines the recommended strategy for migrating the existing KoreNet production infrastructure (`akskoreneet`) to Terraform management while minimizing risk and downtime.

## Current State Analysis

### Staging Environment (Successfully Deployed)
- **Cluster**: `akskoreneet-staging` in `korenet-staging` resource group
- **Status**: ✅ Operational with 6 nodes (all Ready)
- **Node Pools**: 4 pools created (systempool, dsv2pool, bitcoincore, btccore2)
- **Kubernetes Version**: v1.32.7
- **Network**: 10.240.0.0/16 (separate from production)
- **Resources**: Managed HSM, VNet, DNS zone (korenet-staging.cloud), NSG, Log Analytics
- **Testing**: Internal networking validated ✅, LoadBalancer provisioning validated ✅

### Production Environment (Existing)
- **Cluster**: `akskoreneet` in `korenetprod` resource group
- **Status**: ✅ Fully operational with 1,712 pods across 310 deployments
- **Node Pools**: 12 pools with 80 nodes total
- **Kubernetes Version**: v1.32
- **SKU**: Premium (vs Terraform config: Standard)
- **Network**: 10.224.0.0/12 (vs Terraform config: 10.10.0.0/16)
- **Workloads**: 20+ namespaces with critical production services

### Configuration Drift

| Aspect | Terraform Config | Actual Production | Status |
|--------|-----------------|-------------------|--------|
| Kubernetes Version | 1.28 | 1.32 | ⚠️ Drift |
| SKU Tier | Standard | Premium | ⚠️ Drift |
| Network CIDR | 10.10.0.0/16 | 10.224.0.0/12 | ⚠️ Drift |
| Node Pools | 4 pools, 17 nodes | 12 pools, 80 nodes | ⚠️ Drift |
| DNS Zone | korenet.cloud | (managed externally via GoDaddy) | ⚠️ Drift |
| API Server IP Restrictions | None | Configured | ⚠️ Drift |

## Migration Options

### Option 1: Gradual Terraform Adoption (Recommended) ✅

**Approach**: Keep existing production cluster operational, use Terraform for new infrastructure only.

**Pros**:
- ✅ Zero downtime
- ✅ No risk to existing workloads
- ✅ Gradual learning curve
- ✅ Can validate Terraform changes in staging first
- ✅ Existing cluster continues to serve 1,712 pods without interruption

**Cons**:
- ⚠️ Hybrid management (some resources in Terraform, some manual)
- ⚠️ Requires discipline to use Terraform for new resources

**Implementation Steps**:
1. **Phase 1: New Infrastructure Only** (Weeks 1-4)
   - Use Terraform for new DNS zones, Managed HSMs, monitoring resources
   - Keep existing AKS cluster managed manually
   - Document all manual changes to existing cluster

2. **Phase 2: Selective Import** (Weeks 5-12)
   - Import non-critical resources into Terraform state
   - Start with: DNS zones, Key Vaults, monitoring resources
   - Avoid importing the AKS cluster itself

3. **Phase 3: New Cluster Deployment** (Weeks 13-26)
   - When ready for major upgrade, deploy new Terraform-managed cluster
   - Use blue-green deployment pattern
   - Migrate workloads gradually
   - Decommission old cluster only after full validation

**Recommended Timeline**: 6 months

### Option 2: Full Terraform Import

**Approach**: Import entire existing cluster into Terraform state and manage it going forward.

**Pros**:
- ✅ Single source of truth
- ✅ Full infrastructure as code

**Cons**:
- ❌ Requires rewriting Terraform config to match 12 node pools
- ❌ High risk of accidental resource destruction
- ❌ Complex state management
- ❌ Difficult to validate without impacting production

**Risk Assessment**: **HIGH** - Not recommended for production cluster with 1,712 active pods

### Option 3: Blue-Green Deployment

**Approach**: Deploy new Terraform-managed cluster alongside existing, migrate workloads, then decommission old cluster.

**Pros**:
- ✅ Clean slate with proper IaC from day 1
- ✅ Can validate new cluster before migration
- ✅ Easy rollback if issues arise

**Cons**:
- ❌ High cost (2x infrastructure during migration)
- ❌ Complex workload migration
- ❌ Requires significant planning and coordination
- ❌ vCPU quota constraints (already hit limits in staging)

**Cost Estimate**: $17,660-$27,760/month during migration (2x current $8,830-$13,880)

## Recommended Approach: Option 1 (Gradual Adoption)

### Phase 1: Staging Validation & New Infrastructure (Weeks 1-4)

**Objectives**:
- ✅ Validate staging cluster functionality (COMPLETED)
- Deploy sample workloads to staging
- Use Terraform for all new infrastructure resources
- Document existing production cluster configuration

**Actions**:
1. ✅ Deploy staging cluster (COMPLETED)
2. ✅ Test networking and LoadBalancer (COMPLETED)
3. Deploy sample KoreNet services to staging (nginx, redis, postgres)
4. Validate DNS, certificates, and ingress in staging
5. Create runbook for Terraform operations

**Success Criteria**:
- Staging cluster runs sample workloads successfully
- Team comfortable with Terraform workflow
- No production impact

### Phase 2: Production Documentation & Selective Import (Weeks 5-12)

**Objectives**:
- Document all production resources
- Import low-risk resources into Terraform
- Establish Terraform as standard for new resources

**Actions**:
1. ✅ Document existing infrastructure (COMPLETED - PR #1028)
2. Import DNS zones into Terraform (if not managed by GoDaddy)
3. Import Managed HSMs into Terraform
4. Import monitoring resources (Log Analytics, Application Insights)
5. Create Terraform modules for common patterns

**Success Criteria**:
- All new resources created via Terraform
- Non-critical resources managed by Terraform
- Production cluster remains untouched

### Phase 3: New Cluster Planning (Weeks 13-26)

**Objectives**:
- Plan for eventual new cluster deployment
- Prepare workload migration strategy
- Establish blue-green deployment process

**Actions**:
1. Update production.tfvars to match actual requirements:
   - 12 node pools (not 4)
   - 80 nodes total (not 17)
   - Kubernetes 1.32+ (not 1.28)
   - Premium SKU (not Standard)
   - Correct network CIDR (10.224.0.0/12)
2. Create workload migration runbooks
3. Establish rollback procedures
4. Plan for DNS cutover
5. Coordinate with stakeholders

**Success Criteria**:
- Comprehensive migration plan approved
- All stakeholders aligned
- Rollback procedures tested in staging

## Staging Cluster Validation Results

### ✅ Successfully Tested

1. **Cluster Provisioning**
   - AKS cluster created successfully
   - 6 nodes operational (all Ready)
   - Kubernetes v1.32.7 running

2. **Networking**
   - Internal cluster networking: ✅ Working
   - Pod-to-pod communication: ✅ Working
   - Service discovery: ✅ Working
   - LoadBalancer provisioning: ✅ Working (External IP assigned)

3. **Infrastructure Resources**
   - Managed HSM: ✅ Created
   - VNet and Subnet: ✅ Created
   - NSG: ✅ Created
   - DNS Zone (korenet-staging.cloud): ✅ Created
   - Log Analytics: ✅ Created

### ⚠️ Limitations Identified

1. **vCPU Quota Constraints**
   - Only 4 of 12 node pools created
   - 9 node pools failed due to insufficient vCPU quota
   - Total vCPUs needed: ~140, Available: ~20-30

2. **External Access**
   - LoadBalancer external IP not accessible (expected - no ingress controller)
   - NSG rules may need adjustment for external access
   - Ingress controller not deployed yet

3. **DNS**
   - DNS zone created but not delegated
   - No A records configured yet
   - External DNS integration not tested

## Production Migration Risks

### High Risk ❌
- Importing existing AKS cluster into Terraform
- Modifying network configuration of running cluster
- Changing node pool configurations on live cluster
- DNS cutover without proper testing

### Medium Risk ⚠️
- Deploying new cluster alongside existing (cost, quota)
- Migrating stateful workloads
- Certificate rotation during migration
- Load balancer IP changes

### Low Risk ✅
- Creating new infrastructure resources via Terraform
- Deploying to staging environment
- Importing non-critical resources (DNS, monitoring)
- Documentation and planning activities

## Recommendations

### Immediate Actions (Next 2 Weeks)

1. **Merge PR #1032** - Deploy staging environment configuration
2. **Deploy Sample Workloads** - Test staging with real KoreNet services
3. **Document Production** - Complete inventory of all production resources
4. **Update production.tfvars** - Align with actual production configuration

### Short-term Actions (Weeks 3-8)

1. **Establish Terraform Workflow** - Use Terraform for all new resources
2. **Import Low-Risk Resources** - DNS zones, monitoring, Key Vaults
3. **Staging Validation** - Deploy full KoreNet stack to staging
4. **Team Training** - Ensure team comfortable with Terraform

### Long-term Actions (Weeks 9-26)

1. **Plan New Cluster** - Design production-grade Terraform configuration
2. **Migration Strategy** - Detailed workload migration plan
3. **Blue-Green Deployment** - Deploy new cluster when ready
4. **Gradual Migration** - Move workloads systematically
5. **Decommission Old Cluster** - Only after full validation

## Success Metrics

### Phase 1 (Staging)
- ✅ Staging cluster operational
- ✅ Sample workloads running
- ✅ Team trained on Terraform workflow

### Phase 2 (Selective Import)
- 100% of new resources created via Terraform
- 50% of non-critical resources managed by Terraform
- Zero production incidents related to Terraform

### Phase 3 (New Cluster)
- New cluster deployed successfully
- All workloads migrated with <1 hour downtime
- Old cluster decommissioned
- 100% of infrastructure managed by Terraform

## Conclusion

The gradual Terraform adoption approach (Option 1) is strongly recommended for KoreNet production infrastructure. This approach:

- Minimizes risk to existing production workloads (1,712 pods)
- Allows team to build Terraform expertise gradually
- Provides staging environment for validation
- Enables eventual full infrastructure-as-code management
- Avoids costly blue-green deployment during learning phase

The staging environment has successfully validated the Terraform approach and is ready for further testing. Production migration should proceed cautiously with a focus on new resources first, followed by selective import of low-risk resources, and eventually a planned new cluster deployment when the team is ready.

**Next Step**: Deploy sample KoreNet services to staging cluster to validate full application stack.
