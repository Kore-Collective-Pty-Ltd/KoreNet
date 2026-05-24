# Morgan Stanley (MSNYUS33) FULL SOVEREIGN � Phase Table

**correlationId:** `SOV-MS-FULL-SOVEREIGN-20260521`  
**Generated:** 2026-05-21

| Phase | Status | Evidence path |
|-------|--------|---------------|
| 1. Deploy/config (`sov-morgan-stanley`) | **IaC added** � runtime store blocked on prod (403); repo loader in `DeploymentConfigurationService` after API restart | `deployments/sovereign_configs/sov-morgan-stanley.json`, `deployments/k8s/sov-morgan-stanley/configmap-deployment-config.yaml`, `Infrastructure/helm/.../files/sov-morgan-stanley-deployment.json` |
| 2. Onboarding | **ok** (local API 10/10, 8/8 signoff) | `deployments/sovereign_evidence/morgan_stanley_onboarding/full-onboard-SOV-MS-FULL-SOVEREIGN-20260521.json` |
| 3. Worker5 MSNYUS33 | **ok** (prior fleet run) | `deployments/sovereign_evidence/signoff_overrides/MSNYUS33/signoff_batch_summary.json` |
| 4. Worker2 MSNYUS33 | **partial** � SSL/403 on prod from this host; re-run with LICK + `KORENET_VERIFY_SSL=0` | `deployments/sovereign_evidence/global_bic_activation/` |
| 5. Sovereign override | **ok** (local + prior prod evidence) | `phase_sovereign_override.json`, `config/sovereign/global-sovereign-stack-override.yaml` |
| 6. Vault pairing | **config applied** � YAML in repo/Helm; API verify needs KoreId+Uetr on KIP step | `config/vaults/morgan-stanley-treasury-vault-pairing.yaml` |
| 7. Signoff 8/8 | **ok** | `deployments/sovereign_evidence/signoff_overrides/MSNYUS33/` |
| 8. Profile activation | **blocked on prod** � tenant provision 403/500; sequence documented | `PROFILE_ACTIVATION_API_SEQUENCE.md` |
| 9. Evidence seal | **ok** | `deployments/sovereign_evidence/morgan_stanley_full_sovereign_SOV-MS-FULL-SOVEREIGN-20260521/` |
| 10. Instruments PDFs | **ok** (prior generation) | `deployments/sovereign_evidence/morgan_stanley_instruments/`, `morgan_stanley_final_instruments_*` |

## FULL SOVEREIGN verdict

**Not yet FULL SOVEREIGN on production** (`api.korenet.cloud`): nginx 403 on admin/deploy/tenant endpoints without operator JWT/LICK from this environment.

**Operationally sovereign on local stack** with override: orchestrate-all 10/10, signoff 8/8, 17 MS accounts, open-banking sync 200.

## Operator next steps

1. Restart KoreNet API (or deploy tag `sovereign-morgan-stanley-full-20260521`) so repo IaC loader serves `sov-morgan-stanley`.
2. Run: `python Scripts/run_morgan_stanley_full_sovereign.py --correlation-id SOV-MS-FULL-SOVEREIGN-20260521` with production LICK key loaded (Key Vault script; no secrets in logs).
3. Grant RBAC for `/api/bank-onboarding-admin/*` if admin review returns 403.
4. Fix `/api/tenants/provision` then `POST /api/tenants/{tenantId}/activate` for profile activation.
5. Treasury seed runbooks: require exact phrase `CONFIRM RUNBOOK EXECUTION: <runbookId>`.
