# Morgan Stanley (MSNYUS33) - Full Bank Activation, Sovereign Activation & Online Banking

Operator guide for **Morgan Stanley Bank, N.A.** (`MSNYUS33`). This document contains **secret names and environment variable names only** - never paste secret values into tickets, guides, or chat.

| Field | Value |
|-------|-------|
| SWIFT/BIC | `MSNYUS33` |
| Corridor | `MSNYUS33_CORRIDOR` |
| Application ID | `BANK-ONBOARD-MSNYUS33` |
| Deployment config ID | `sov-morgan-stanley` |
| Primary treasury account | `9401238847` |
| Online banking portal | https://morganstanley.bank.korenet.cloud |
| API base (production) | https://api.korenet.cloud |
| Vault pairing manifest | `config/vaults/morgan-stanley-treasury-vault-pairing.yaml` |

---

## Activation phase summary

| Phase | Status | Evidence / notes |
|-------|--------|------------------|
| IaC: `sov-morgan-stanley.json` + K8s ConfigMap | **COMPLETE** (repo) | `deployments/sovereign_configs/sov-morgan-stanley.json`, `deployments/k8s/sov-morgan-stanley/` |
| Integration signoff **8/8** | **COMPLETE** (evidence) | `deployments/sovereign_evidence/signoff_overrides/MSNYUS33/` |
| Fleet approval 8/8 | **COMPLETE** | `deployments/sovereign_evidence/fleet_all_bank_approvals_20260521183449.json` |
| Integration certificate | **COMPLETE** | `deployments/sovereign_evidence/integration_certificates/MSNYUS33/` |
| Local API onboarding (10/10 phases, 8/8 signoff) | **COMPLETE** | `deployments/sovereign_evidence/morgan_stanley_onboarding/full-onboard-SOV-MS-ONBOARD-20260521.json` (`apiBase` `http://127.0.0.1:18080`) |
| Production API activation (deployConfig, tenant, vault) | **OPERATOR-PENDING** | nginx **403** on `https://api.korenet.cloud` from operator workstation (2026-05-21) |
| AKS image rollout (`deploy_sovereign_global_stack.ps1`) | **OPERATOR-PENDING** | Requires `az login`, `kubectl`, Docker/ACR |
| Profile / tenant activation (`profileActivation`) | **OPERATOR-PENDING** | `POST /api/tenants/provision` ? `POST /api/tenants/{tenantId}/activate` |
| Online banking portal go-live check | **OPERATOR-PENDING** | Verify portal URL + credentials bundle in Key Vault |
| Treasury instrument runbooks | **BLOCKED** (payments gate) | Requires `CONFIRM RUNBOOK EXECUTION: <runbookId>` per AGENTS.md |

Sealed run evidence: `deployments/sovereign_evidence/morgan_stanley_full_activation_seal_20260521.json`

---

## Prerequisites

1. **Azure CLI** logged in with rights to Key Vault `koreconfigsa` and AKS cluster `akskorenee-korenetprod`.
2. **kubectl** context pointing at production KoreNet API namespace (`default`).
3. **Python 3.11+** with repo dependencies (`requests`, `PyJWT`, `azure-identity`, `azure-keyvault-secrets`).
4. Clone at `c:\Code\KoreNetFinal\KoreNet` (or your operator path).
5. **Correlation ID** for every operational call (example: `SOV-MS-FULL-ACTIVATION-20260521`).

### Environment variables (names only)

| Variable | Purpose |
|----------|---------|
| `Azure_Service_Principal` | JSON with `tenantId`, `clientId`, `clientSecret` for KV fetch |
| `KORE_LICK_HMAC_KEY` | LICK HMAC signing (or auto-fetch via `fetch_lick_key_from_azure_kv.py`) |
| `LICK_HMAC_KEY` / `UNIVERSAL_LICK_HMAC_KEY` | Alternate LICK env aliases |
| `KORENET_ONBOARDING_SIGNING_SECRET` | Onboarding intake signature |
| `KORENET_JWT_SECRET` / `JWT_SECRET` / `JWT_SECRET_KEY` | Superadmin JWT generation |
| `KORENET_JWT_TOKEN` | Pre-generated bearer (optional) |
| `KORENET_API_BASE` | API host (default `https://api.korenet.cloud`) |
| `KORENET_VERIFY_SSL` | Set `0` only when fixing TLS mismatch in lab (not for prod steady-state) |
| `KORENET_SKIP_DEPLOY` | `1` to skip AKS rollout in scripts |
| `KORENET_SOVEREIGN_STACK_OVERRIDE` | `1` to arm sovereign override locally |
| `KORE_TREASURY_BANKING_ID` | Treasury internet banking user id (from credential bundle) |
| `KORE_PERSONAL_TREASURY_BANKING_ID` | Personal treasury banking user id |

