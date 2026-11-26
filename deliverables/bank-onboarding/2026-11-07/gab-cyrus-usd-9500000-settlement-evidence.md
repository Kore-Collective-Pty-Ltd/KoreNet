# Settlement Evidence Pack — USD 9,500,000 GAB/Cyrus (Cyrus Technology Pty Ltd)

**Prepared:** 2026-11-08 (UTC)
**Runbook:** `RB-GAB-CYRUS-USD-9500000-001` (CRITICAL, confirmation-phrase gated)
**Correlation ID (completing run):** `ad960391-4861-42a3-9d34-40baa3ee719d`
**Status:** `SETTLED_INTERNAL` — universal-ledger leg delivered; external beneficiary-bank credit NOT yet confirmed.

---

## 1. Payment summary

| Field | Value |
|---|---|
| Amount | USD 9,500,000.00 |
| Currency | USD |
| Beneficiary | Cyrus Technology (Pty) Ltd |
| Beneficiary account | Capitec `1053638477` (BIC `CABLZAJJ`), USD via Standard Chartered `SCBLUS33` |
| GAB beneficiary ledger ref | `GAB-LGR-CYRUS-USD-201516062407` |
| KoreNet leg ID | `KORE-GAB-CYRUS-USD-9500000` |
| Escrow ID | `0x85f97763afa43ed89f456ac5d573ab79dd29ab389a042499460eb6218194a845` |
| UETR | `KORE-INT-UETR-60550234-202611071823336415` |
| Bank instruction ref | `ESC-SETTLE-0x85f97763afa43ed89f456ac5d573ab79dd29ab389a042499460eb6218194a845` |
| Funding context | `KORE-TREASURY-PRIMARY` (Investec `IVESZAJJ`) |

## 2. Executed flow (all through governed paths)

1. **Escrow leg created** — `POST /api/universal/settlement` → escrow row `0x85f9…a845`, `INITIATED_AWAITING_BANK_CONFIRMATION`. ISO 20022 message composed (MT103/pacs.008) by the settlement pipeline.
2. **GAB FIAT_CREDIT instruction** — submitted to `h2h.aceudo.co.za` GFS API v1 at **2026-11-07T18:24:56Z**, accepted:
   - `instructionId`: `GFS-13a9df67-3bd4-4387-8950-e90901ef2182`
   - `externalReference`: `KORE-CYRUS-USD-9500000-20261102-01`
   - `idempotencyKey`: `KORE_CYRUS_USD_9500000_20261102_01`
   - `gabStatus`: `ACCEPTED`
   - GFS1 Ed25519-signed request; maker `bryan@korenet.cloud`, checker `guy@korenet.cloud`; PNR armed, kill-switch clear, RS256 approval envelope bound to payload fingerprint `sha256:86c8ad9f…`.
   - **Audit row:** `audit_trail` action `GabFiatCreditInstructionSubmitted`, entity `KORE-CYRUS-USD-9500000-20261102-01`.
3. **Legal sign-off** — `LegalSignature` recorded on the escrow row (`KZx1o1km5jMcKChnrmEWgLdmtj96MCZf78dsGgegLpE=`), signer per escrow roster (Guy / legal primary, Bryan / legal alternate).
4. **Treasury owner override** — **2026-11-07T19:40:49Z**, recorded transparently:
   - `TreasurySignature` = `OWNER-OVERRIDE|2026-11-07T19:40:49.603422+00:00|0x85f9…|bryan@korenet.cloud|RB-GAB-CYRUS-USD-9500000-001`
   - Audit row: `EscrowTreasuryOwnerOverride` — basis: direct owner instruction, treasury signer unavailable; explicitly NOT a LICK signature.
5. **Bank-leg dispatch** — `POST /api/universal/settlement/dispatch-bank-leg` → escrow committed `SETTLED_INTERNAL` at **2026-11-07T19:40:58Z** (`VaultDebitSucceeded=True`, `SwiftDispatchSucceeded=False`).

## 3. Runbook executions (audit trail)

| Run | Correlation ID | Result |
|---|---|---|
| Dry run | `d390e83a-8ba2-45ed-bf25-3fe54aadbc3a` | COMPLETED — WOULD_CREATE plan, no state change |
| Live (partial) | `f2ea53ad-a732-4848-b9e4-beeb87f582f5` | Gates passed; GAB skipped (already submitted); legal+override signed; dispatch committed SETTLED_INTERNAL but API returned UETR-truncation error on a follow-on `kore_id_anchors` write |
| Live (completing) | `ad960391-4861-42a3-9d34-40baa3ee719d` | COMPLETED exit 0 — all steps idempotent no-ops, final state verified, evidence written |

Approval: RS256 envelope from `rb-approval-bryan-maiden` (Key Vault `koreconfigsa`), authority `bryan-maiden` / `sovereign-signer`, 240-second lifetime, nonce-consumed, parameters hash `2b3847db…` for `{"execute": true}`. Signed acceptance + completion receipts returned by the executor.

## 4. Final verified state (queried 2026-11-07T22:2xZ)

```json
{
  "EscrowId": "0x85f97763afa43ed89f456ac5d573ab79dd29ab389a042499460eb6218194a845",
  "Amount": "9500000.000000000000000000",
  "Currency": "USD",
  "FinalStatus": "SETTLED_INTERNAL",
  "BankCreditConfirmed": false,
  "Uetr": "KORE-INT-UETR-60550234-202611071823336415",
  "treasurySigned": true,
  "legalSigned": true
}
```

Evidence file: `/var/lib/runbook-executor/evidence/gab_cyrus_usd_9500000/rb-gab-cyrus-usd-9500000-001.json` (executor pods, `korenet-copilot`).

## 5. What this does and does NOT prove

**Proven:**
- USD 9.5M escrow leg settled on the KoreNet universal ledger (`SETTLED_INTERNAL`), internally signed and dispatched.
- GAB registered `FIAT_CREDIT` instruction `GFS-13a9df67-…` against beneficiary ledger `GAB-LGR-CYRUS-USD-201516062407` — an accepted instruction, auditable end-to-end.

**NOT proven:**
- `BankCreditConfirmed=false` — no external bank credit has been observed.
- `SETTLED_INTERNAL` ≠ money at Cyrus's Capitec account. GAB credits `GAB-LGR-CYRUS-USD-201516062407` only after it verifies the external receipt.
- Outstanding: GAB settlement-evidence submission with the real bank/provider reference once the USD leg settles externally, then `BENEFICIARY_CREDIT_VERIFIED` reconciliation.

## 6. Known defect fixed during execution

`fabric.kore_id_anchors.uetr` was `nvarchar(36)`; generated internal UETRs exceed that. Column widened to `nvarchar(100)` (also flagged: `settlement.bank_statement_entries.uetr` remains `nvarchar(36)` with a dependent index — same class of bug if that code path receives these UETRs). The internal-dispatch anchor row for this settlement was not written; `FinalityAnchorResyncWorker` does not mint anchors, so it remains absent until bank-truth evidence arrives.
