# FNB OAuth credentials — Key Vault ? KoreNet API

## Symptom

- FNB ISO20022 / bank rail returns **502** with `An error occurred while sending the request.`
- API pod has **no** `FnbApi__ClientId` / `FnbApi__ClientSecret` (empty `printenv`).
- `az keyvault secret list --vault-name koreconfigsa` shows **no** `FNB-CLIENT-ID` / `FNB-CLIENT-SECRET`.
- Secret `korenet-api-fnb-credentials` **not found** in namespace `korenet`.

Sovereign stack and superadmin JWT **do not** replace FNB-issued OAuth; they only pass KoreNet internal gates.

## Credential source (FNB)

1. Register at [FNB Integration Channel](https://www.fnb.co.za/integration-channel/index.html).
2. Obtain **client_id**, **client_secret**, and confirm API base URL (typically `https://api.fnb.co.za`).
3. Request scopes aligned with your product (chart default: `cross_border_payment iso20022` — confirm with FNB for **domestic RTC** if needed).
   *(mandatory: external counterparty scope confirmation — only FNB can confirm which
   API product covers domestic ZAR RTC; role: onboarding operator; resume automation:
   none — this is a bank-side fact, not a KoreNet-verifiable state.)*

**Never** commit credentials, paste them in chat, or log them in CI output.

## KoreNet storage layout

| Store | Secret names | K8s keys (fallback) |
|-------|----------------|---------------------|
| Key Vault `koreconfigsa` | `FNB-CLIENT-ID`, `FNB-CLIENT-SECRET`, optional `FNB-API-BASE-URL` | — |
| Kubernetes `korenet-secrets` (ns `korenet`) | — | `bank-fnb-client-id`, `bank-fnb-client-secret` |
| CSI sync secret | `korenet-api-fnb-credentials` | keys `FnbApi__ClientId`, `FnbApi__ClientSecret` |

Resolver: `KoreNet.API/Services/Fnb/FnbApiCredentialResolver.cs`  
Helm: `Infrastructure/helm/KoreNet-umbrella/charts/korenet-api/values.yaml` ? `fnbBankCredentials`

## Path 0 — FNB portal secure upload (relationship team)

1. Operator generates an upload token (shown once):

```powershell
.\Scripts\ops\new_fnb_portal_credential_upload_token.ps1
```

2. Share the printed link with FNB (HTTPS only):

`https://elite.korenet.cloud/fnb-credentials?token=<upload-token>`

(After DNS fix: `https://fnb.korenet.cloud/fnb-credentials?token=<upload-token>`)

3. FNB enters `client_id`, `client_secret`, and confirmation phrase **`CONFIRM FNB PORTAL CREDENTIALS`**.

4. Credentials are stored in **`koreconfigsa`** as `FNB-CLIENT-ID` / `FNB-CLIENT-SECRET`. Restart API or run CSI sync, then verify:

```powershell
.\Scripts\ops\ensure_fnb_api_oauth.ps1 -VerifyOnly
```

API endpoints:

| Method | Path |
|--------|------|
| GET | `/api/v1/fnb/portal/credentials/status` |
| POST | `/api/v1/fnb/portal/credentials` |

Auth: header `X-Fnb-Portal-Credential-Token: <token>`, superadmin JWT, or elite-bank internal service token.

## Path A — Key Vault (recommended)

### 1. Store secrets (operator workstation)

```powershell
# Replace placeholders; do not echo values
az keyvault secret set --vault-name koreconfigsa --name FNB-CLIENT-ID --value "<FNB_CLIENT_ID>"
az keyvault secret set --vault-name koreconfigsa --name FNB-CLIENT-SECRET --value "<FNB_CLIENT_SECRET>"
az keyvault secret set --vault-name koreconfigsa --name FNB-API-BASE-URL --value "https://api.fnb.co.za"
```

Confirm names only (no values):

```powershell
az keyvault secret list --vault-name koreconfigsa `
  --query "[?starts_with(name,'FNB-')].name" -o tsv
```

### 2. Apply CSI + deployment wiring

```powershell
cd C:\Code\KoreNetFinal\KoreNet
.\Scripts\ops\ensure_fnb_api_oauth.ps1 -ApplyKeyVaultCsi
```

This applies `Infrastructure/k8s/fnb-korenet-api-credentials-spc.yaml` and adds **optional** `secretKeyRef` env vars on `korenet-akskoreneet-korenet-api`. Restart the deployment when prompted.

### 3. Verify (no secret leakage)

```powershell
.\Scripts\ops\ensure_fnb_api_oauth.ps1 -VerifyOnly
```

Expect: `FnbApi__ClientId: SET`, `FnbApi__ClientSecret: SET`.

## Path B — Kubernetes secret only (fastest)

Use when Key Vault access is blocked but you have FNB credentials locally:

```powershell
.\Scripts\ops\ensure_fnb_api_oauth.ps1 `
  -SetKorenetSecrets `
  -ClientId "<FNB_CLIENT_ID>" `
  -ClientSecret "<FNB_CLIENT_SECRET>"
```

Then restart API:

```powershell
kubectl rollout restart deployment/korenet-akskoreneet-korenet-api -n korenet
kubectl rollout status deployment/korenet-akskoreneet-korenet-api -n korenet --timeout=180s
```

## Path C — Helm (full chart alignment)

On next safe `helm upgrade` (fix `swiftGpi.enabled` nil if needed):

```bash
helm upgrade korenet-akskoreneet Infrastructure/helm/KoreNet-umbrella \
  -n korenet --reuse-values \
  --set korenet-api.fnbBankCredentials.enabled=true \
  --set korenet-api.fnbBankCredentials.useKeyVaultCsi=true
```

**Warning:** past `helm upgrade` without `--reuse-values` has wiped custom env (e.g. `Azure__Storage__ConnectionString`). Prefer `kubectl set image` + `ensure_fnb_api_oauth.ps1` for surgical changes.

## Re-test bank rail

After credentials are SET:

```bash
python Scripts/execute_fnb_treasury_10k_zar_bw_maiden_pasa_gfo36_t0.py \
  --production --api-base https://api.korenet.cloud \
  --use-sovereign-stack --process-bank-rail \
  --kore-id KORE-FNB-10K-A0EAD0FBFF \
  --uetr 2e95ab24-459c-4914-b281-b3f828af3b89
```

Or portal orchestration (Bearer token):

`POST https://api.korenet.cloud/api/v1/fnb/portal/omega-ultra/ecosystem`  
Body: `{ "includeBankRail": true, "koreId": "...", "uetr": "..." }`

## RBAC notes

- Key Vault: identity `71ab2b92-a0c1-4c66-a3c7-868df99a822b` (workload CSI) needs **Get** on secrets in `koreconfigsa`.
- Separate vault `kv-edge-fnb` may hold edge-only material; production API chart uses **`koreconfigsa`** per `values.yaml`.

## Troubleshooting

| Check | Command |
|-------|---------|
| KV names exist | `az keyvault secret list --vault-name koreconfigsa --query "[?starts_with(name,'FNB-')].name"` |
| CSI class | `kubectl get secretproviderclass -n korenet \| findstr fnb` |
| Synced secret | `kubectl get secret korenet-api-fnb-credentials -n korenet` |
| Pod env | `.\Scripts\ops\ensure_fnb_api_oauth.ps1 -VerifyOnly` |
| OAuth token (from pod) | Call internal health only; do not log token response bodies in tickets |

If OAuth succeeds but rail still fails, confirm with FNB which API product applies to **domestic ZAR RTC** (ISO20022 cross-border path may be the wrong subscription).
*(mandatory: same external counterparty scope rule as step 3 — role: onboarding operator; resume automation: none.)*
