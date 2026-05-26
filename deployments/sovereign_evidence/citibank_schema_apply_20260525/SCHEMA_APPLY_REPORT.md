# Citibank schema apply — SOV-CITI-SCHEMA-20260521

**Correlation:** `SOV-CITI-SCHEMA-20260521`  
**Evidence seal:** `deployments/sovereign_evidence/citibank_schema_apply_20260525/`  
**Overall:** PASS (config + API deploy + KIP verify)

## Schema / corridor / pairing inventory

| Artifact | Path | SWIFT / IDs | Status |
|----------|------|-------------|--------|
| Account profile | `config/accounts/citibank.yaml` | CITIUS33, edge-citibank-ny-eastus | Present |
| Multi-currency corridors | `config/vaults/citibank-ny-multi-currency-corridors.yaml` | CITIUS33_*_CORRIDOR, PAIR-CITIUS33-{USD,ZAR,EUR,GBP} | Present (UTF-8 fixed) |
| NY vault pairing | `config/vaults/citibank-ny-vault-pairing.yaml` | CITIBANK-NY-VAULT-PAIRING-001, hubToCorridors | Present (UTF-8 fixed) |
| Sovereign activated registry | `config/vaults/sovereign-activated-corridor-vault-pairing.yaml` | 4× CITIUS33 corridors + hub routes | Present |
| Four-bank / EPR pairings | `config/vaults/sovereign-four-bank-vault-pairing.yaml`, `emergency-payroll-sovereign-vault-pairing.yaml` | CITI corridors referenced | Present |
| Edge routes | `config/edge-routing/regional-edge-routes.json` | edge-citibank-ny-eastus, 12 routes | Present |
| Edge nginx | `config/edge-routing/nginx-edge-citibank-ny-us.conf` | US correspondent edge | Present |
| Helm ConfigMap parity | `Infrastructure/helm/korenet-umbrella/.../citibank-ny-*.yaml` | Mirrors config/ | In sync |
| API appsettings | `KoreNet.API/appsettings.json` | SOV-CITIUS33-* accounts | Present |
| Deployment config | `deployments/sovereign_configs/sov-citibank.json` | sov-citibank | **Created + POST 200** |
| K8s ConfigMap | `deployments/k8s/sov-citibank/configmap-deployment-config.yaml` | sov-citibank | **Created** |

## Applied vs already present vs blocked

| Phase | Result |
|-------|--------|
| Config / IaC (corridors, pairings, edge routes) | **Already present**; fixed Windows-1252 encoding on 2 YAML files |
| `sov-citibank` deployment config | **Applied** — POST `/api/vault/store-deployment-config` ? 200; GET after ? 200 |
| Edge artifact generator | **Applied** — `generate_sa_edge_routing_artifacts.py` after UTF-8 fix |
| Local edge/k8s deploy | **Skipped** (`--skip-edge-deploy`; use full activate when cluster allows) |
| KIP `vault-pairing-verify` | **Applied** — 200 SYNCED; `koreId=CITIUS33_USD_CORRIDOR`, `uetr=SOV-SOV-CITI-SCHEMA-20260521` |
| EF/SQL migrations | **N/A** — no Citibank-specific migration; corridor data is YAML + API |
| `DeploymentConfig/validate` | **Blocked** — 401 LICK signature (store/get succeeded) |

## Files created/updated (minimal)

- **Created:** `deployments/sovereign_configs/sov-citibank.json`
- **Created:** `deployments/k8s/sov-citibank/configmap-deployment-config.yaml`
- **Created:** `Infrastructure/helm/KoreNet-umbrella/charts/korenet-api/files/sov-citibank-deployment.json`
- **Created:** `Scripts/apply_citibank_schema.py`
- **Fixed:** `config/vaults/citibank-ny-multi-currency-corridors.yaml`, `config/vaults/citibank-ny-vault-pairing.yaml` (UTF-8)

## Operator re-run commands

```bash
# Full schema apply (API + edge artifacts; skip k8s edge deploy)
python Scripts/apply_citibank_schema.py --correlation-id SOV-CITI-SCHEMA-20260521 --skip-edge-deploy

# Include local edge alignment + corridor activation (skip-docker)
python Scripts/apply_citibank_schema.py --correlation-id SOV-CITI-SCHEMA-20260521

# Edge + corridor only
python Scripts/activate_citibank_ny_corridor.py

# Regenerate edge routing JSON/nginx/k8s manifests
python Scripts/generate_sa_edge_routing_artifacts.py

# Citi provision backfill (accounts)
python Scripts/run_citi_provision_backfill.py --correlation-id SOV-CITI-SCHEMA-20260521
```

No payment runbooks executed (AGENTS.md gate).
