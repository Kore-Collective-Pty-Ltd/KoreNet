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

- All 39 approval JSONs must be `APPROVED` (gates 1–4)
- `SERVICE_BUS_CONNECTION_STRING` for live bus publish
- `PNR_BEARER_TOKEN` or `SENTINEL_BEARER` for live PNR verify/arm
- `TEAMS_WEBHOOK_URL` for ops alerts
- PNR preflight gate on runbook-executor MCP (state=Armed, kill-switch clear)

## Related runbooks

- [RB-PNR-GOLIVE-ARM-20260612](../../../Scripts/execute_pnr_golive_arm_20260612.py) — cluster PNR arming
- `sovereign-liquidity-quorum-finalize-v1` — quorum seal via `finalize_quorum.py`
