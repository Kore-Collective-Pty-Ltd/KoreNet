# Pilot region plan summary

Captured for review before any live `terraform apply`.

## Region: `southafricanorth`

**Sponsorship subscription**: `5ebb02ce-71f3-409b-91d3-e33bd7352b03`

**Service Principal**: `ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288`
(object id `555cfef1-9469-4c5a-87b2-d50fa89f876a`, Owner on the subscription)

### Region-platform (Plan: 19 to add)

| # | Resource | Address |
|---|---|---|
| 1 | Resource Group | `azurerm_resource_group.this` (`rg-korenet-banks-southafricanorth`) |
| 2 | Virtual Network | `azurerm_virtual_network.this` (`vnet-korenet-banks-southafricanorth`, 10.50.0.0/16) |
| 3 | Subnet — AKS | `azurerm_subnet.aks` (10.50.0.0/22) |
| 4 | Subnet — PG delegated | `azurerm_subnet.pg` (10.50.4.0/26) |
| 5 | Subnet — KV PE | `azurerm_subnet.kv_pe` (10.50.5.0/28) |
| 6 | Subnet — ACR PE | `azurerm_subnet.acr_pe` (10.50.5.16/28) |
| 7 | Private DNS Zone — PG | `azurerm_private_dns_zone.pg` |
| 8 | Private DNS Zone — KV | `azurerm_private_dns_zone.kv` (privatelink.vaultcore.azure.net) |
| 9 | Private DNS Zone Link — PG | `azurerm_private_dns_zone_virtual_network_link.pg` |
| 10 | Private DNS Zone Link — KV | `azurerm_private_dns_zone_virtual_network_link.kv` |
| 11 | Key Vault Premium (HSM) | `azurerm_key_vault.this` (`kv-southafricanorth-<rand>`, premium, purge protection on, RBAC) |
| 12 | Key Vault Private Endpoint | `azurerm_private_endpoint.kv` |
| 13 | RBAC — Key Vault Administrator | `azurerm_role_assignment.kv_admin_self` (Terraform SP) |
| 14 | Random — KV name suffix | `random_string.kv_suffix` |
| 15 | Random — PG admin password | `random_password.pg_admin` |
| 16 | PostgreSQL Flexible Server | `azurerm_postgresql_flexible_server.this` (`psql-korenet-banks-southafricanorth`, GP_Standard_D2s_v3, PG 16, ZoneRedundant HA, AAD + password auth, geo-redundant backup, private delegated subnet) |
| 17 | KV Secret — PG admin password | `azurerm_key_vault_secret.pg_admin_password` |
| 18 | AKS Cluster | `azurerm_kubernetes_cluster.this` (`aks-korenet-banks-southafricanorth`, K8s 1.30, Standard tier, SystemAssigned identity, OIDC + Workload Identity, Azure CNI + Calico, AAD RBAC, system pool 2–6 × Standard_D4s_v5 across zones 1/2/3) |
| 19 | AKS Node Pool — banks | `azurerm_kubernetes_cluster_node_pool.banks` (workload pool, 2–6 × Standard_D4s_v5) |

### Bank-tenants shard (per ~1000 banks)

For each shard the `bank-tenants-root` instantiates the `bank-tenant` module
once per bank, producing **3 cloud resources + 1 local manifest per bank**:

- `postgresql_role.bank` — per-bank PostgreSQL login role
- `postgresql_database.bank` — per-bank PostgreSQL database (owner = bank role)
- `azurerm_key_vault_secret.pg_role_password` — per-bank PG password in regional KV
- `azurerm_key_vault_key.bank_signing` — per-bank RSA-HSM 4096 signing key
- `local_file.k8s_namespace` — Kubernetes namespace manifest (applied by deploy
  script via `kubectl apply -f`, not Terraform state)

Plus one `random_password.pg_role` resource per bank.

The southafricanorth shard contains **312 banks** in shard-0000.

## Global plan footprint (full rollout)

From `Infrastructure/banks/terraform/inputs/summary.json`:

| Azure region | Banks | Shards (size 1000) | Resources (region-platform + tenants) |
|---|---:|---:|---:|
| eastus | 22,857 | 23 | 19 + ~91,500 |
| germanywestcentral | 8,460 | 9 | 19 + ~33,800 |
| eastasia | 4,170 | 5 | 19 + ~16,700 |
| centralindia | 2,183 | 3 | 19 + ~8,700 |
| japaneast | 1,550 | 2 | 19 + ~6,200 |
| polandcentral | 1,327 | 2 | 19 + ~5,300 |
| brazilsouth | 1,230 | 2 | 19 + ~4,900 |
| uksouth | 900 | 1 | 19 + ~3,600 |
| francecentral | 736 | 1 | 19 + ~2,950 |
| italynorth | 685 | 1 | 19 + ~2,750 |
| uaenorth | 584 | 1 | 19 + ~2,350 |
| southeastasia | 470 | 1 | 19 + ~1,900 |
| southafricanorth | 312 | 1 | 19 + ~1,250 |
| westeurope | 300 | 1 | 19 + ~1,200 |
| spaincentral | 230 | 1 | 19 + ~920 |
| centralus | 201 | 1 | 19 + ~800 |
| australiaeast | 147 | 1 | 19 + ~590 |
| switzerlandnorth | 132 | 1 | 19 + ~530 |
| northeurope | 118 | 1 | 19 + ~470 |
| canadacentral | 85 | 1 | 19 + ~340 |
| koreacentral | 77 | 1 | 19 + ~310 |
| swedencentral | 50 | 1 | 19 + ~200 |
| norwayeast | 35 | 1 | 19 + ~140 |
| israelcentral | 23 | 1 | 19 + ~95 |
| qatarcentral | 16 | 1 | 19 + ~65 |
| **Total** | **46,878** | **64** | **475 + ~187,512** |

All 25 Azure regions cover every BIC jurisdiction present in
`BicDirectoryRegistry.CountryDirectory` (180 countries / 8 BIC regions).
Country-to-region routing is enumerated in
`tools/BicDirectoryDump/Program.cs::CountryToAzureRegion`.

## Required Azure quota lifts before global rollout

Sponsorship subscriptions ship with reduced regional quotas. The pilot fits
inside default quota, but global rollout will require quota increases for:

- **Compute vCPUs per region** — Standard_DSv5 family, ≥ 24 vCPUs/region for
  AKS + ≥ 4 vCPUs/region for PG (GP_Standard_D2s_v3 + ZoneRedundant standby).
- **Public IPs per region** — 1 standard LB / region.
- **Key Vault keys per vault** — default 10,000 keys per KV is sufficient
  per region except `eastus` (22,857 banks). For `eastus` we shard signing
  keys across multiple KVs or request a soft limit increase to 25,000.
- **PostgreSQL Flexible Server databases per server** — for `eastus` we need
  to provision a server farm (or move the largest shards to GP_Standard_D8s_v3
  with 4 servers) since one server caps near ~5,000 databases for performance.

The driver script (`scripts/deploy_global.sh`) iterates regions in size order
(smallest first) so the operator can observe quota / cost behaviour before
hitting the high-volume regions.

## AGENTS.md confirmation gate

`scripts/deploy_global.sh` refuses to call `terraform apply` unless the human
operator sets:

```
export KORENET_CONFIRM_RUNBOOK_PHRASE="CONFIRM RUNBOOK EXECUTION: korenet-global-aks-bootstrap-v1"
```

(Phrase per `AGENTS.md` confirmation gate protocol.)