### Key Vault (`https://koreconfigsa.vault.azure.net/`) - secret **names** only

| Secret name | Use |
|-------------|-----|
| `KORE-LICK-HMAC-KEY` | Universal LICK HMAC |
| `KORENET-JWT-SECRET` / `JWT-SECRET` | JWT signing (if configured in KV) |
| `SOVEREIGN-SOV-MSNYUS33-9401238847-API-KEY-ID` | Bank API key id |
| `SOVEREIGN-SOV-MSNYUS33-9401238847-API-SECRET` | Bank API secret |
| `SOVEREIGN-SOV-MSNYUS33-9401238847-CLIENT-ID` | OAuth client id |
| `SOVEREIGN-SOV-MSNYUS33-9401238847-CLIENT-SECRET` | OAuth client secret |
| `MSNYUS33-PORTAL-LOGIN-SOV-MSNYUS33-9401238847` | Portal login credential bundle |
| `MSNYUS33-TREASURY-API-SOV-MSNYUS33-9401238847` | Treasury integration API |
| `Redis-ConnectionString` | **Azure Cache for Redis** (`korenet-redis.redis.cache.windows.net`) — not MS banking |

Retrieve LICK key (exports env var name only):

```powershell
cd c:\Code\KoreNetFinal\KoreNet
# Requires Azure_Service_Principal JSON in environment - values from KV, not documented here
python fetch_lick_key_from_azure_kv.py
# Output line: export KORE_LICK_HMAC_KEY='...'  ? set in session without logging value
```

---

## Step 1 - Azure login and cluster context

```powershell
az login
az account set --subscription "<SUBSCRIPTION_ID>"
az aks get-credentials --resource-group "<RG_NAME>" --name akskorenee-korenetprod
kubectl config current-context
kubectl get deployment korenet-api -n default -o jsonpath="{.spec.template.spec.containers[0].image}"
```

Confirm sovereign override env on deployment:

```powershell
kubectl get deployment korenet-api -n default -o jsonpath="{range .spec.template.spec.containers[0].env[*]}{.name}{'\n'}{end}" |
  Select-String "SOVEREIGN|OVERRIDE"
```

Expected names include `KORENET_SOVEREIGN_STACK_OVERRIDE_ENABLED`, `KORENET_QUANTUM_SOVEREIGN_OVERRIDE_ENABLED`, `KORENET_MTLS_SUPERADMIN_OVERRIDE_ENABLED`.

---

## Step 2 - Load JWT and LICK (no secrets in logs)

```powershell
cd c:\Code\KoreNetFinal\KoreNet
$env:KORENET_API_BASE = "https://api.korenet.cloud"
$env:CorrelationId = "SOV-MS-FULL-ACTIVATION-20260521"   # use your run id

# LICK - from KV fetch or pre-set KORE_LICK_HMAC_KEY
python fetch_lick_key_from_azure_kv.py | ForEach-Object {
  if ($_ -match '^export KORE_LICK_HMAC_KEY=') { Invoke-Expression $_ }
}

# JWT - writes token to stdout; redirect carefully, do not paste in tickets
$token = python -c "from generate_superadmin_jwt_token import generate_superadmin_jwt_token; print(generate_superadmin_jwt_token())"
$env:KORENET_JWT_TOKEN = $token
```

---

## Step 3 - Verify sovereign override (API)

Headers required on all sovereign activation calls:

- `Authorization: Bearer <JWT>`
- `X-Correlation-Id: <CORRELATION_ID>`
- `X-KoreNet-Sovereign-Override: 1`
- `X-KoreNet-Quantum-Sovereign-Override: 1`
- `X-KoreNet-Mtls-Superadmin-Override: 1`
- `X-Sovereign-Stack-Override: 1`
- LICK headers from `Scripts/korenet_lick_client.py` (`X-Lick-Timestamp`, `X-Lick-Signature`, �)

**PowerShell** (replace `<JWT>`, `<CORRELATION_ID>`, `<LICK_TS>`, `<LICK_SIG>`):

```powershell
$headers = @{
  Authorization           = "Bearer <JWT>"
  "Content-Type"          = "application/json"
  "X-Correlation-Id"      = "<CORRELATION_ID>"
  "X-KoreNet-Sovereign-Override" = "1"
  "X-KoreNet-Quantum-Sovereign-Override" = "1"
  "X-KoreNet-Mtls-Superadmin-Override" = "1"
  "X-Sovereign-Stack-Override" = "1"
  "X-Lick-Timestamp"      = "<LICK_TS>"
  "X-Lick-Signature"      = "<LICK_SIG>"
}
Invoke-RestMethod -Uri "$env:KORENET_API_BASE/api/v1/orchestrator/global/sovereign-override/status" -Headers $headers
```

