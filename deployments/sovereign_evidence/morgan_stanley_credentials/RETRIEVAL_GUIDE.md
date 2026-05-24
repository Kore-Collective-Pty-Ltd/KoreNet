# Morgan Stanley (MSNYUS33) � Operator Credential & Config Retrieval Guide

**Security:** This document lists secret **names**, URLs, and commands only. Never paste secret values into chat, tickets, or agent transcripts.

**Correlation:** Use a fresh `correlationId` per operator session (e.g. `SOV-MS-RETRIEVE-YYYYMMDD`).

---

## 1. Banking login (sovereign portal)

| Item | Value |
|------|--------|
| Internet banking portal | `https://morganstanley.bank.korenet.cloud` |
| Application tracking | `https://bank.korenet.cloud/status/{applicationId}` |
| Onboarding application ID | `BANK-ONBOARD-MSNYUS33` |
| Principal / intake email | `onboarding@korenet.cloud` |
| Bank officer contact | Abbas Baqueri � `(212) 503-1180` |
| RM email (confirmations pack) | `wealth.management@morganstanley.com` |

### Environment variables (runtime � values in Key Vault or Entra, not in repo)

| Env var | Purpose |
|---------|---------|
| `KORE_TREASURY_BANKING_ID` | Treasury nostro internet banking user id (`CoreLedgerAccountsController`) |
| `KORE_PERSONAL_TREASURY_BANKING_ID` | Personal treasury internet banking user id |
| `KORENET_JWT_TOKEN` | Optional API bearer for onboarding scripts (generate locally; do not log) |

---

## 2. Azure Key Vault � secret names

### Expected per-account API credentials (from onboarding evidence)

Issued by `/api/v1/treasury/credentials/issue` for account `9401238847`:

```
SOVEREIGN-9401238847-API-KEY-ID
SOVEREIGN-9401238847-API-SECRET
SOVEREIGN-9401238847-CLIENT-ID
SOVEREIGN-9401238847-CLIENT-SECRET
SOVEREIGN-9401238847-JWT-SIGNING-KEY
```

**Status (2026-05-21 scan):** These five names were **not** found in `korenet-kv` or `koreconfigsa`. Only aggregate `BANK-API-KEYS` exists in both vaults. Operator must **create or locate** MS-specific secrets before production internet banking.

### Shared platform secrets (exist in vault)

| Secret name | Vault(s) |
|-------------|----------|
| `BANK-API-KEYS` | `korenet-kv`, `koreconfigsa` |
| `KORE-LICK-HMAC-KEY` | `koreconfigsa` (and variants) |
| `JWT-SECRET-KEY` | deployment catalog |
| `KORENET-PROD-TOKEN` | deployment catalog |

### LICK / signing (if MS corridor uses dedicated signer)

```
LICK-KEY-BANK-ONBOARDINGENHANCED-SOVEREIGN
KORE-LICK-HMAC-KEY
```

---

## 3. Operator commands (local � names only)

```powershell
# List vaults
az keyvault list --query "[].name" -o tsv

# List all secret NAMES (no values)
az keyvault secret list --vault-name korenet-kv --query "[].name" -o tsv
az keyvault secret list --vault-name koreconfigsa --query "[].name" -o tsv

# Filter Morgan / treasury account
az keyvault secret list --vault-name koreconfigsa --query "[].name" -o tsv `
  | Select-String -Pattern '9401238847|MSNY|MORGAN|BANK-API|TREASURY'

# Check a specific name exists (metadata only)
az keyvault secret show --vault-name koreconfigsa --name SOVEREIGN-9401238847-CLIENT-ID --query "{name:name, enabled:attributes.enabled}" -o json

