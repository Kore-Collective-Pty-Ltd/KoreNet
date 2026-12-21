# EFG Bank (Luxembourg) S.A. — SWIFT / H2H Onboarding

**Counterparty:** EFG Bank (Luxembourg) S.A., 56, Grand-Rue, L-2013 Luxembourg
**BIC:** `EFGBLULL` — published value. Re-verify against the bank-issued
connection sheet before any channel opens.
**Planned channel:** SWIFT FIN (`MT103`) or ISO 20022 H2H (`pacs.008.001.08`).
**Cluster:** `aks-korenet-banks-westeurope` → namespace `bank-efgblull`.
**RTN:** `efg-agent-node` (korenet namespace) + `edge-efg-westeurope`.
**Runbook:** `RB-EFG-LU-SWIFT-SUBMIT-001` — PENDING_IMPLEMENTATION.
**Beneficiary:** `BEN-EFG-902441002004` — PENDING_VERIFICATION.

Status: **awaiting bank-issued everything.** Everything below is scaffolded and
fail-closed. No value in this document is a credential.

---

## 0. The supplied document is not evidence

The beneficiary details come from a single-page "Kontoauszug" image supplied
2026-10-09. It failed internal consistency review:

| Finding | Detail |
|---|---|
| Single-day period | 02 Jul 2024 – 02 Jul 2024, zero transactions, EUR 1,000,997,523.00 balance |
| Contradictory balance | Written-out "Kontostand" of ~EUR 800.99M **dated 01 Sep 2018** — different amount, six years before the period |
| Identity mismatch | `Kontoname` is a natural person (BHIVARE DIPAK JAYSING); `Adresse` is a company (Allori Wealth "Mangement" Limited — misspelled) |
| Non-standard stamp | References "Uti Banca International SA legally integrated with EFG Bank", not an EFG verification stamp; overlaps body text |
| Self-declared assertion | "Das ist eine On-Line-Behauptung, keine erforderliche Unterschrift" — the document itself disclaims evidentiary value |

**Consequence:** the document is treated as unverified and potentially
fabricated. It supplies working names and numbers for scaffolding; it
corroborates nothing. The account must be confirmed by EFG Bank (Luxembourg)
S.A. directly — a bank-issued account confirmation, an IBAN/name verification,
or a completed nominal test transfer acknowledged by the beneficiary — before
`BEN-EFG-902441002004` leaves `PENDING_VERIFICATION`.

This pattern — a self-asserted statement showing a very large balance used to
solicit a payment — matches known advance-fee / proof-of-funds fraud
typologies. Treat escalation pressure to skip verification as a risk signal.

---

## 1. Key Vault secret names

Reserved in **`koreconfigsa`**; bound by `SecretProviderClass efg-lu-swift`
(`deploy/k8s/banks-westeurope/efg-lu-edge.yaml`). Load only bank-issued values.

| Key Vault secret | Env var | Required | Source |
|---|---|:--:|---|
| `EFG-LU-H2H-HOST` | `EFG_LU_H2H_HOST` | yes | EFG connection sheet |
| `EFG-LU-H2H-PORT` | `EFG_LU_H2H_PORT` | no | EFG connection sheet |
| `EFG-LU-H2H-USERNAME` | `EFG_LU_H2H_USERNAME` | yes | EFG onboarding |
| `EFG-LU-H2H-PASSWORD` | `EFG_LU_H2H_PASSWORD` | yes | EFG onboarding |
| `EFG-LU-H2H-HOST-KEY-SHA256` | `EFG_LU_H2H_HOST_KEY_SHA256` | **yes** | Pin, verified out-of-band |
| `EFG-LU-H2H-OUTBOUND-DIR` | `EFG_LU_H2H_OUTBOUND_DIR` | yes | EFG connection sheet |
| `EFG-LU-H2H-INBOUND-DIR` | `EFG_LU_H2H_INBOUND_DIR` | yes | EFG connection sheet |
| `EFG-LU-BENEFICIARY-IBAN` | `EFG_LU_BENEFICIARY_IBAN` | yes | Bank-issued account confirmation |
| `EFG-LU-BENEFICIARY-NAME` | `EFG_LU_BENEFICIARY_NAME` | yes | Bank-issued account confirmation |
| `EFG-LU-BIC` | `EFG_LU_BIC` | yes | Bank-issued — confirms EFGBLULL or corrects it |

