# FSCA CASP Licence Application — Crypto Asset Service Provider

Licence application package under the Financial Advisory and Intermediary
Services Act 37 of 2002 (FAIS), required because crypto assets were declared a
financial product (FSCA Declaration, 14 October 2022). Applicable to the
DLT/GCUL settlement legs described in `KORE-ZA-SAMOS-ISO20022-DLT-PROD-003`
where Kore Collective Pty Ltd renders a service to clients involving crypto
assets — advice, intermediary services, or operation of a crypto asset
platform.

Regulatory tracking: `config/certification/regulatory/fsca-casp.application.json`.

This document is **prepared, not submitted**. Submission is an owner action to
the FSCA via the FAIS licence application channel. Fields marked
`[REQUIRED — OWNER]` must be completed by an authorised signatory before
dispatch.

---

## 1. Licence basis

| Item | Detail |
|---|---|
| Applicant | Kore Collective Pty Ltd |
| Registration number | 2020/118214/07 |
| Licence sought | CASP licence under FAIS (crypto asset financial product) |
| Category | `[REQUIRED — OWNER: Cat I advice+intermediary / Cat II discretionary / other — per service offered]` |
| Services covered | `[REQUIRED — OWNER: e.g. crypto asset transfer/settlement services; custody; exchange facilitation]` |

## 2. Activities requiring the licence

1. **Advice** on crypto assets — rendering advice to clients (if applicable).
2. **Intermediary services** — receiving, holding, or transmitting crypto
   assets or fiat on behalf of clients in the course of settlement.
3. **Crypto asset platform operation** — operating a platform on which clients
   exchange or transact in crypto assets (relevant to DLT settlement legs:
   `GCUL_WHERE_CONTRACTED`, `PERMISSIONED_DLT_WHERE_CONTRACTED`,
   `ALLOWLISTED_EXTERNAL_DLT_NETWORKS`).

The manifest's DLT policy is allowlist-only with per-network certification —
the licence application must describe this control posture (see Annexure B).

## 3. Core application data

| Field | Value |
|---|---|
| Legal name | Kore Collective Pty Ltd |
| Registration number | 2020/118214/07 |
| FSP number (if already licensed for other products) | None |
| Registered address | 169 Trichardts Street, Parkrand, Boksburg, 1459 |
| Compliance officer | Thabiso Morrison Mokoena — thabiso@korenet.cloud — `[REQUIRED — OWNER: FAIS compliance officer appointment/mandate letter]` |
| Key individuals (executive) | Bryan Wayne Maiden (ID 7506255091083, CEO) — sole director per CIPC COR14.3 — `[REQUIRED — OWNER: experience/qualifications per person]` |
| External auditor | `[REQUIRED — OWNER]` |
| Bank account (business) | Kore Collective enterprise account |

## 4. Fit and proper / competency submissions

- `[REQUIRED — OWNER]` Key individuals' qualifications and experience matrix
  (FAIS fit-and-proper: honesty/integrity, competence, financial soundness)
- `[REQUIRED — OWNER]` RE1/RE5 examination records or exemption basis
- `[REQUIRED — OWNER]` Organisational structure showing CASP activities
- `[REQUIRED — OWNER]` Business plan describing the crypto asset services,
  target market, and fee model
- `[REQUIRED — OWNER]` Financial statements / capital adequacy evidence
- `[REQUIRED — OWNER]` Professional indemnity cover (if category requires)
- `[REQUIRED — OWNER]` FICA RMCP and accountable-institution details
  (cross-reference `fic-accountable-institution-registration-za.md`)

## Annexure A — DLT control posture (for the application narrative)

| Control | Manifest reference |
|---|---|
| Allowlist-only adapter policy | `dlt.adapterPolicy: ALLOWLIST_ONLY` |
| Per-network required fields | `dlt.requiredPerNetwork` (networkId, chainId/ledgerId, assetId, institutional provider, source/destination wallets, signing policy, finality policy, provider verification, production certification evidence) |
| Signing security | `securityAndCompliance.hsmOrMpcForSigning` — HSM or MPC, never inline keys |
| No silent cross-chain fallback | `dlt.silentCrossChainFallback: false` |
| Independent finality | `dlt.bankAndDltFinalityIndependent`, `finality.dltFinalRequires` |
| Evidence-driven release only | `paymentReleasePolicy.supportedSettlementEvidence.DLT` |
| Transaction monitoring + sanctions | `paymentReleasePolicy.preSubmissionRequirements` |
| Audit | `securityAndCompliance.auditLogImmutable` |

## Annexure B — Declarations

- The applicant will not onboard DLT networks absent a completed per-network
  certification pack (`config/certification/adapters/` —
  `GATE-DLT-NETWORK-ALLOWLIST-FINALITY`).
- Client asset segregation and wallet custody arrangements:
  `[REQUIRED — OWNER: custody model, wallet provider, segregation statement]`
- No client crypto assets held without the signed custody terms and disclosed
  counterparty risk: `[REQUIRED — OWNER]`

## 5. Submission record

| Field | Value |
|---|---|
| Prepared | 2026-11-21 |
| Prepared by | KoreNet engineering (config-level) |
| Submitted to | `[PENDING — FSCA FAIS licensing]` |
| Submitted at | `[PENDING]` |
| FSCA reference number | `[PENDING]` |
| FSP/CASP licence number | `[PENDING — enables client-facing DLT services]` |