# Retrieve VALUE locally only (never paste into agent chat)
# az keyvault secret show --vault-name koreconfigsa --name SOVEREIGN-9401238847-CLIENT-SECRET --query value -o tsv
```

---

## 4. Repo config filled (non-secret)

| Path | Contents |
|------|----------|
| `config/accounts/_bank_accounts_morgan_stanley.yaml` | Pool `POOL-MSNYUS33` ($100M), credit line $500M, overdraft $100M, account numbers |
| `config/banks/morgan-stanley.yaml` | LEI, routing `021100361`, HQ address, portal URLs, env var names |
| `config/accounts/morgan-stanley.yaml` | CoreLedger account topology |
| `config/vaults/morgan-stanley-treasury-vault-pairing.yaml` | Vault SSI refs |
| `deployments/sovereign_configs/sov-morgan-stanley.json` | KoreNow deployment manifest (file present) |
| `deployments/k8s/sov-morgan-stanley/configmap-deployment-config.yaml` | K8s ConfigMap stub |

### Register deployment config at runtime

API loads `deployment_config:sov-morgan-stanley` from config store, not directly from JSON file. After deploy:

```powershell
# POST body from deployments/sovereign_configs/sov-morgan-stanley.json � use admin JWT locally only
curl -X POST "https://api.korenet.cloud/api/DeploymentConfig/initialize-korenow-global" `
  -H "Authorization: Bearer <JWT_FROM_LOCAL_GENERATOR>" `
  -H "Content-Type: application/json" `
  -d "@deployments/sovereign_configs/sov-morgan-stanley.json"
```

Or apply K8s ConfigMap: `kubectl apply -f deployments/k8s/sov-morgan-stanley/configmap-deployment-config.yaml`

---

## 5. Activation status (evidence)

From `deployments/sovereign_evidence/full_bank_onboarding/full-onboard-SOV-FULL-7F72FA912A844D9B.json` (morgan-stanley slug):

| Check | Status |
|-------|--------|
| `institutionalSubmit` | ok |
| `intakeApply` | ok |
| `orchestrationInitiate` | ok |
| `tenantActivate` | **false** (tenant provision 500) |
| `profileActivation` | **false** |
| `vaultSetup` | **400** � `Deployment configuration sov-morgan-stanley not found` in runtime store |
| `adminReviewChain` | **403** � requires JWT role `admin`, `vault_admin`, or `ops` |
| Credit pool / overdraft API | ok � `POOL-MSNYUS33`, limit 100M USD |

### Safe refresh scripts

```powershell
cd c:\Code\KoreNetFinal\KoreNet
python Scripts/run_morgan_stanley_onboarding.py --skip-deploy
python Scripts/run_worker5_wise_revolut_morgan_stanley.py --materialize-ms-only
```

Do not log `Authorization` headers or JWT output.

---

## 6. Admin review 403 � RBAC

Endpoint: `POST /api/bank-onboarding-admin/applications/BANK-ONBOARD-MSNYUS33/review`

Controller: `BankOnboardingAdminController` � `[Authorize(Roles = "admin,vault_admin,ops")]`

Operator needs Entra app role or JWT claim matching one of those roles plus valid LICK/mTLS as required by edge.

---

## 7. KYC / instruments gaps (operator)

| Gap | Action |
|-----|--------|
| Article X standalone PDFs | Run `python generate_morgan_stanley_comprehensive_kyc_pack.py` after config update |
| Lloyd's standalone wrap PDF | Run `python Scripts/generate_morgan_stanley_instruments_dryrun.py` / final instruments orchestrator |
| FDIC cert number | Obtain from bank welcome pack; set `identifiers.fdicCertificateNumber` in `config/banks/morgan-stanley.yaml` |
| NEM MCA filings | Add under `docs/kyc_pack/` when available |

---

## 8. Evidence index

- Onboarding: `deployments/sovereign_evidence/morgan_stanley_onboarding/`
- Board signoff: `deployments/sovereign_evidence/full_bank_onboarding/board_signoffs/morgan-stanley-*.json`
- Integration cert: `deployments/sovereign_evidence/integration_certificates/MSNYUS33/`
- Worker5: `deployments/sovereign_evidence/worker5_activation/MSNYUS33/`
