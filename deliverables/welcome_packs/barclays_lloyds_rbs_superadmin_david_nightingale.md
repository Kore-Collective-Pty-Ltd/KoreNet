Welcome pack — Barclays, Lloyds, RBS (Superadmin: David Nightingale)
====================================================

This welcome pack provides integration details and safe instructions for David Nightingale (Superadmin) to install and manage production API keys for Barclays, Lloyds, and RBS Banks, with admin rights for all other institutions, for use with KoreNet.

Important security note
- Do NOT paste production keys or secrets into chat or commit them to source control.
- Store production API keys in Azure Key Vault (`koreconfigsa`) and reference them from your runtime via environment variables or DefaultAzureCredential.

Summary
- Superadmin: David Nightingale
- Service: KoreNet Banking API
- Environment: production
- API base URL: https://api.korenet.cloud
- Recommended Key Vault: koreconfigsa
- Recommended Key Vault secret names:
  - `api-key-barclays-korenet-vip`
  - `api-key-lloyds-korenet-vip`
  - `api-key-rbs-korenet-vip`

What this pack contains
- This document (integration + ops steps)
- Metadata JSON (next to this file) that can be consumed by onboarding scripts

Onboarding / ops steps (safe)

1) Add the production API keys to Key Vault (run locally or from an approved admin host)

PowerShell (example):

```powershell
# replace <PROD_API_KEY> with the real key on your admin host — do NOT paste the key into chat
az keyvault secret set --vault-name koreconfigsa --name api-key-barclays-korenet-vip --value '<PROD_API_KEY>'
az keyvault secret set --vault-name koreconfigsa --name api-key-lloyds-korenet-vip --value '<PROD_API_KEY>'
az keyvault secret set --vault-name koreconfigsa --name api-key-rbs-korenet-vip --value '<PROD_API_KEY>'
```

2) Verify the secrets are present (example):

```powershell
az keyvault secret show --vault-name koreconfigsa --name api-key-barclays-korenet-vip --query id -o tsv
az keyvault secret show --vault-name koreconfigsa --name api-key-lloyds-korenet-vip --query id -o tsv
az keyvault secret show --vault-name koreconfigsa --name api-key-rbs-korenet-vip --query id -o tsv
```

3) Run the client or script that needs the token

- Option A — let the script fetch from Key Vault using DefaultAzureCredential (recommended):
  - Ensure the host running the script is authenticated (interactive `az login` or a managed identity/service principal with `get` secret permission on `koreconfigsa`).

- Option B — populate the relevant environment variable in the runtime environment (short-lived, local test only):
  - PowerShell (current process):

```powershell
$env:KORENET_PROD_TOKEN = '<PROD_API_KEY>'
```

  - Or persist for your user (Windows):

```powershell
[Environment]::SetEnvironmentVariable('KORENET_PROD_TOKEN','<PROD_API_KEY>','User')
```

4) Test connectivity (example):

```powershell
Invoke-WebRequest -Uri 'https://api.korenet.cloud/api/ping' -Headers @{ Authorization = "Bearer $env:KORENET_PROD_TOKEN" } -Method Get -UseBasicParsing -TimeoutSec 10
```

---

David Nightingale has Superadmin rights at Barclays, Lloyds, and RBS Banks, and Admin rights at all other institutions. For any escalations or cross-bank integrations, contact KoreNet support.
