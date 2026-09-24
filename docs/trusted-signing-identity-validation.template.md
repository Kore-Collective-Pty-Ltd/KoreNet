# Azure Trusted Signing — Public Trust Identity Validation (RB-3)

**Purpose:** Complete Microsoft's business identity validation so the `korenet-signing`
Trusted Signing account can issue a **Public Trust** certificate profile
(`korenet-public`) that signs the Benjii Prime installer with a SmartScreen-clean,
publicly-trusted signature.

- **Portal path:** Azure Portal → **Trusted Signing accounts** → `korenet-signing`
  → **Identity validations** → **+ New identity validation** → type **Public Trust**.
- **Account facts (already provisioned):** account `korenet-signing`, RG `korenetprod`,
  region `eastus`, endpoint `https://eus.codesigning.azure.net`, SKU Basic.

---

## Fill-in template

| Field | Value | Notes |
|---|---|---|
| Organization (legal entity) name | `Kore Collective (Pty) Ltd` | MUST match CIPC exactly (with parentheses). This becomes the cert `O=` / publisher. |
| Organization type | Private company (Pty Ltd) | |
| Country / region | South Africa (ZA) | |
| Registration authority | CIPC (Companies and Intellectual Property Commission) | |
| Company registration number | `2020/118214/07` | |
| Registered business address | `__________________________` | ← FILL: exact CIPC-registered street address, city, province, postal code |
| Primary contact — full name | `__________________________` | ← FILL |
| Primary contact — email | `__________________________` | ← FILL (org-domain email preferred, e.g. @korenet.cloud) |
| Primary contact — phone (E.164) | `+27 __________________` | ← FILL |
| Website / domain | `korenet.cloud` | optional but strengthens verification |

### Notes for a first-time pass
- The **legal entity name must match CIPC records byte-for-byte** — Microsoft verifies
  against public business registries. `azureSignOptions.publisherName` in
  `apps/benjii-orchestrator/package.json` is already pre-aligned to
  `Kore Collective (Pty) Ltd`.
- The **registered address** must match the CIPC record (not a trading/postal address).
- Validation is typically automated but can take **1–7 days** if manual review triggers.

---

## After validation shows "Completed"

1. Copy the **validation id**, then create the cert profile:
   ```powershell
   az trustedsigning certificate-profile create `
     --account-name korenet-signing -g korenetprod -n korenet-public `
     --profile-type PublicTrust --identity-validation-id <VALIDATION_ID>
   ```
2. Grant the signing identity the signer role:
   ```powershell
   $acctId = az trustedsigning show -n korenet-signing -g korenetprod --query id -o tsv
   az role assignment create --assignee <SIGNER_OBJECT_ID> `
     --role "Trusted Signing Certificate Profile Signer" --scope $acctId
   ```
3. **Ping the agent** — it will then rebuild `apps/benjii-orchestrator` with
   `azureSignOptions` active (auth via `AZURE_TENANT_ID`/`AZURE_CLIENT_ID`/`AZURE_CLIENT_SECRET`)
   → produces a **publicly-trusted, SmartScreen-clean** signed installer, and refresh
   the checksums / `latest.yml` on `benjii-install.korenet.cloud`.
