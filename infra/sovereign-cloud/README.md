# KoreNet Sovereign Cloud (foundation capability #10)

Production Infrastructure-as-Code for the KoreNet Sovereign Cloud trusted
execution environment. Two equivalent implementations:

- **`bicep/`** — Azure-native (validated with `az bicep build`). Primary path.
- **`terraform/`** — portable / multi-cloud-federation path.

Both provision one **sovereign-region stack**; deploy once per region and front
globally with Azure Front Door / Traffic Manager for multi-region resilience.

## What it provisions

| Resource | Purpose | Sovereign posture |
|---|---|---|
| Log Analytics + App Insights | Observability | resource-permission scoped |
| Container Registry (Premium) | Images | **geo-replicated**, no admin creds, Notary trust |
| Key Vault | Secrets | RBAC-only, purge protection, 90-day soft-delete |
| Service Bus (Premium) | Event fabric + doctrine `korenet-*-errors` topics | zone-redundant, dup-detection |
| Event Hub + Event Grid | High-volume streams + fan-out | zone-redundant |
| Redis (TLS-only) | Short-term memory backend | non-SSL port disabled |
| PostgreSQL Flexible Server | Durable state | **Entra-only (passwordless)**, geo-redundant backup, zone-redundant HA |
| Azure OpenAI | Chat + embeddings | **local auth disabled** (Entra only), text-embedding-3-large + gpt-4o |
| AKS | Workloads | Workload Identity, OIDC, Azure RBAC, local accounts disabled, Cilium, AzureLinux |
| Policy assignment | **Data residency** | built-in "Allowed locations" → deny outside sovereign regions |

Zero-Trust by construction: no admin passwords, no local auth, no API keys —
Entra + Workload Identity everywhere; secrets live only in Key Vault.

## Bicep

```powershell
cd infra/sovereign-cloud/bicep
az bicep build --file main.bicep            # validate (compiles the whole tree)
# edit main.bicepparam (Entra admin object id + name), then:
az deployment group create -g <rg> -f main.bicep -p main.bicepparam
```

## Terraform

```powershell
cd infra/sovereign-cloud/terraform
cp prod.tfvars.example prod.tfvars          # fill in tenant + admin group ids
terraform init
terraform plan  -var-file=prod.tfvars
terraform apply -var-file=prod.tfvars
```

## Multi-region resilience
- Deploy the stack per sovereign region (e.g. `southafricanorth` + `southafricawest`).
- ACR is geo-replicated; Postgres uses geo-redundant backup for cross-region DR.
- Add Azure Front Door / Traffic Manager (global scope) to route + failover.
- Data-residency policy denies any resource created outside `allowed_locations`.
