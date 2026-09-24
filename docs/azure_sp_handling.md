# Secure handling for Azure service principal JSON

This document explains how to securely store an Azure service principal (clientId/clientSecret) and how to populate your environment or Key Vault with it.

Important rules:

- Never commit secrets to git. Use a local `.secrets/` folder and add it to `.gitignore`.

- Prefer Azure Managed Identity or work with short-lived credentials. If you must use client secrets, rotate them frequently.

- Limit the service principal's permissions to the minimum required.

Recommended workflow:

1. Place the real JSON file in a local-only folder (example: `.secrets/azure_sp.json`). Do NOT commit.

2. Use `scripts\store_azure_sp_to_keyvault.ps1 -JsonPath ".\\.secrets\\azure_sp.json" -KeyVaultName <your-keyvault>` to copy the values into Key Vault as secrets.

   - The script stores each field as `azure-sp-<field>` (for example: `azure-sp-clientsecret`).

   - Run it from an authenticated session (az login) with an account that has `Key Vault > Set Secrets` access.

3. Alternatively, generate a `.env` for local development using `scripts\azure_sp_to_env.ps1 -JsonPath ".\\.secrets\\azure_sp.json" -OutFile ".env.sp"`.

   - Keep the generated `.env.sp` local and secure.

4. Update your CI/CD to use Key Vault or your secret manager instead of storing secrets in plaintext in repo.

Rotation and revocation:

- If these credentials are accidentally exposed, rotate the secret in Azure AD and update Key Vault immediately.

  ```bash
  az ad app credential reset --id ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288 --years 2 --display-name "devin-deploy"
  ```

- After rotation, update any consumers (CI/CD, servers) and revoke the old credentials.

If you want, I can also:

- Add an optional script to push secrets into GitHub Actions secrets (requires GH API token, not recommended to automate with the service principal itself).

- Create a safe runner script that prompts and runs the Key Vault commands interactively (to avoid passing secrets on the command line).
