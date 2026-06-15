# Sovereign Liquidity Production Deploy Runbook

**Runbook ID:** `sovereign-liquidity-production-deploy-v1`  
**Config:** `config/runbooks/sovereign-liquidity-production-deploy-v1.yaml`  
**Executor:** `Scripts/execute_sovereign_liquidity_production_deploy_v1.py`

## Confirmation phrases

| Action | Phrase |
| --- | --- |
| Production deploy (dry-run default) | `CONFIRM RUNBOOK EXECUTION: sovereign-liquidity-production-deploy-v1` |
| Live execute | Same phrase + `--execute` |
| Live PNR cluster arming (separate runbook) | `CONFIRM RUNBOOK EXECUTION: RB-PNR-GOLIVE-ARM-20260612` |
| Quorum finalize / seal | `CONFIRM RUNBOOK EXECUTION: sovereign-liquidity-quorum-finalize-v1` |

## Phases

| Phase | Name | Script / integration |
| --- | --- | --- |
| 0 | Preflight | Evidence dirs + deployment JSON |
| 1 | Address registry | `wire_address_registry.py` |
| 2 | Evidence implement | `implement_evidence_stubs.py` |
| 3 | Sovereign stack | Omega777, Godmode, LIFE, Eternal, Genesis, Satoshi |
| 4 | ALIE | `Common.Fabric.ALIE` objective registration |
| 5 | PNR arming | `pnr_arming.py` ? `go-live-arming-v1.json`, `pnr-preflight-v1.json` |
| 6 | Pool seed | `pools/production-seed-v1.json` |
| 7 | Bridge arm | `bridges/go-live-bridge-arm-v1.json` |
| 8 | PNR verify | GET `/api/v1/pnr/go-live/status` |
| 9 | Platform wiring | `platform_wiring.py` (Service Bus, Event Hub, fleet, Teams) |
| 10 | SPENDABLE gates | `spendable_gates.py` |

## Dry-run

```bash
python Scripts/execute_sovereign_liquidity_production_deploy_v1.py --dry-run --skip-alie-live
```

## Live execute blockers

- All 39 approval JSONs must be `APPROVED` (gates 1�4)
- `SERVICE_BUS_CONNECTION_STRING` for live bus publish
- `SENTINEL_BEARER` (Key Vault `SENTINEL-BEARER`) or `PNR_BEARER_TOKEN` for live PNR verify/arm
- `TEAMS_WEBHOOK_URL` for ops alerts (optional but recommended)
- PNR preflight gate on runbook-executor MCP (state=Armed, kill-switch clear)

## Live PNR arm (`armPnrLive`)

Phase 5 can POST `/api/v1/pnr/go-live/arm` when `--execute` and `armPnrLive=true`. Phase 8 re-verifies with the same bearer via `korenet_infrastructure.runbook.http_auth`.

KoreOps.PNR.Module (`PnrSentinelAuthAttribute`) accepts:

- `Authorization: Bearer <SENTINEL_BEARER>`
- `X-API-Key: <CRM_API_KEY>`
- JWT with claim `permission=sentinel.admin`

### Operator live execute (PowerShell)

```powershell
cd C:\Code\KoreNetFinal\KoreNet
. .\docs\treasury\sovereign-liquidity\scripts\load_phase9_env.ps1
@("SERVICE_BUS_CONNECTION_STRING","TEAMS_WEBHOOK_URL","SENTINEL_BEARER") | ForEach-Object { "{0}: {1}" -f $_, ($(if (Get-Item -Path "Env:$_" -ErrorAction SilentlyContinue) { "set" } else { "MISSING" })) }
$env:KORENET_RUNBOOK_PARAMETERS = '{"armPnrLive":true,"skipAlieLive":true}'
python Scripts/execute_sovereign_liquidity_production_deploy_v1.py --execute --arm-pnr-live --skip-alie-live --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: sovereign-liquidity-production-deploy-v1"
```

Shorthand: `$env:KORENET_ARM_PNR_LIVE = "true"` plus `--arm-pnr-live`.

Manual bearer (if loaders cannot reach Key Vault):

```powershell
$env:SENTINEL_BEARER = az keyvault secret show --vault-name koreconfigsa --name SENTINEL-BEARER --query value -o tsv
$env:PNR_BEARER_TOKEN = $env:SENTINEL_BEARER
```

