# Standard Bank — Tenant Onboarding (3 Rails)

> **Status: onboarding runbook.** All rails are **fail-closed** and require the
> Standard Bank tenant's credentials to be **captured** before they operate.
> **SANDBOX** may be armed (safe). **PRODUCTION** and **H2H** are Tier-2 money
> rails and are **only** armed through the governed runbook path
> (`CONFIRM RUNBOOK EXECUTION` + PNR preflight + sovereign authority) — never by a
> script and never by an agent.

KoreNet **hosts the Standard Bank tenant** on the per-bank `*.bank.korenet.cloud`
domain, **modelled on `tenant.korenet.cloud`** (the `tenant-platform` control
plane): same nginx hardening, wildcard TLS (`wildcardcloudcert-fullchain`), and
`/api/v1` + `/healthz` + `/readyz` path structure. The H2H payment rail is exposed
on the same tenant host and routed to `korenet-api`. See
`services/tenant-platform/standardbank-tenant.yaml`.

---

## 1. The three rails

| # | Rail | Host / path | KV alias prefix (`koreconfigsa`) | Backend | Armed here? |
|---|------|-------------|----------------------------------|---------|-------------|
| 1 | **Sandbox** | `sandbox.standardbank.bank.korenet.cloud` | `STANDARD-BANK-SANDBOX-*` | `tenant-platform` | ✅ yes (non-prod) |
| 2 | **Production** | `standardbank.bank.korenet.cloud` | `STANDARD-BANK-*` | `tenant-platform` | ❌ governed runbook only |
| 3 | **H2H** (ISO 20022 / SWIFT) | `standardbank.bank.korenet.cloud/api/v1/standardbank/h2h` | `STANDARD-BANK-H2H-*` | `korenet-api` | ❌ governed runbook only |

Each rail resolves its credentials independently through
`StandardBankApiCredentialResolver` and is guarded by
`EnsureOAuthConfigured(configuration, rail)` — a rail throws (fail-closed) until
**its own** `CLIENT-ID`, `CLIENT-SECRET`, and `API-KEY` are captured.
`AllRailsConfigured` is true only when all three are captured.

Ingress: `services/tenant-platform/standardbank-tenant.yaml`
(nginx longest-prefix match routes `/api/v1/standardbank/*` → `korenet-api:8080`,
everything else → `tenant-platform:80`).

---

## 2. Credential capture (required for EVERY rail)

Capture is confirmation-phrase gated and audited. Capture each rail once.

- **Status:** `GET https://standardbank.bank.korenet.cloud/api/v1/standardbank/h2h/credentials/status` (reports all rails)
- **Store:** `POST https://standardbank.bank.korenet.cloud/api/v1/standardbank/h2h/credentials`
- **Confirmation phrase (exact):** `CONFIRM STANDARD BANK PORTAL CREDENTIALS`

Body (repeat per rail, `rail` ∈ `sandbox` | `production` | `h2h`):

```json
{
  "rail": "h2h",
  "clientId": "<issued client id>",
  "clientSecret": "<issued client secret>",
  "apiKey": "<issued api key>",
  "baseUrl": "https://standardbank.bank.korenet.cloud/api/v1/standardbank/h2h",
  "confirmationPhrase": "CONFIRM STANDARD BANK PORTAL CREDENTIALS"
}
```

Stored to `koreconfigsa` as `<prefix>-CLIENT-ID`, `-CLIENT-SECRET`, `-API-KEY`,
`-API-BASE-URL`. `status.allRailsConfigured == true` means all three are captured.

---

## 3. Issuance (privileged — run the provisioning script)

`Scripts/Provision-StandardBankTenant.ps1` is **dry-run by default**; pass
`-Execute` to apply. It never prints secrets and audits every mutation. It issues:

1. **OAuth client credentials** per rail (sandbox / production / h2h), stored under
   the prefixes above.
2. **One mTLS client certificate** valid for all rail hosts — SANs
   `standardbank.bank.korenet.cloud` + `sandbox.standardbank.bank.korenet.cloud`
   (H2H reuses the production host), stored as Key Vault cert
   `standardbank-tenant-mtls`.
3. **On-demand JWT** — the client-credentials grant mints short-lived RS256 JWTs
   whose `aud` covers all rail hosts (audience allowlist stored as
   `STANDARD-BANK-JWT-AUDIENCES`). No static long-lived token is persisted.
4. **Arming flags** — writes `<prefix>-ARMED`: `sandbox=true`,
   `production=false`, `h2h=false`. Production/H2H stay disarmed.

```powershell
# dry-run
./Scripts/Provision-StandardBankTenant.ps1 `
  -ServiceUserPrincipalName standardbank@korenet.cloud `
  -PhemeloUserPrincipalName phemelo.ntsimane@korenet.cloud

# execute (supply the initial password at runtime — do NOT commit it)
./Scripts/Provision-StandardBankTenant.ps1 -Execute `
  -ServiceUserPrincipalName standardbank@korenet.cloud `
  -PhemeloUserPrincipalName phemelo.ntsimane@korenet.cloud `
  -InitialM365Password '<supplied-at-runtime>' `
  -SbSecurityGroupId <sb-operators-group-id> `
  -DocsTeamId <korenet-docs-team-id>
```

---

## 4. Users

Provisioned in **our** KoreNet / Kore Collective Entra tenant (we cannot create
users in an external Standard Bank Microsoft tenant):

| User | UPN (example) | Grants |
|------|---------------|--------|
| Standard Bank service identity | `standardbank@<domain>` | SB operators group; linked KoreNet platform user (federated) |
| **Phemelo Ntsimane** | `phemelo.ntsimane@<domain>` | SB operators group (all Standard-Bank-side permissions), **Microsoft 365 Copilot** license, **KoreNet Docs** team member |

- Both users are created with `forceChangePasswordNextSignIn = true` and the
  operator-supplied initial password (**change on first login**). The password is
  passed to the script at runtime and delivered only via the welcome pack — it is
  **never** committed to the repository.
- Copilot license is assigned by resolving the `Microsoft_365_Copilot` SKU and
  calling `assignLicense`.

---

## 5. Welcome pack

`Scripts/New-StandardBankWelcomePack.ps1` (invoked automatically by the
provisioning script) writes a per-user ZIP to `_out/standardbank-welcome/`
containing `WELCOME.txt` (login, initial password, the three rail endpoints,
credential-capture instructions) and `ONBOARDING-CHECKLIST.txt`. These ZIPs carry
the temporary password and are for **out-of-band delivery only — not committed**.

---

## 6. Making our side active + arming

- **Active (safe, do now):** apply `services/tenant-platform/standardbank-tenant.yaml`,
  ensure `tenant-platform` + `korenet-api` are healthy, run the provisioning script
  (`-Execute`) to issue credentials/cert/users, capture each rail's credentials.
  The **sandbox** rail is armed and usable.
- **Arming production + H2H (Tier-2, governed):** money movement on the production
  and H2H rails is armed **only** via the runbook executor with the exact phrase
  `CONFIRM RUNBOOK EXECUTION: <runbookId>` and a passing PNR preflight, under
  sovereign authority. No script and no agent arms these rails.

---

## 7. Doctrine

- **Fail-closed:** no rail operates without its captured credentials.
- **No silent production arming:** production/H2H transmit only after the governed
  arm step.
- **Auditable & reversible:** KV secrets, the mTLS cert, users, and group/team
  memberships can all be revoked/deleted; every step emits an audit line with a
  `correlationId`.
- **Secrets:** only in `koreconfigsa` via Workload Identity; the initial password
  and welcome packs are never committed.
