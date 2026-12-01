# Capitec — Real Settlement Provisioning Checklist

> **Purpose:** authoritative, evidence-based list of exactly what must be in place for a
> KoreNet payment to **genuinely settle** at Capitec Bank (CABLZAJJ) — instead of being
> honestly **REJECTED** by `CapitecConnector` / `CapitecApiCredentialResolver`.
>
> **Status as of 2026-11-09: NOT PROVISIONED.** The rails are software-ready but not
> bank-authorized. Every `CAPITEC-*` secret in `koreconfigsa` is a `REPLACE_ME`
> placeholder; no production credentials, no bank-issued H2H endpoint, no transport
> certificate and no trusted-topology admission exist. Contains **no secret values**
> and moves **no funds**.

---

## 0. Why dispatches currently REJECT (root cause)

Two independent fail-closed layers:

1. `korenet_infrastructure/banking_rails/capitec_connector.py` → `connect()` raises
   `ConnectionError` when credentials resolve to placeholders (`REPLACE_ME`, `PENDING_*`)
   or when the API base URL is a placeholder / non-HTTP(S) value. The rail dispatcher
   (`rail_dispatcher._safe_connect`) isolates this per-rail: Capitec reports
   `connected=false` while every other rail initialises normally.
2. `KoreNet.API/Services/CapitecApiCredentialResolver.cs` → `EnsureOAuthConfigured`
   throws on missing **or placeholder** credentials; `EnsureTransportSecurityConfigured`
   throws unless a bank-issued transport certificate (`CAPITEC-TRANSPORT-CERT-PFX`)
   **or** an admitted trusted topology (`CAPITEC_TRUSTED_TOPOLOGY=true` +
   `KORENET_AP_NUMBER` + `CAPITEC_TRUSTED_TOPOLOGY_REFERENCE`) is configured.
   `CapitecApiService` now calls both guards before any token request.

The Key Vault aliases exist (created 2026-11-09) so the CSI mount and status surfaces
are complete — but every value is `REPLACE_ME` by design until Capitec issues real ones.

---

## 1. Placeholder inventory in `koreconfigsa` (all `REPLACE_ME`)

| Secret | Rail | Consumed by |
|---|---|---|
| `CAPITEC-CLIENT-ID` / `CAPITEC-CLIENT-SECRET` / `CAPITEC-API-KEY` | Production Open Banking | `CAPITEC_CLIENT_ID` / `CAPITEC_CLIENT_SECRET` / `CAPITEC_API_KEY` env (CSI) |
| `CAPITEC-H2H-CLIENT-ID` / `CAPITEC-H2H-CLIENT-SECRET` / `CAPITEC-H2H-API-KEY` | H2H (ISO 20022) | `CAPITEC_H2H_*` env (CSI) |
| `CAPITEC-H2H-API-BASE-URL` | H2H endpoint | `CAPITEC_H2H_API_BASE_URL` env — currently `PENDING_BANK_SUPPLIED_ENDPOINT` |
| `CAPITEC-H2H-AUTH-URL` | H2H OAuth endpoint | `CAPITEC_H2H_AUTH_URL` env |
| `CAPITEC-H2H-ARMED` | H2H arming flag | `CAPITEC_H2H_ARMED` env |
| `CAPITEC-API-BASE-URL` | Production endpoint | `CAPITEC_API_BASE` env |
| `CAPITEC-TRANSPORT-CERT-PFX` | mTLS client cert (base64 PKCS#12) | `CAPITEC-TRANSPORT-CERT-PFX` config |
| `CAPITEC-TRUSTED-TOPOLOGY` / `CAPITEC-TRUSTED-TOPOLOGY-REFERENCE` | Trusted-topology alternative to cert | `CAPITEC_TRUSTED_TOPOLOGY` / `_REFERENCE` env |
| `CAPITEC-SANDBOX-CLIENT-ID` / `-CLIENT-SECRET` / `-API-KEY` / `-API-BASE-URL` | Sandbox rail | `CAPITEC_SANDBOX_*` env |
| `CAPITEC-BUSINESS-CLIENT-ID` / `CAPITEC-BUSINESS-CLIENT-SECRET` | Business API credential profile | `CAPITEC_BUSINESS_*` env |

Notes:

- `api.capitecbank.co.za` (the historical default in `capitec_connector.py` and
  `CapitecApiService`) **does not resolve in public DNS** (verified 2026-11-09). It must
  not be treated as a real endpoint; the production base URL must come from Capitec's
  onboarding pack.
- `capitec-channel-id` (Teams escalation channel) is populated — that is internal
  KoreNet infrastructure, not a bank credential.

---

## 2. Bank-side work required (Capitec must do this — not agent-liftable)

1. **Issue production Open Banking / Business API credentials**
   (`client_id`, `client_secret`, `api_key`) for an approved channel.
2. **Publish the H2H endpoint** (API base URL + auth/token URL) in the onboarding pack
   and confirm which rail KoreNet is admitted to (Open Banking v1, Business API, or
   H2H file/API channel).
3. **Transport security** — either:
   - issue the KoreNet client certificate (QWAC/OBWAC, base64 PKCS#12 →
     `CAPITEC-TRANSPORT-CERT-PFX`), **or**
   - admit the KoreNet network topology: set `CAPITEC_TRUSTED_TOPOLOGY=true`, supply
     `KORENET_AP_NUMBER` (the platform ASN) and Capitec's
     `CAPITEC_TRUSTED_TOPOLOGY_REFERENCE`. KoreNet-internal certificates are not
     accepted by Capitec's gateway.
4. **Enrol + whitelist the debit accounts** for outbound payments on the approved
   channel (treasury `1560706447` retail corridor / business accounts per
   `BANK_LEDGER_REGISTRY`).
5. **Register beneficiaries** or confirm open-beneficiary rules; PayShap proxy/CoP
   enrolment if the PayShap rail is used.

Only after (1)–(5) will `connect()` / `EnsureOAuthConfigured` pass and dispatch reach
the bank.

---

## 3. KoreNet-side wiring (once Capitec issues credentials)

- Store issued values in `koreconfigsa` under the aliases in §1 — **overwrite the
  `REPLACE_ME` placeholders, never add parallel secret names.**
- The CSI `SecretProviderClass` in
  `korenet_infrastructure/banking_rails/deploy/cronjob.yaml` already maps every alias
  to its env var; no manifest change needed when real values land.
- `CAPITEC-H2H-ARMED` must be set to `true` by an authorised operator only after the
  credential set is verified — it is an internal arming flag, not bank evidence.

---

## 4. Governed arming (mandatory — even with valid credentials)

Credentials + whitelisting make settlement **possible**, not **permitted**. The money
rail stays gated. A real settlement is authorised only via:

```
CONFIRM RUNBOOK EXECUTION: <runbookId>
```

plus the **PNR preflight gate** and **sovereign authority** (multi-sig). No script, no
agent, no autonomous approval may arm or move funds.

## 5. Verifying a *real* settlement (not a fabricated one)

A payment is genuinely settled only when the ledger carries a real external
`settlement_reference` (**≠ the UETR**) **and** a real `bank_swift`, sourced from an
actual bank confirmation (EFT advice / capitec confirmation / pacs.002 `ACSC`).
Self-minted receipts and bulk-identical `settled_at` timestamps are **not**
confirmations.
