# US Bank — Payment Rails

**Tenant:** `usbank` · **Host:** `usbank.bank.korenet.cloud` · **Version:** v777
**Status:** rails declared here are **enabled only via the gated runbook** (doc 06).

> All rail identifiers below (BIC, ABA/routing, account numbers, endpoints) are
> **placeholders** the operator/counterparty must supply and verify. This document
> asserts none of them as real. MT103 is hard-blocked at the connector; ISO 20022
> `pacs.008` is the payment-initiation format.

---

## 1. Rail model (KoreNet banking-rails architecture)

US Bank rails run through the KoreNet banking-rails layer
(`korenet_infrastructure/banking_rails/`). A US bank connector subclasses
`InternationalConnector` (registry-driven) or a dedicated `BankingRailConnector`, and is
wired in three places: `__init__.py`, `rail_dispatcher.py` (registry + `initialize()`),
and its own connector module. The dispatcher instantiates one connector per registered
bank and routes each instruction to the correct rail.

```mermaid
flowchart LR
  T[US Bank tenant instruction] --> D[rail_dispatcher]
  D --> C[usbank_connector]
  C -->|domestic| USR[(ACH / Fedwire / CHIPS)]
  C -->|cross-border| SW[(SWIFT pacs.008 / gpi)]
  C -.fail-closed.-> ERR[(korenet-payment-errors)]
```

## 2. Rails available to US Bank

| Rail | `BankingRailType` | Use | Format | Notes |
|---|---|---|---|---|
| ACH | `ACH` | Domestic batch credit/debit (US) | NACHA / ISO 20022 | Low-value, batched |
| Fedwire | `FEDWIRE` | Domestic RTGS (US, high-value) | Fedwire / ISO 20022 | Real-time gross settlement |
| CHIPS | `CHIPS` | Large-value USD clearing | ISO 20022 | Netting clearing house |
| SWIFT | `SWIFT_GPI` / `PACS008` | Cross-border | ISO 20022 `pacs.008.001.08` | `MT103` **hard-blocked** |
| Payment status | `PACS002` | Status reporting | ISO 20022 `pacs.002` | Reconciliation feedback |

Enable only the rails US Bank is authorised for; each enablement is a gated step.

## 3. Rail identifiers (placeholders — operator must verify)

| Identifier | Placeholder | Source of truth |
|---|---|---|
| SWIFT/BIC | `<USBANK_BIC>` | Bank-provided; verify against SWIFT directory |
| ABA / routing | `<USBANK_ABA>` | Bank-provided; verify with the bank |
| CHIPS UID | `<USBANK_CHIPS_UID>` | Bank-provided |
| Operating account | `<USBANK_ACCOUNT>` | Bank-provided (store name-only ref, never the number in repo) |
| API base URL | `<USBANK_API_BASE_URL>` | Bank-provided; verified by a live authenticated call |

> Do not fabricate any of these. They are verified during onboarding (doc 06) and stored
> as Key Vault references (doc 05).

## 4. Delivery guarantees (inherited from the v777 fabric)

Every rail instruction is: acknowledged, retriable (exponential backoff), deduplicated
(`correlationId` + `eventType`), idempotent (idempotency key), encrypted (mTLS TLS 1.3),
observable (OTel + correlationId), and **fail-closed** — on exhaustion it dead-letters to
`korenet-payment-errors` with a reason; it is never silently dropped.

## 5. Execution is gated (MACHINE LAW)

No payment or settlement executes autonomously. Every money-movement instruction requires
`CONFIRM RUNBOOK EXECUTION: <runbookId>` + PNR preflight (GO-LIVE `Armed`, kill-switch
off). Connectors fail closed on auth failure (`AUTH_FAILED`, `return False`) rather than
fabricating a connection — see the banking-rails sovereign-override gate.

## 6. Reconciliation

`pacs.002` status + bank reporting feed the SettlementReconciliationAgent
(`bank.transaction.visible`) and your tenant reconciliation summary. Mismatches route to
`korenet-settlement-errors` with `correlationId` for triage.
