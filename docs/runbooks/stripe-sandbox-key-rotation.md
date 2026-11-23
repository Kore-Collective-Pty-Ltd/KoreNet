# Runbook: Rotate `STRIPE-API-KEY-SANDBOX` (koreconfigsa)

- **Runbook ID:** `RB-STRIPE-SANDBOX-KEY-ROTATE-20260714`
- **Severity:** LOW (sandbox/test only — production & staging are unaffected)
- **Owner:** Payments / Platform operator (requires Key Vault Secrets Officer on `koreconfigsa` + Stripe test-mode dashboard access)
- **Type:** Manual operator procedure. The operator supplies the secret **directly to the terminal**. Never paste, echo, log, or route a Stripe secret key through chat, an AI agent, or a commit.

---

## 1. Context / root cause

The `stripe-webhook-injector` CronJob (`korenet-akskoreneet-stripe-webhook-injector`, ns `korenet`; and the
`korenet-stripe-webhook-injector` sibling in ns `korenetprod`) registers Stripe webhook endpoints for three
environments. It authenticates to Azure Key Vault `koreconfigsa` (via the `azure-sp-credentials` service
principal) and reads a per-environment Stripe API key.

| Environment | KV secret (API key) | KV secret (webhook signing) | Endpoint |
|---|---|---|---|
| sandbox | `STRIPE-API-KEY-SANDBOX` | `STRIPE-WEBHOOK-SECRET-SANDBOX` | `https://sandbox-hooks.korenet.cloud/api/v1/webhooks/stripe-vault` |
| staging | `STRIPE-API-KEY-STAGING` | `STRIPE-WEBHOOK-SECRET-STAGING` | `https://staging-hooks.korenet.cloud/api/v1/webhooks/stripe-vault` |
| production | `STRIPE-SECRET-KEY` | `STRIPE-WEBHOOK-SECRET` | `https://hooks.korenet.cloud/api/v1/webhooks/stripe-vault` |

Config source: ConfigMap `korenet-akskoreneet-stripe-webhook-injector-config`
(`/config/stripe_korevault_integration.json`).

**Symptom:** the sandbox run fails with:

```
[SANDBOX] Creating new webhook endpoint...
Failed to create webhook: 401 Client Error: Unauthorized for url: https://api.stripe.com/v1/webhook_endpoints
[SANDBOX] Rolling deployment failed
```

Azure auth succeeds (the key is read from `koreconfigsa`), but Stripe rejects it with **HTTP 401**. The
`STRIPE-API-KEY-SANDBOX` secret exists and is enabled (last updated 2025-10-12) — it is **not missing**; the
stored **test-mode secret key was revoked/rotated on Stripe's side**, so the value in Key Vault is stale.

Fix = replace the `STRIPE-API-KEY-SANDBOX` value with a fresh, valid Stripe **test-mode** secret key.

---

## 2. Prerequisites

- Azure RBAC: **Key Vault Secrets Officer** on `koreconfigsa` (RBAC-mode vault, RG `korenetprod`).
- Stripe dashboard access with permission to view/roll **test-mode** API keys for the sandbox account.
- `az login` as a principal holding the above (do **not** use a PAT/username-password in a workflow).
- Cluster read/exec access to trigger a verification job (kubectl against `akskoreneet`).

> Scope guard: this rotates the **sandbox/test** key only. Do **not** touch `STRIPE-SECRET-KEY`
> (production) or `STRIPE-API-KEY-STAGING` unless a separate, approved rotation is intended.

---

## 3. Obtain the new key (Stripe dashboard)

*(mandatory: third-party credential custody — Stripe test keys must never transit
an agent, chat, file, or CI path; role: operator with Stripe dashboard access;
resume automation: none under current doctrine — a Stripe key-roll API call would
still place the secret in an agent-reachable credential path.)*

1. Sign in to the Stripe dashboard and switch to **Test mode** (sandbox account).
2. Developers → **API keys** → **Secret key**. Either reveal the current test secret key, or **Roll**
   it to mint a new one (`sk_test_…`).
3. Copy the `sk_test_…` value to your clipboard only. Do not save it to a file that will be committed,
   and do not paste it into chat or an agent prompt.

> If you rolled (rather than revealed) the key, also plan to update any other consumer of the old
> test key. For this pipeline only `STRIPE-API-KEY-SANDBOX` needs updating.

---

## 4. Update the Key Vault secret (operator types the value)

Type the value at an interactive prompt so it is **not** stored in shell history. In PowerShell:

