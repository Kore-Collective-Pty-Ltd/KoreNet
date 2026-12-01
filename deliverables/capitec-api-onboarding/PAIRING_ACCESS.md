# Capitec Pairing — Identity & Access Guide

**Pairing ID:** `BAP-CABLZAJJ-KORE-PAYROLL-001`
**Status:** Active — pairing guard enforced on every request
**Jurisdiction:** ZA
**Issued:** 2026-11-01 · **Expires:** 2027-10-31

---

## 1. What the pairing is

The pairing is the binding between the Capitec bank node and the KoreNet edge
agent (`agent-capitec`). Every bank-side event, instruction, ledger sync and
settlement confirmation is checked against it before acceptance — it is the
fail-closed trust boundary, not a credential. There is no way to call the
agent without the pairing evaluating first.

## 2. Identity block (non-secret — safe to share)

| Field | Value |
|---|---|
| Pairing ID | `BAP-CABLZAJJ-KORE-PAYROLL-001` |
| Bank node | `capitec` |
| Edge node | `agent-capitec` |
| Bank tenant | `CABLZAJJ-TENANT` |
| KoreNet tenant | `KORE-COLLECTIVE-PTY-LTD` |
| Trust anchor | `TA-CABLZAJJ-KORE-PAYROLL-001` |
| Mandate | `MANDATE-BAP-CABLZAJJ-KORE-PAYROLL-001` |
| Delegation | `DEL-BAP-CABLZAJJ-KORE-PAYROLL-001` |
| Pairing certificate | `KSSCP-CERT-BAP-CABLZAJJ-KORE-PAYROLL-001` |
| Bound account | `1050711262` (ZAR, tag `PAYROLL`) |

> **Note on accounts:** the bound account `1050711262` is the KoreNet-side
> operating account the pairing is scoped to. The beneficiary account for the
> R100,000 deposit — `1055662995` (Capiteus Holdings, branch 450105) — is a
> separate account reached *through* the pairing, not the bound account itself.

## 3. What the pairing authorizes

**Allowed operations:**

`PAYMENT_INSTRUCTION`, `DELIVERY_STATUS`, `GPI_TRACK`, `LEDGER_SYNC`,
`RECONCILIATION`, `SETTLEMENT_CONFIRM`, `INSTRUCTION_INGEST`,
`payment_receive`, `payment_send`, `payment_instruction`,
`delivery_confirm`, `settlement_confirm`

**Message types:** `PAYMENT`, `SETTLEMENT`, `LEDGER`, `RECONCILIATION`,
`TREASURY`, `OPS`, `TECHNICAL`, `SECURITY`, `GOVERNANCE`, `COMPLIANCE`

**Ledger scopes:** `settlement`, `reconciliation`, `nostro`, `vostro`
**Settlement scopes:** `swift-mx`, `pacs008`, `rtn`, `gpi`
**Communication scopes:** `treasury`, `ops`

Anything outside this list is rejected by the guard — the pairing fails closed.

## 4. How KoreNet accesses it (internal)

The pairing manifest is mounted into the Capitec agent node at:

```
/etc/ksscp/pairing-manifest.json        (k8s deploy capitec-agent-node, ns korenet)
```

Relevant env on the agent:

- `KORENET_PAIRING_MANIFEST` — manifest path
- `KORENET_EDGE_NODE_ID=agent-capitec`, `KORENET_BANK_SLUG=capitec`
- `KORENET_BANK_KEY=CAPITEC_BUSINESS`, `KORENET_BANK_BIC=CABLZAJJ`

Every request carries a per-agent **LICK HMAC-SHA256** signature
(`X-Kore-LICK-Signature` / `-Timestamp` / `-Nonce`). The signature key lives in
Key Vault / workload identity — never inline, never in this document.

Provenance recorded on accepted events: `CAPITEC_BUSINESS` / `BANK_DELEGATED`.

## 5. How Capitec accesses it (bank side)

Public ingress for Capitec-originated traffic:

- **Callback / statement endpoint:** `https://inward-confirmations.korenet.cloud/api/v1/inward/`
  (bank-API statements, MT910, camt.054 — all evaluated under the pairing)
- **Bank connector:** `https://bankconnector.korenet.cloud` (routes to `korenet-korenet-api`)

Outbound calls to Capitec go through the `capitec-agent-node` edge service —
the outward EFT leg rides `payment_send` / `PAYMENT_INSTRUCTION` under this
pairing once Capitec issues the Corporate EFT Credit API user.

## 6. Secrets handling

The pairing identity fields above are safe to share with Capitec integration.
Signing material (LICK keys, callback tokens, client certs) is **not** in any
document — it resolves only from Key Vault / in-cluster workload identity at
runtime. If Capitec needs shared-secret material for webhook signing, it is
provisioned through KV at onboarding, never emailed or committed.

---

*Generated 2026-11-18 · KoreNet / USETTL sovereign operations ·
ref PAIR-CAPITOUS-20261118*
