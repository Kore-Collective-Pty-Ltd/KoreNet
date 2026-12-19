# Consolidated Position Post — Universal Settlement Batch 2026-11-09/10

Generated: 2026-11-10 (UTC, updated post-renewal). Source: live `fabric.TreasuryReservations`, `fabric.TreasuryTransfers`, escrow settlement records, `fabric.kore_id_anchors`, and batch evidence JSON in this directory.

**Scope:** six governed payment legs — 1× USD 9,500,000 (GAB H2H) + 5× USD/ZAR 7,777,777.77 — processed through the Universal Settlement pipeline with VectorZulu proposals, treasury reservations, internal escrow settlement, and dual sign-off.

**Honesty clause:** `SETTLED_INTERNAL` is an internal universal-ledger release. `BankCreditConfirmed=false` on every leg — no external beneficiary bank credit has been evidenced. GAB instruction `GFS-13a9df67-3bd4-4387-8950-e90901ef2182` remains `ACCEPTED`/`AWAITING_SETTLEMENT` on the GAB side.

---

## Position summary

| # | Kore ID | Beneficiary | Amount | Proposal | Reservation | Internal settlement | Bank credit |
|---|---------|-------------|--------|----------|-------------|---------------------|-------------|
| 1 | KORE-GAB-CYRUS-USD-9500000 | Cyrus Technology (Pty) Ltd — Capitec 1053638477 / GAB-LGR-CYRUS-USD-201516062407 | USD 9,500,000.00 | VZ-PROP-9a490fd3b5544d3c812c0f27 — AUTHORIZED_PENDING_RUNBOOK | 97956978-0262-425a-9560-9499acc1c321 � COMMITTED | Escrow 0x85f9…a845 SETTLED_INTERNAL | NOT CONFIRMED |
| 2 | KORE-EIB-KHADIJA-USD-7777777 | Khadija Islam Trading L.L.C — Emirates Islamic 3708501517102 (MEBLAEAD) | USD 7,777,777.77 | VZ-PROP-8550ad4344b94f10a2add623 — AUTHORIZED_PENDING_RUNBOOK | 693b2113-5e32-4830-9596-5a287a63c62f � COMMITTED | Escrow 0x2b02…22aa SETTLED_INTERNAL | NOT CONFIRMED |
| 3 | KORE-FNB-BWMAIDEN-ZAR-7777777 | Bryan Wayne Maiden — FNB 63143136273 (FIRNZAJJ) | ZAR 7,777,777.77 | VZ-PROP-c4652b29b6a846e4b1687ae5 — AUTHORIZED_PENDING_RUNBOOK | 240a4697-d0d7-4c16-8a1b-62923428111a � COMMITTED | Escrow 0xe3db…3370 SETTLED_INTERNAL | NOT CONFIRMED |
| 4 | KORE-FNB-KORECHAIN-ZAR-7777777 | Kore Chain Pty Ltd — FNB 63193784006 (FIRNZAJJ) | ZAR 7,777,777.77 | VZ-PROP-5c01111bcd6b4d2b87d0ff1b — AUTHORIZED_PENDING_RUNBOOK | 95fa0c53-335c-4e47-8e6f-c91a93956b6d � COMMITTED | Escrow 0x593f…c81d SETTLED_INTERNAL | NOT CONFIRMED |
| 5 | KORE-FNB-KORECOLL-ZAR-7777777 | Kore Collective Pty Ltd — FNB 63193789155 (FIRNZAJJ) | ZAR 7,777,777.77 | VZ-PROP-87854b0d46e84857b02c29ca — AUTHORIZED_PENDING_RUNBOOK | 592ac64d-21dc-4682-bf6f-479b1412b6b4 � COMMITTED | Escrow 0xfec5…ad64 SETTLED_INTERNAL | NOT CONFIRMED |
| 6 | KORE-CABL-KORECOLL-ZAR-7777777 | Kore Collective Pty Ltd — Capitec 1053597150 (CABLZAJJ) | ZAR 7,777,777.77 | VZ-PROP-f4b559ffa8b54e2fb8d42338 — AUTHORIZED_PENDING_RUNBOOK | ca671a89-a4c3-4c75-9bd6-32aa80e83525 � COMMITTED | Escrow 0xb78e…b2cf SETTLED_INTERNAL | NOT CONFIRMED |

\***Reservation renewal (2026-11-10):** original 15-min TTL reservations lapsed and were expired/released. Fresh reservations were created via the legacy governed endpoint and immediately committed � all six now `COMMITTED` (durable holds, `CommittedAt` 2026-11-10 13:49 UTC). Committed reservations do not expire.


## Vault positions

| Vault | Legs drawn | Total reserved (stale) |
|-------|-----------|------------------------|
| WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203 (USD) | Cyrus 9.5M + Khadija 7.777M | USD 17,277,777.77 |
| FNB-ZAR-VAULT-TREASURY-627921 (ZAR) | BW Maiden + KoreChain + KoreCollect FNB + KoreCollect Capitec | ZAR 31,111,111.08 |

## Evidence anchors

- `ACK_POSTING_ACCEPTED` anchors present in `fabric.kore_id_anchors` for all six legs (internal posting acceptance only — NOT beneficiary-bank credit).
- Cyrus anchor was backfilled 2026-11-09 from `audit_trail` `UniversalEscrowReleaseExecuted` after the original write failed on the pre-widening `uetr` column; repair recorded as `KoreIdAnchorBackfill` audit row.
- Dual sign-off per leg: legal signature (bryan@korenet.cloud, `legal_alternate`) + treasury owner-override markers (roster treasury signers unavailable — recorded transparently as non-LICK overrides).
- Audit trail: `UniversalEscrowReleaseExecuted`, `EscrowTreasuryOwnerOverride`, runbook correlations per leg.

## What is NOT proven

- No `ACK_BENEFICIARY_CREDITED` on any leg.
- `SwiftDispatchSucceeded=false`, `BankCreditConfirmed=false` on all escrows.
- No MT910/pacs.002/camt.054/MT199 credit advice received at `settlement@korenet.cloud`, `integration@korenet.cloud`, `bryan@korenet.cloud`, or `acbops@korenet.cloud` (checked 2026-11-10).
- GAB settlement-evidence endpoint has received no external settlement proof for `GFS-13a9df67-…`.

## Outstanding actions

1. ~~Owner decision: commit or release~~ DONE � six reservations renewed and COMMITTED 2026-11-10.
2. External rail dispatch per leg (separate governed runbook) if/when real bank payment is required.
3. Monitor settlement aliases + `acbops@korenet.cloud` ingestion for bank ACKs.
4. Commits `32e1c42f67`, `da0d918602`, `3d29fda2ee` on `fix/omega-portal-img` are local-only.
