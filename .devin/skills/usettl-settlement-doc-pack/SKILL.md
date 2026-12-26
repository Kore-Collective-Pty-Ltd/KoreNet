---
name: usettl-settlement-doc-pack
description: Generate the official document pack for a settled USETTL Node Desk crossing — payment order, proof of payment (POP), bank evidence annex, and customer-copy pacs.008 (PDF + ISO 20022 XML). Use after a crossing reaches SETTLED and the escrow/universal-settlement release completes, when the owner asks for settlement documents, POP, pay order, bank evidence, or pacs.008 artifacts.
---

# USETTL Settlement Document Pack

Produces the customer-facing paper trail for a USETTL settlement executed via
Node Desk (`crossing_create → crossing_match → crossing_settle` → escrow
dual sign-off → `dispatch-bank-leg` universal settlement).

## What it emits

Given a settlement spec JSON (see `settlement-spec.example.json`), the
generator writes to an output directory:

1. `<ref>-Payment-Order.pdf` — USETTL payment order: debtor/creditor blocks,
   amount in words, all settlement references, signature blocks.
2. `<ref>-Proof-of-Payment.pdf` — POP: settlement summary, TRN, UETR, escrow
   id, posting receipts, timeline.
3. `<ref>-Bank-Evidence.pdf` — evidence annex: every artefact id (crossingId,
   postingIds, auditHash, LICK sig, ASTL id, treasury hold, orchestrationId,
   consolidated hash), ledger postings, escrow execution summary, sign-off
   record, provenance statement.
4. `<ref>-pacs008-customer-copy.pdf` — official customer copy of the pacs.008
   credit transfer message.
5. `<ref>-pacs008.001.08.xml` — the pacs.008.001.08 message itself.

## Usage

```bash
python generate_settlement_pack.py settlement-spec.json --out <dir>
```

## Spec fields

Required: `reference`, `crossingId`, `amount`, `currency`, `valueDate`,
`debitAccount` {accountId, accountName, bankName, bic, branch},
`creditAccount` {same shape}, `trn`, `uetr`, `settledAt`.

Escrow block (optional but expected for full packs): `escrowOnChainId`,
`escrowAddress`, `escrowContractHash`, `atomicSettlementTransactionId`,
`treasuryHoldId`, `bankInstructionReference`, `clientPortalRef`,
`orchestrationId`, `consolidatedHash`, `signers` {treasury, legal + roles},
`postingReceipts` [{postingId, leg, accountId, vaultId, amount, auditHash,
postedAt}], `emperorSatoshiDispatch` {correlationId, planId},
`provenanceNote` (free text — state honestly what rail settled the payment).

## Rules

- Only generate from verified settlement data — pull it from
  `crossing_status`, `/api/escrow-db/settlement/status`, and connector
  `ledger/state`. Never invent TRN/UETR/posting IDs.
- Label the rail honestly: universal settlement = ULL credit + broadcast;
  connector `posting/execute` entries are `CONNECTOR_LEDGER_ONLY` vault
  mirrors, not bank-side confirmation. The pack must not claim bank-rail
  confirmation that did not happen.
- pacs.008 SttlmInf is omitted for internal/universal-settlement book
  transfers (no external settlement method applies); remittance carries the
  USETTL reference.