**curl** (placeholders):

```bash
curl -sS "$KORENET_API_BASE/api/v1/orchestrator/global/sovereign-override/status" \
  -H "Authorization: Bearer <JWT>" \
  -H "X-Correlation-Id: <CORRELATION_ID>" \
  -H "X-KoreNet-Sovereign-Override: 1" \
  -H "X-KoreNet-Quantum-Sovereign-Override: 1" \
  -H "X-KoreNet-Mtls-Superadmin-Override: 1" \
  -H "X-Sovereign-Stack-Override: 1" \
  -H "X-Lick-Timestamp: <LICK_TS>" \
  -H "X-Lick-Signature: <LICK_SIG>"
```

Expect `"active": true` when override is armed.

---

## Step 4 - Register deployment config `sov-morgan-stanley`

Apply K8s ConfigMap (idempotent):

```powershell
kubectl apply -f deployments/k8s/sov-morgan-stanley/configmap-deployment-config.yaml
```

Register via API (body from `deployments/sovereign_configs/sov-morgan-stanley.json`):

```powershell
$config = Get-Content deployments/sovereign_configs/sov-morgan-stanley.json -Raw | ConvertFrom-Json
# POST $env:KORENET_API_BASE/api/vault/store-deployment-config with $config and sovereign headers
# POST $env:KORENET_API_BASE/api/DeploymentConfig/validate
# GET  $env:KORENET_API_BASE/api/DeploymentConfig/sov-morgan-stanley
```

---

## Step 5 - Full onboarding script (skip AKS deploy first)

Safe operator sequence - **no cluster rollout**:

```powershell
cd c:\Code\KoreNetFinal\KoreNet
$env:KORENET_SKIP_DEPLOY = "1"
$env:KORENET_VERIFY_SSL = "0"   # only if TLS hostname mismatch in lab; fix cert in prod

python Scripts/run_morgan_stanley_onboarding.py `
  --skip-deploy `
  --correlation-id "SOV-MS-FULL-ACTIVATION-20260521"
```

Evidence: `deployments/sovereign_evidence/morgan_stanley_onboarding/full-onboard-<correlationId>.json`

Success criteria:

- `institutionalSubmit` / `intakeApply` HTTP 200
- `orchestratePhasesOk` / `orchestratePhasesTotal` ? `10/10`
- `signoffSatisfiedCount` ? `8/8`
- `openBankingSync` HTTP 200
- `blockers` empty array

**Reference local green run:** `full-onboard-SOV-MS-ONBOARD-20260521.json` (against `http://127.0.0.1:18080`).

---

## Step 6 - Worker pipelines (optional refresh)

```powershell
# Worker 5 - Wise / Revolut / Morgan Stanley corridor seed
python Scripts/run_worker5_wise_revolut_morgan_stanley.py `
  --correlation-prefix "SOV-MS-FULL-ACTIVATION-20260521" `
  --swift MSNYUS33 --skip-deploy

# Worker 2 - Global BIC USD batch (MSNYUS33 first)
python Scripts/run_global_bic_worker2_activation.py `
  --correlation-prefix "SOV-MS-FULL-ACTIVATION-20260521" `
  --swift MSNYUS33 --skip-deploy
```

Evidence directories:

- `deployments/sovereign_evidence/worker5_activation/MSNYUS33/`
- `deployments/sovereign_evidence/global_bic_activation/MSNYUS33/`

---

## Step 7 - Full sovereign orchestrator (all phases, skip deploy)

```powershell
python Scripts/run_morgan_stanley_full_sovereign.py `
  --skip-deploy `
  --skip-instruments `
  --correlation-id "SOV-MS-FULL-SOVEREIGN-20260521-OP"
```

Evidence: `deployments/sovereign_evidence/morgan_stanley_full_sovereign_<correlationId>/full_sovereign_report.json`

---

## Step 8 - Production AKS deploy (operator-only)

When API routes return **200** (not nginx 403), roll out sovereign stack image:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File Scripts/deploy_sovereign_global_stack.ps1 `
  -Tag "sovereign-morgan-stanley-full-20260521"
