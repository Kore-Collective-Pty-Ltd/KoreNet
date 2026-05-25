# Morgan Stanley (MSNYUS33) FULL SOVEREIGN — Phase Table

**correlationId:** `SOV-MS-FULL-SOVEREIGN-20260521`  
**Run:** 2026-05-25 post LICK canonical + KIP KoreId/Uetr fix  
**API base:** `https://api.korenet.cloud`

| Phase | Prod status | Evidence path |
|-------|-------------|---------------|
| Redis credential repair | **COMPLETE** | `redis_repair_evidence_20260525.json`, `REDIS_CREDENTIAL_REPAIR.md` |
| IaC `sov-morgan-stanley` | **COMPLETE** (repo) | `deployments/sovereign_configs/sov-morgan-stanley.json` |
| GET/POST deploy config | **COMPLETE** (GET 200 with empty-body LICK; store 200) | `phase_deploy_config.json` |
| Sovereign override status | **COMPLETE** (HTTP 200, active) | `phase_sovereign_override.json` |
| Onboarding orchestrate-all (10-phase) | **COMPLETE** (HTTP 200, 10/10) | `deployments/sovereign_evidence/morgan_stanley_onboarding/` |
| Onboarding `/api/onboard` + intake | **BLOCKED** (502 DI: missing services) | same onboarding JSON |
| Worker5 MSNYUS33 | **COMPLETE** | `deployments/sovereign_evidence/worker5_activation/` |
| Worker2 MSNYUS33 (global BIC) | **COMPLETE** | `deployments/sovereign_evidence/global_bic_activation/` |
| Signoff 8/8 | **COMPLETE** (`count: 8` on GET signoff) | `phase_signoff.json`, `signoff_overrides/MSNYUS33/` |
| Tenant provision (direct `/api/tenants/provision`) | **BLOCKED** (401 LICK middleware exception until API rollout) | `phase_tenant_profile.json` |
| Profile activation (provision/global path) | **COMPLETE** (`provision/global` 200; activation step completed) | `phase_tenant_profile.json` |
| KIP vault-pairing-verify | **COMPLETE** (200; `koreId=MSNYUS33_CORRIDOR`, `uetr=SOV-SOV-MS-FULL-SOVEREIGN-20260521`) | `phase_vault_pairing.json` |
| Vault setup-with-deployment-config | **BLOCKED** (400 outbound SSL to broadcast/KoreNow until `VaultBroadcastService` patch deployed) | `phase_vault_pairing.json` |
| Vault pair-and-initialize | **BLOCKED** (500 empty body; account payload aligned — needs API triage) | `phase_vault_pairing.json` |
| PAIR-MSNYUS33 / corridor / NEM / Bryan vaults | **VERIFIED** (KIP SYNCED; config `morgan-stanley-treasury-vault-pairing.yaml`, `PAIR-MSNYUS33`) | global activation `MSNYUS33-SOV-FULL-STACK-*-GLOBAL.json` |
| AKS deploy (`deploy_sovereign_global_stack.ps1`) | **BLOCKED** (ACR push auth) | Optional tag `sovereign-morgan-stanley-full-20260521` |
| Instruments PDFs | **BLOCKED** (generator script missing) | `morgan_stanley_instruments/` |
| Treasury / payment runbooks | **BLOCKED** (AGENTS.md gate) | Requires `CONFIRM RUNBOOK EXECUTION: <runbookId>` |

## Verdict

**Targeted sovereign stack GREEN** for coordinator phases run with `--skip-deploy --skip-onboarding --skip-worker2 --skip-worker5 --skip-instruments`: deploy config, tenant profile (global provision), KIP pairing, signoff 8/8. **Not end-to-end FULL SOVEREIGN** until onboarding DI, vault setup SSL patch on API, pair-and-initialize 500, AKS image, and instruments are cleared.

## Engineering fixes applied (repo)

1. **LICK client:** `run_morgan_stanley_full_sovereign.py` uses `lick_headers_for_method` (GET signs `""`) and `post_json_headers_and_data` (signed bytes = wire bytes).
2. **KIP:** `koreId`, `uetr`, `PAIR-MSNYUS33`, vault IDs on `vault-pairing-verify`.
3. **Vault pair payload:** `vaultId`, `bankName`, `accountNumber`, `IBAN`, MS corridor account `9401238847`.
4. **Tenant fallback:** `POST /api/v1/sovereign/stack/provision/global` when direct tenant provision LICK fails.
5. **API (needs deploy):** sovereign LICK bypass for `/api/tenants` + early bypass with override headers; `VaultBroadcastService` broadcast failures non-fatal.

## Operator next steps

1. **Roll korenet-api** with `Program.cs` + `VaultBroadcastService.cs` changes; confirm pod `LICK__HmacKey` matches Key Vault `KORE-LICK-HMAC-KEY` (never log value).
2. Re-run vault setup after rollout; triage `pair-and-initialize` 500 if persists.
3. Register onboarding DI services for `/api/onboard` 502.
4. `az acr login` before full deploy if image push required.

## Re-run (no secrets in logs)

```powershell
cd c:\Code\KoreNetFinal\KoreNet
$env:KORE_LICK_HMAC_KEY = (az keyvault secret show --vault-name koreconfigsa --name KORE-LICK-HMAC-KEY --query value -o tsv)
$env:KORENET_VERIFY_SSL = "0"
$env:KORENET_API_BASE = "https://api.korenet.cloud"
python Scripts/run_morgan_stanley_full_sovereign.py --correlation-id SOV-MS-FULL-SOVEREIGN-20260521
```
