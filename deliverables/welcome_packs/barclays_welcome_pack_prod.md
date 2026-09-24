Welcome pack — Barclays (Production)
===================================

This welcome pack provides the integration details and safe instructions to install the Barclays production API key for use with KoreNet.

Important security note
- Do NOT paste production keys or secrets into chat or commit them to source control.
- Store production API keys in Azure Key Vault (`koreconfigsa`) and reference them from your runtime via environment variables or DefaultAzureCredential.

Summary
- Service: KoreNet Banking API
- Environment: production
- API base URL: https://api.korenet.cloud
- Recommended Key Vault: koreconfigsa
- Recommended Key Vault secret name: `api-key-barclays-korenet-vip`

What this pack contains
- This document (integration + ops steps)
- Metadata JSON (next to this file) that can be consumed by onboarding scripts

Onboarding / ops steps (safe)

1) Add the production API key to Key Vault (run locally or from an approved admin host)

PowerShell (example):

```powershell
# replace <PROD_API_KEY> with the real key on your admin host — do NOT paste the key into chat
az keyvault secret set --vault-name koreconfigsa --name api-key-barclays-korenet-vip --value '<PROD_API_KEY>'
```

2) Verify the secret is present (example):

```powershell
az keyvault secret show --vault-name koreconfigsa --name api-key-barclays-korenet-vip --query id -o tsv
```

3) Run the client or script that needs the token

- Option A — let the script fetch from Key Vault using DefaultAzureCredential (recommended):
  - Ensure the host running the script is authenticated (interactive `az login` or a managed identity/service principal with `get` secret permission on `koreconfigsa`).

- Option B — populate `KORENET_PROD_TOKEN` in the runtime environment (short-lived, local test only):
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

Troubleshooting
- If you see connection timeouts to api.korenet.cloud, do the network triage documented in repository `scripts/diagnostics.md` (DNS, TCP 443, traceroute, proxy). Example steps are included in the repo `scripts/`.
- If Key Vault access fails, ensure the running principal has `get` secret permission in the Key Vault's access policies or via Azure RBAC.

Security and rotation
- Rotate production API keys on schedule and update the Key Vault secret. Update the secret value; clients will pick up the new value.

Contact
- Integration owner: kore-ops@korenet.cloud
- Support: infra@korenet.cloud

---
Generated: 2025-09-26T00:00:00Z