Type values directly into your terminal; never into a script, a manifest or chat:

```powershell
az keyvault secret set --vault-name koreconfigsa --name EFG-LU-BENEFICIARY-IBAN --value <iban>
```

A credential-loader spec for bank key `efg_lu` still needs adding to
`tools/load_bank_credentials.py` — the names above are the contract.

---

## 2. What is deployed

Prepared (this change), not yet applied to any cluster:

| Artifact | File | State |
|---|---|---|
| Bank namespace + netpols + CSI | `deploy/k8s/banks-westeurope/efg-lu-edge.yaml` | ready to apply |
| Statement collector CronJob | `deploy/k8s/banks-westeurope/efg-lu-pipelines.yaml` | `suspend: true`, `ledgerAccounts: {}` |
| Regional edge | `deploy/k8s/efg-edge.yaml` (`edge-efg-westeurope`) | crash-loops until `efg.conf` exists in `regional-edge-nginx-emea` |
| RTN / bank agent | `deploy/k8s/efg-agent-node.yaml` (`efg-agent-node`) | runs, reports AWAITING_BANK_ISSUED_CREDENTIALS |
| Runbook | `config/runbooks/RB-EFG-LU-SWIFT-SUBMIT-001.yaml` | registered, non-executable |
| Beneficiary | `config/accounts/beneficiaries/efg-902441002004-bhivare-dipak-jaysing.yaml` | PENDING_VERIFICATION |
| Shadow prep | `Scripts/efg/prepare_efg_lu_10m_usd_shadow.py` | generates non-submittable drafts |
| Agents | `.github/agents/efg-lu-{bank,edge,rail}.agent.md` | read-only fleet observers |

---

## 3. Remaining blockers

| # | Blocker | Owner |
|---|---|---|
| 1 | LU IBAN and legal account holder unresolved (person vs company on the document). Owner attested the account 2026-10-10 — recorded in the beneficiary config; bank-side verification remains outstanding per `BENEFICIARY_INDEPENDENTLY_VERIFIED` unless the owner waives it | Owner / EFG |
| 2 | Source document failed authenticity review (section 0). Owner elected to proceed 2026-10-10 | Recorded — owner decision |
| 3 | Debtor account undefined — no funding nostro/vault named for USD 10M | Owner |
| 4 | FX handling undefined — USD instruction into EUR-denominated account | Owner / EFG |
| 5 | No EFG connection sheet — channel, host, port, pin all unknown | EFG onboarding |
| 6 | `efg.conf` missing from `regional-edge-nginx-emea` ConfigMap | KoreNet |
| 7 | `efg_lu` spec missing in `tools/load_bank_credentials.py` | KoreNet |
| 8 | `RB-EFG-LU-SWIFT-SUBMIT-001` handler not implemented or registered | KoreNet |
| 9 | KYC/AML/sanctions screening for BHIVARE DIPAK JAYSING not performed | Compliance |

---

## 4. Go-live sequence (when — and only when — blockers clear)

1. EFG issues a connection sheet; load secrets; `--check` reports READY.
2. Bank-issued account confirmation resolves IBAN + legal account holder;
   beneficiary config moves to ACTIVE.
3. Owner names the debtor account; a collected statement evidences USD 10M.
4. `efg.conf` added; `edge-efg-westeurope` goes ready; `efg-agent-node` healthy.
5. Register `RB-EFG-LU-SWIFT-SUBMIT-001` handler; dry-run end-to-end.
6. Unsuspend `efg-lu-statement-collector`; confirm a real statement ingests.
7. Only then set `EFG_LU_H2H_ENABLED=true` and run the gated runbook — signed
   approval envelope, exact confirmation phrase, PNR preflight, clear
   kill-switch — for a first live low-value payment before any $10M leg.