```powershell
az login   # if not already authenticated as a Secrets Officer principal

# Read the key into a local variable WITHOUT it landing in history:
$sk = Read-Host -AsSecureString "Paste the new Stripe sk_test_ key"
$plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
  [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sk))

# Set the secret (Stripe secret keys are short; --value is fine here):
az keyvault secret set `
  --vault-name koreconfigsa `
  --name STRIPE-API-KEY-SANDBOX `
  --value $plain `
  --output none

# Scrub the plaintext from the session:
$plain = $null; $sk = $null; [System.GC]::Collect()
```

> **Caveat (from repo history):** `az keyvault secret set --value <...>` truncates *long* (multi-KB)
> values on Windows PowerShell. A Stripe key (~107 chars) is short, so `--value` is safe. If you ever
> rotate a long/base64 secret, write raw bytes to a temp file and use
> `--file <tmp> --encoding <...>` instead, then delete the temp file.

Confirm the update timestamp advanced (no value is printed):

```powershell
az keyvault secret show --vault-name koreconfigsa -n STRIPE-API-KEY-SANDBOX `
  --query "{updated:attributes.updated, enabled:attributes.enabled}" -o json --only-show-errors
```

> If the sandbox **webhook signing secret** also changed, repeat §4 for
> `STRIPE-WEBHOOK-SECRET-SANDBOX` with the new `whsec_…` value. The current 401 is on the API key, so
> this is usually not required.

---

## 5. Verify (manual job — safe, idempotent)

The injector is idempotent (it updates existing webhook endpoints). Run one manual job and confirm the
sandbox environment now succeeds.

*(automation-gap: this verification job could be replaced by a governed
`runbooks_execute` entry that creates the verification Job and asserts the
`[SANDBOX]` success lines — blocked on a registered runbook ID + packaged spec
for `RB-STRIPE-WEBHOOK-VERIFY-001` in the runbook-executor catalog. Until then
the manual `kubectl create job` below is the verification path. The scheduled
CronJob run (`0 */6 * * *`) also validates the key passively within 6h.)*

```powershell
$env:PATH="$env:USERPROFILE\.azure-kubelogin;$env:USERPROFILE\.azure-kubectl;"+$env:PATH
$n='korenet-akskoreneet-stripe-webhook-injector'

kubectl delete job stripe-sandbox-rotate-verify -n korenet 2>$null
kubectl create job stripe-sandbox-rotate-verify --from=cronjob/$n -n korenet
Start-Sleep -Seconds 50

kubectl get job stripe-sandbox-rotate-verify -n korenet `
  -o jsonpath='succeeded={.status.succeeded} failed={.status.failed}{"\n"}'

$jp = kubectl get pods -n korenet -l job-name=stripe-sandbox-rotate-verify `
  -o jsonpath='{.items[0].metadata.name}'
kubectl logs $jp -n korenet | Select-String 'SANDBOX|401|Webhook|Successful|Failed'
```

**Pass criteria:** the `[SANDBOX]` lines show `Webhook updated successfully!` (or `created`), **no**
`401 Client Error`, and the pipeline summary reports all environments successful. `staging` and
`production` should continue to succeed.

Clean up the verification job:

```powershell
kubectl delete job stripe-sandbox-rotate-verify -n korenet
```

> The CronJob also runs on schedule (`0 */6 * * *`); the next scheduled run will pick up the new key
> automatically even without a manual trigger.

---

## 6. Rollback

There is no destructive change to roll back — this only replaces a secret value.

- Key Vault keeps prior **versions** of `STRIPE-API-KEY-SANDBOX`. If the new key is wrong, either set the
  correct `sk_test_…` again, or restore the previous version:

  ```powershell
  az keyvault secret list-versions --vault-name koreconfigsa -n STRIPE-API-KEY-SANDBOX `
    --query "[].{version:id, updated:attributes.updated}" -o table --only-show-errors
  # Re-set --value from the intended version if needed (value is not printed by list-versions).
  ```

---

## 7. Security & doctrine notes

- The Stripe secret key is handled **only** by the operator, entered interactively; it is never echoed,
  logged, committed, or passed to an AI agent.
- Vault access is via Azure RBAC + the `azure-sp-credentials` service principal (SP `806affba`,
  "KoreNet Email Service") that the CronJob uses for reads; the operator's own Secrets Officer role is
  used for the write.
- This is a sandbox/test-only rotation → LOW severity, no payment or settlement state is affected.
- If the write or verification fails, publish an infrastructure event to `korenet-infrastructure-errors`
  (or `korenet-vault-errors` for an auth/RBAC failure) with a `correlationId`, and escalate.
  *(automation-gap: this manual publish could be emitted by a rotation wrapper
  script — blocked on an operator-side script that wraps §4–§5 and posts to the
  EventBus publisher; until then the operator publishes the event as above.)*