```

This builds/pushes `korenetsacr.azurecr.io/korenet-api:<Tag>` and sets sovereign override env on `korenet-api`.

---

## Step 9 - Vault deploy and pairing

1. Ensure `sov-morgan-stanley` deployment config is stored (Step 4).
2. Pair vaults per `config/vaults/morgan-stanley-treasury-vault-pairing.yaml`:

| Vault ID | Role |
|----------|------|
| `MSNYUS33_CORRIDOR` | International corridor |
| `VAULT-NEM-MSNYUS33-TREASURY` | NEM corporate treasury |
| `VAULT-BRYAN-MAIDEN-MSNYUS33-PERSONAL` | Personal treasury |

API sequence (signed POSTs):

```
POST /api/vault/setup-with-deployment-config
POST /api/VaultPairing/pair-and-initialize
POST /api/v1/kip/vault-pairing-verify
GET  /api/accounts/entity/MSNYUS33_CORRIDOR/positions
```

---

## Step 10 - Open banking sync

LICK-signed body POST:

```json
{ "bankSwift": "MSNYUS33" }
```

```
POST /api/open-banking/sync/accounts
GET  /api/v1/open-banking/institution/MSNYUS33/accounts
GET  /api/v1/BankBridge/accounts/9401238847/details
```

Expect `totalAccounts` > 0 and treasury account `SOV-MSNYUS33-9401238847` present after successful local run.

---

## Step 11 - Profile and tenant activation (online banking backend)

1. `POST /api/tenants/provision`  
   Body: `{ "applicationId": "BANK-ONBOARD-MSNYUS33", "bankSlug": "morgan-stanley", "customDomain": "morgan-stanley.korenet.cloud" }`
2. `POST /api/tenants/{tenantId}/activate`
3. Confirm onboarding step `ActivateTenant` completed in enhanced orchestration (`/api/onboard/enhanced/orchestration/initiate`).
4. `POST /api/onboard` with `internetBanking: true`, `treasuryManagement: true`, `openBankingApi: true` (see `Scripts/run_morgan_stanley_onboarding.py` institutional body).

**profileActivation check:** satisfied when `tenantActivate` returns OK and signoff gate `admin_approval` + `credential_provisioning` are complete.

---

## Step 12 - Online banking portal (operator walkthrough)

| Step | Action |
|------|--------|
| 1 | Open https://morganstanley.bank.korenet.cloud |
| 2 | Confirm TLS certificate valid for `*.bank.korenet.cloud` (or dedicated ingress host) |
| 3 | Load portal login bundle from Key Vault secret `MSNYUS33-PORTAL-LOGIN-SOV-MSNYUS33-9401238847` (inject at runtime only) |
| 4 | Map `KORE_TREASURY_BANKING_ID` / `KORE_PERSONAL_TREASURY_BANKING_ID` on API pods if account properties require env binding |
| 5 | Verify account list shows MS corridor accounts (15 accounts in local evidence) |
| 6 | Optional: request RM/BO welcome - `python Scripts/request_morgan_stanley_rm_bo_welcome.py --correlation-id <ID>` |

Bank profile reference: `config/banks/morgan-stanley.yaml` (`sovereignPortal.internetBankingUrl`).

---

## Step 13 - Verify signoff 8/8

```powershell
# GET signoff status
# $env:KORENET_API_BASE/api/v1/sovereign/signoff/MSNYUS33

# Or inspect offline evidence
Get-Content deployments/sovereign_evidence/signoff_overrides/MSNYUS33/signoff_batch_summary.json |
  ConvertFrom-Json | Select-Object ok8of8, gatesSignedCount, signoffCount, allHumanSigned
