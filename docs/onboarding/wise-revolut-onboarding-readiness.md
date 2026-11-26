# Wise and Revolut Business onboarding readiness

Neither provider is onboarded. Both account profiles are `PENDING` and both payroll
release gates are `NO_GO`. Nothing in this repository is evidence of a provider
account, credential, balance or approval: each item below must come from the
provider itself.

| | Wise | Revolut Business |
|---|---|---|
| Account profile | `config/accounts/wise.yaml` (PENDING) | `config/accounts/revolut.yaml` (PENDING) |
| Payroll release gate | `config/payroll/wise-payroll-release-gate.v1.json` (NO_GO) | `config/payroll/revolut-payroll-release-gate.v1.json` (NO_GO) |
| Gate CLI | `python3 services/shared/wise_payroll_release_gate.py` | `python3 services/shared/revolut_payroll_release_gate.py` |
| Tenant | — | `config/tenants/revolut-netherlands.yaml` (`DECLARED_UNPROVISIONED`) |

Both gates share `services/shared/payroll_release_gate.py`. They read recorded
evidence only, never call the provider, never submit a payment and never move
funds. CLI exit codes: `0` GO, `1` NO_GO, `2` config cannot be loaded.

## 1. Provider-issued evidence required

Record each item only when the provider has issued it. Store credentials in Azure
Key Vault, never in this repository.

### Wise

- [ ] Business account approved after Wise KYB (written confirmation from Wise).
- [ ] Business profile ID, from `GET /profiles` on `https://api.wise.com`.
- [ ] Currency balance accounts actually opened (USD, EUR, GBP, ZAR as required).
- [ ] Local account details issued per currency, if receiving funds.
- [ ] Personal API token, created under **Your Account → Connect and manage apps →
      API tokens**, stored in Key Vault. Wise documents it as limited to quotes,
      recipients, transfers, batch groups and transfer tracking, with funding and
      balance statements unsupported outside US/CA/AU/NZ/SG/MY accounts. Wider
      access needs a Wise Platform partnership (wise.com/platform/contact).
- [ ] Payroll vault mapping: real payroll, insurance, cards and escrow vault IDs,
      each verified and `ACTIVE`.

### Revolut Business

- [ ] Business account approved after Revolut KYB (written confirmation).
- [ ] Business API enabled under **Settings → APIs → Business API**.
- [ ] X509 certificate uploaded for a private key KoreNet holds in Key Vault;
      Revolut issues the client ID for that certificate.
- [ ] OAuth redirect URI registered and the app authorised with the `READ` scope
      only for the verification stage (`WRITE`/`PAY` are separate scopes and stay
      off until a release is authorised).
- [ ] Refresh token from the authorisation, stored in Key Vault. Access tokens
      expire after 40 minutes and are minted from it with a signed JWT client
      assertion.
- [ ] Account IDs from `GET /accounts` on `https://b2b.revolut.com/api/1.0`
      (sandbox: `https://sandbox-b2b.revolut.com/api/1.0`) and bank details from
      `GET /accounts/{account_id}/bank-details`.
- [ ] Production IP allowlist set if any sensitive-card scope is ever enabled.
- [ ] Netherlands operating location: Revolut confirmation of the entity and
      branch BIC (the tenant currently records `legalEntityEvidence: ABSENT`).

## 2. Read-only verification (once credentials exist)

Only `GET` requests, with an `X-External-Correlation-Id` (Wise) or a KoreNet
correlation ID logged alongside each call.

1. Wise: `GET /profiles` → record the business profile ID.
2. Revolut: refresh an access token, then `GET /accounts` and
   `GET /accounts/{id}/bank-details` → record account IDs and currencies.
3. Put the real IDs into the account profiles. Status stays `PENDING` until the
   provider's written KYB/KYC/AML confirmation is on file.

## 3. Moving a profile off PENDING

Requires, per provider: written KYB approval, verified account IDs, KYC/AML and
sanctions results, and owner approval. Only then may `status`, `kycStatus`,
`amlStatus` and `sanctionsScreening` change.

## 4. Payroll GO

A gate returns `<PROVIDER>_PAYROLL_GO` only when every requirement passes:
real identifiers, verified and active vaults, reconciled amounts, compliance,
sanctions and fraud passes, every reconciliation and money-movement control
intact, maker/checker/treasury/compliance/four-eyes/final-release approvals, and
exactly one recorded `PASS` for each of `<PROVIDER>-T01..T12` from a real run.
GO is an input to the human-operated release, not a release.