## Phase 9 � platform wiring environment

Phase 9 runs `docs/treasury/sovereign-liquidity/scripts/platform_wiring.py`, which reads these **exact** environment variable names:

| Variable | Required | Purpose |
| --- | --- | --- |
| `SERVICE_BUS_CONNECTION_STRING` | Live execute | Service Bus publish + `sentinel-events` fleet heartbeat |
| `KORENET_EVENTHUB_CONNECTION_STRING` | Optional | Event Hub telemetry (`KORENET_EVENTHUB_NAME` hub) |
| `KORENET_EVENTHUB_NAME` | Optional | Event Hub name (default `korenet-infrastructure-errors`) |
| `TEAMS_WEBHOOK_URL` | Optional | Ops Teams adaptive-card alert |
| `KORENET_API_BASE` | Optional | Fleet HTTP heartbeat URL (default `https://api.korenet.cloud`) |

Key Vault (`koreconfigsa`) secret names:

| Env var | AKV secret |
| --- | --- |
| `SERVICE_BUS_CONNECTION_STRING` | `ServiceBus-ConnectionString` |
| `KORENET_EVENTHUB_CONNECTION_STRING` | `EVENTHUB-CONNECTION-STRING` |
| `TEAMS_WEBHOOK_URL` | `teams-webhook-url` (`koreconfigsa` or `korenet-kv`) |
| `SENTINEL_BEARER` | `SENTINEL-BEARER` (`koreconfigsa`) |
| `PNR_BEARER_TOKEN` | alias of `SENTINEL-BEARER` |

Azure resources (from fleet wiring): Service Bus namespace `korenet-bond-servicebus` (`sentinel-events` topic), Event Hub namespace `korenet-eventhub-ns`, API `https://api.korenet.cloud`.

### Operator setup (Windows PowerShell)

**Option A � helper script (recommended):**

```powershell
cd C:\Code\KoreNetFinal\KoreNet
. .\docs\treasury\sovereign-liquidity\scripts\load_phase9_env.ps1
# loads Phase 9 + PNR auth (calls load_pnr_env.ps1)
# Optional: copy example and fill locally (gitignored)
Copy-Item docs\treasury\sovereign-liquidity\scripts\.env.phase9.example docs\treasury\sovereign-liquidity\scripts\.env.phase9
. .\docs\treasury\sovereign-liquidity\scripts\load_phase9_env.ps1
```

**Option B � manual `az` fetch (current session only):**

```powershell
$vault = "koreconfigsa"
$env:KORENET_API_BASE = "https://api.korenet.cloud"
$env:KORENET_EVENTHUB_NAME = "korenet-infrastructure-errors"
$env:SERVICE_BUS_CONNECTION_STRING = az keyvault secret show --vault-name $vault --name ServiceBus-ConnectionString --query value -o tsv
$env:KORENET_EVENTHUB_CONNECTION_STRING = az keyvault secret show --vault-name $vault --name EVENTHUB-CONNECTION-STRING --query value -o tsv
$env:TEAMS_WEBHOOK_URL = az keyvault secret show --vault-name korenet-kv --name teams-webhook-url --query value -o tsv
$env:SENTINEL_BEARER = az keyvault secret show --vault-name $vault --name SENTINEL-BEARER --query value -o tsv
```

Verify (no secret values printed):

```powershell
@("KORENET_API_BASE","SERVICE_BUS_CONNECTION_STRING","KORENET_EVENTHUB_CONNECTION_STRING","TEAMS_WEBHOOK_URL") |
  ForEach-Object { "{0}: {1}" -f $_, ($(if ($env:$_) { "set" } else { "MISSING" })) }
```

Example files: `config/sovereign-liquidity/phase9-platform.env.example`, `docs/treasury/sovereign-liquidity/scripts/.env.phase9.example`, runbook `secretSources` in `config/runbooks/sovereign-liquidity-production-deploy-v1.yaml`.

## Related runbooks

- [RB-PNR-GOLIVE-ARM-20260612](../../../Scripts/execute_pnr_golive_arm_20260612.py) � cluster PNR arming
- `sovereign-liquidity-quorum-finalize-v1` � quorum seal via `finalize_quorum.py`