```

Required gates: `bank_operations`, `bank_signatories`, `regulatory_sarb`, `korenet_treasury_process_ack`, `admin_approval`, `ceo_cfo_quorum`, `four_signatory`, `bank_officers_2ofn`.

Integration certificate: `deployments/sovereign_evidence/integration_certificates/MSNYUS33/integration_certificate.json` (`ok8of8: true`).

---

## Step 14 - Payments and treasury runbooks (gated)

Instrument seeding and treasury execution require the **exact** AGENTS.md phrase:

```
CONFIRM RUNBOOK EXECUTION: RB-MS-TREASURY-SEED-50B-USD-001
CONFIRM RUNBOOK EXECUTION: RB-MS-PROMISSORY-BOND-1B-USD-001
```

Do not execute live treasury runbooks without human confirmation. Dry-run prep: `Scripts/execute_ms_instruments_production_prep.py`.

---

## Troubleshooting

### Redis `WRONGPASS` / `orchestrate-all` 502 (Azure Cache for Redis)

This is **not** Morgan Stanley API or portal credentials. It is the **Azure Cache for Redis** access key for `korenet-redis.redis.cache.windows.net` used by `korenet-api` for session/cache/idempotency during onboarding (`orchestrate-all`).

**Symptoms:** `WRONGPASS invalid username-password pair`, `AuthenticationFailure` on port 6380, client name `korenet-korenet-api-*` in stack traces. Evidence: `deployments/sovereign_evidence/morgan_stanley_onboarding/full-onboard-SOV-MS-FULL-SOVEREIGN-20260521.json`.

**Secret map:**

| Store | Name |
|-------|------|
| Key Vault `koreconfigsa` | `Redis-ConnectionString` |
| K8s `default` / `korenet` | Secret `koreconfigsa`, key `REDIS_CONNECTION_STRING` |
| K8s (chart legacy) | Secret `korenet-secrets`, key `REDIS_CONNECTION_STRING` |
| Pod env (priority) | `ConnectionStrings__Redis` → `Redis__ConnectionString` → `REDIS_CONNECTION_STRING` |

**Repair (PowerShell, do not log keys):** sync Azure primary key → Key Vault → K8s secrets → `kubectl set env deployment/korenet-api --from=secret/koreconfigsa` → `kubectl rollout restart`. Full commands: `deployments/sovereign_evidence/morgan_stanley_full_sovereign_SOV-MS-FULL-SOVEREIGN-20260521/REDIS_CREDENTIAL_REPAIR.md`.

**After fix, re-run:**

```powershell
python Scripts/run_morgan_stanley_full_sovereign.py --correlation-id SOV-MS-FULL-SOVEREIGN-20260521
```

**correlationId:** `SOV-MS-FULL-SOVEREIGN-20260521`

### nginx 403 Forbidden on all `/api/*` routes

- Confirm JWT is valid and not expired (`generate_superadmin_jwt_token.py`).
- Confirm LICK headers present on POST bodies.
- Confirm sovereign override headers set.
- Check ingress/WAF allowlist for operator IP; production may require mTLS client cert.
- Compare with **local port-forward** success (`full-onboard-SOV-MS-ONBOARD-20260521.json`).

### `profileActivation` false / tenant stuck PENDING

- Fix `POST /api/tenants/provision` (500 often KV/DB) before activate.
- Re-run enhanced orchestration step `activation` and universal pipeline `ActivateTenant`.
- Verify `internetBanking: true` on institutional onboard payload.

### SSL: hostname mismatch for `api.korenet.cloud`

- Fix ingress TLS certificate SANs, or use correct API hostname from infra docs.
- Lab-only: `$env:KORENET_VERIFY_SSL = "0"` in scripts that honor it (`run_morgan_stanley_full_sovereign.py`, worker5/2).

### Missing deployment config `sov-morgan-stanley`

- `kubectl apply -f deployments/k8s/sov-morgan-stanley/configmap-deployment-config.yaml`
- `POST /api/vault/store-deployment-config` with `deployments/sovereign_configs/sov-morgan-stanley.json`

### Signoff &lt; 8/8 on production API but evidence shows 8/8

- Offline overrides are valid: `deployments/sovereign_evidence/signoff_overrides/MSNYUS33/`
- Re-post: `POST /api/v1/sovereign/emergency-payroll/integration/MSNYUS33/signoff-batch`
- Fleet script: `python Scripts/run_fleet_all_bank_approvals.py` (MSNYUS33 skipped when fresh)

### Online banking portal does not load

- Check ingress for `morganstanley.bank.korenet.cloud`
- Confirm tenant activate + credential_provisioning orchestration steps completed
- Validate Key Vault secret `MSNYUS33-PORTAL-LOGIN-SOV-MSNYUS33-9401238847` exists (name only in KV portal)

---

## Related scripts and evidence

| Artifact | Path |
|----------|------|
| Onboarding | `Scripts/run_morgan_stanley_onboarding.py` |
| Full sovereign | `Scripts/run_morgan_stanley_full_sovereign.py` |
| Worker 5 | `Scripts/run_worker5_wise_revolut_morgan_stanley.py` |
| Worker 2 | `Scripts/run_global_bic_worker2_activation.py` |
| Welcome / RM | `Scripts/request_morgan_stanley_rm_bo_welcome.py` |
| Welcome operator snippet | `deployments/sovereign_evidence/morgan_stanley_welcome_request_20260521/OPERATOR_GUIDE.md` |
| Activation seal | `deployments/sovereign_evidence/morgan_stanley_full_activation_seal_20260521.json` |

---

*Last updated: 2026-05-25. Correlation scope for sealed evidence: `SOV-MS-FULL-SOVEREIGN-20260521` / `SOV-MS-FULL-SOVEREIGN-20260521-OP`.*
