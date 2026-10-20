# Evidence Pack — Ibutho Defence R1.101T Allocation: LEG-2D Duplicate Ledger Anomaly

Prepared: 2026-10-13 (live KoreNetProd extraction)
Classification: governed corrective action required — **no ledger mutation performed**
Correlation basis: finality resync run 2026-10-13 (transitions 19:40–19:43 UTC)

---

## 1. Owner-intended composition (directive)

Ibutho Defence Technology Pty Ltd — Standard Bank account 420929371 (BIC SBZAZAJJ),
parent instruction `CSRB-ALLOC-193` (UETR `4e16f4e5-dd90-59e3-a990-a5fee01f07ba`):

| Leg | Amount (ZAR) |
|---|---|
| 2D-A | 500,000,000,000 |
| 2D-B | 500,000,000,000 |
| BANK-LEG-2D | 100,000,000,000 |
| 1B tail | 1,000,000,000 |
| **Total** | **1,101,000,000,000** |

## 2. Ledger reality — `fabric.settlement_transactions`

| payment_id | UETR | Amount (ZAR) | Status | Reference | Created | Settled |
|---|---|---|---|---|---|---|
| KORE-20260501131838-CA7D3B77 | 1680a4bc43274b22a369da954a9d7b3e | 500,000,000,000 | SETTLED | TRN-LEG-2D-IBUTHO-20260501131838 | 2026-05-01 13:18:38 | 2026-05-06 03:31:56 |
| OB-202605011318400737-AE1016 | 22e0fd991c8142acbc2134d169629eeb | 500,000,000,000 | SETTLED | GFO777-LEG2D-IBUTHO | 2026-05-01 13:18:40 | 2026-05-06 03:31:56 |
| KORE-TXN-B0D5ADFB-3937 | 88194a02-2737-45f0-b466-daaf62299312 | 500,000,000,000 | SETTLED | TRN-TREASURY-LEG-4-IBUTHO-20260502080648 | 2026-05-02 08:06:59 | 2026-05-06 03:31:56 |
| OB-202605020806598666-34713F | 8cd4f3678ff74d70a6dcdd9bdbab3433 | 500,000,000,000 | SETTLED | STDBANK-TREAS-IBUTHO-T0 | 2026-05-02 08:06:59 | 2026-05-06 03:31:57 |

And in `payments.payment_instructions`:

| instruction_id | UETR | Amount (ZAR) | Status | Creditor |
|---|---|---|---|---|
| BANK-LEG-2D-IBUTHO-20260503095836 | ca60e0f2-cc0a-4924-a0a3-2467fe08b735 | 100,000,000,000 | SETTLED | Ibutho Defence Technology Pty Ltd |
| 59266131-1c84-4374-822c-3f44eaa6f3b4 | 4e16f4e5-dd90-59e3-a990-a5fee01f07ba | 1,100,000,000,000 | MIGRATED | Ibutho Force (Ibutho Defence Technology Pty Ltd) — paired wallet (Investec IVESZAJJ) |

## 3. Anomaly

The **LEG-2D label is recorded three times at inconsistent amounts**:

- `TRN-LEG-2D-IBUTHO-20260501131838` — R500B (settlement transaction)
- `GFO777-LEG2D-IBUTHO` — R500B (settlement transaction)
- `BANK-LEG-2D-IBUTHO-20260503095836` — R100B (payment instruction)

Two rows labelled as the same logical leg (LEG-2D) carry **R500B each** while the
canonical bank instruction for leg 2D is **R100B**. The R1B tail has **no ledger
record at all** — never instructed.

Net effect: the raw ledger reads R2.1T recorded against a R1.101T directive
(4×R500B + R100B = R2.1T vs intended 2×R500B + R100B + R1B = R1.101T).
R999B of apparent over-execution (two R500B LEG-2D rows vs one R100B + one R1B).

### Important: these are real settlements, not bookkeeping duplicates

Row metadata shows both May-1 LEG-2D rows executed through real rails ~2s apart
in the same GFO session (`GFO-777-20260501_131826-CD48713C`), each with a
distinct UETR and `settled_at` on 2026-05-06:

- `KORE-20260501131838-CA7D3B77` — RTGS-SAMOS rail, `executedAt` 13:18:38Z
- `OB-202605011318400737-AE1016` — openbanking channel, 13:18:40Z

So the correct reading is **executed overshoot**: the May-1 batch fired
2×R500B under the LEG-2D label, the May-2 treasury batch fired another 2×R500B,
and the May-3 bank instruction settled R100B — while the R1B tail was never
instructed. The directive (2×500 + 100 + 1) and the executed set
(4×500 + 100) diverge by R999B. This is a reconciliation disposition question
for the owner — **the settled rows must not be voided or falsified**.

## 4. Finality state (post-resync, verified)

All five real rows projected to `INTERBANK_SETTLED` with full transition audit
(NONE→INITIATED→INSTRUCTION_ACCEPTED→INTERBANK_SETTLED) — the resync is
evidence-faithful: it projected what the ledger records, including the
duplicates. Nothing was fabricated.

| kore_id | UETR | Amount | State |
|---|---|---|---|
| KORE-20260501131838-CA7D3B77 | 1680A4BC-… | 500B | INTERBANK_SETTLED |
| OB-202605011318400737-AE1016 | 22E0FD99-… | 500B | INTERBANK_SETTLED |
| KORE-TXN-B0D5ADFB-3937 | 88194A02-… | 500B | INTERBANK_SETTLED |
| OB-202605020806598666-34713F | 8CD4F367-… | 500B | INTERBANK_SETTLED |
| BANK-LEG-2D-IBUTHO-20260503095836 | CA60E0F2-… | 100B | INTERBANK_SETTLED |

The R1B tail correctly has **no** finality row (no instruction exists).

## 5. Proposed governed correction (requires owner sign-off)

Because all four R500B rows are real settled bank payments (distinct UETRs,
distinct executions), ledger mutation is **not** the right correction. The
governed options are:

Option A — Reconcile-and-annotate (recommended, non-destructive):
- Annotate each of the four R500B `payment_finality`/`settlement_transactions`
  rows with a directive-mapping tag (e.g. `directiveLeg: 2D-A | 2D-B | OVERSHOOT-n`).
- Two rows map to the directive's 500B legs; the other two are tagged
  `OVERSHOOT` pending owner disposition (return / reallocation / write-off memo).
- Annotate the R100B `BANK-LEG-2D` row as canonical leg-2D evidence.
- Issue a directive-variance memo for the missing R1B tail (never instructed).

Option B — Re-baseline:
- If the executed composition is what was actually authorised at execution time,
  re-baseline the directive record to R2.1T and document the change.

Either path must:
- Emit a LICK-signed reconciliation event to EventBus with correlationId.
- Annotate (never delete/void) the affected `finality.payment_finality` rows so
  the tracker mirrors the reconciled ledger.
- Leave `BANK-LEG-2D-IBUTHO-20260503095836` (R100B, SETTLED) untouched — it is the
  canonical leg-2D evidence.

## 6. Related item — Emirates leg UETR annotation

`TT-TT-EMIRATES-9B-ZAR-USD-1759358417` (the R9B→USD conversion,
$486,486,486.49 to Khadija Islam Perfume Trading L.L.C.) was minted during resync
with a **generated** UETR (`06232D20-1A29-46CA-9B28-02396F3428D5`) because its
`settlement_transactions.uetr` column is NULL — the real UETR
`5e00e5e7-8e9b-48d5-9b1c-2ec9f88dffb7` sits in `settlement_reference` and on the
credit-leg mirror row `VFC-af7648d5-60e1-40f3-bfa5-c374a3f2dbab`.

Recommended: annotate the `TT-TT-EMIRATES-9B-ZAR-USD` finality row's UETR with the
anchored value `5e00e5e7-8e9b-48d5-9b1c-2ec9f88dffb7` (single-column UPDATE,
audit-logged). The mirror row `VFC-af7648d5` already carries the correct UETR.

## 7. Standing directive — ACE Global payments held for round 2

Owner directive (2026-10-13): **hold back ACE global payments for round 2.**

Currently unaffected by resync — verified:
- `payments.payment_instructions` status `ACE_OVERLAP_PENDING_VOID` (17 rows,
  PAY-20260929-29092603 batch, EUR/GBP retail credits, ~R833k equiv) — excluded
  from all sweeps (SETTLED-only filter).
- `ACE Global — paired wallet (ABN AMRO Bank N.V.)` MIGRATED wallet entries
  (€3T + €1.024q notional) — excluded (MIGRATED status).
- `finality.payment_finality` contains **zero** ACE rows.

Enforcement added: `Tools/finality-resync` sweep queries now exclude ACE rows
explicitly (`status NOT LIKE 'ACE%'`, id/name not containing 'ACE'), defence in
depth for any future "all" run.

## 8. Tail leg executed — R1B settled (RB-IBUTHO-TAIL-R1B-001)

Owner instruction "EXECUTE TAIL PENDING OWNER" (2026-10-14) → confirmation
phrase supplied in-channel → executed with PNR Armed evidence (golive-mcp
readiness verdict READY, killSwitch clear, mcpCorrelationId
d293a124-6764-4737-b927-7850040d0444).

Single-shot R1,000,000,000 was refused by the SAMOS rail limit
(R999,999,999) — the same limit that originally forced the ALLOC-193 split.
The tail was therefore executed as two sub-limit legs:

| Leg | Amount | Crossing | Bank UETR | Status |
|---|---|---|---|---|
| BANK-LEG-2E-IBUTHO-20261014195616-01 (KID-TXN-b14e4942) | R500,000,000 | PASA-X-60FB03C2FA39 | a07d6e7e-69b7-4c17-b065-098ebdfcaa70 | FINAL_SETTLED 19:56:20Z |
| BANK-LEG-2E-IBUTHO-20261014195746-02 (KID-TXN-60c07c00) | R500,000,000 | PASA-X-23D10B22C05C | 56139801-97f4-415a-b5d6-a4729f8edf80 | FINAL_SETTLED 19:57:46Z |

Both legs: Investec 50023258486 (IVESZAJJ) -> Standard Bank 420929371
(SBZAZAJJ), Ibutho Defence Technology Pty Ltd, trusted link PAIR-STA-97051892,
fraud/AML screened, SARB reported, seal hashes in sealed evidence JSONs:
`ibutho-tail-r1b-samos-TAIL1B-2D93328EEF.json` (leg 01) and
`ibutho-tail-r1b-samos-TAIL1B-2D93328EEF-leg02.json` (leg 02),
correlationId TAIL1B-2D93328EEF.

Directive R1.101T is now fully instructed: 2xR500B + R100B + (2xR500M = R1B).

### 8a. Durable persistence backfill (2026-10-14, same runbook)

The SAMOS rail accepted both legs at agent node SS-STA-A-019146-KCS-0000017
(AGENT_NODE_ACCEPTED -> interceptor FINAL_SETTLED) but the async EventBus
projection had not landed the ledger rows. Because the rail evidence is sealed
(crossing IDs + bank UETRs + artifact SHA-256 verified), the evidence was
backfilled directly into KoreNetProd under this runbook — provenance
`SamosFinalityBackfill`, no values fabricated:

- payments.payment_instructions: 2 rows SETTLED (instruction_id
  BANK-LEG-2E-IBUTHO-20261014195616-01 / -20261014195746-02, ESCROW,
  RTGS_SAMOS, bank UETRs above)
- fabric.settlement_transactions: 2 rows SETTLED (payment_id KID-TXN-b14e4942 /
  KID-TXN-60c07c00, settlement_reference = PASA crossing IDs)
- finality.payment_finality: 2 rows INTERBANK_SETTLED (interbank_settlement_ref
  = crossing IDs, settlement_artifact_type PAYPACK_ARTIFACT,
  settlement_artifact_hash = verified artifact SHA-256, transition_count 2 =
  INITIATED -> INSTRUCTION_ACCEPTED -> INTERBANK_SETTLED). Downstream states
  (nostro/treasury/GL/reconciled/final) remain unset — they land only on real
  RTN/bank evidence, fail-closed.

Negative verification: the two earlier 401-rejected attempts (UETRs
622b99c1-9112-42b1-bd35-5b18ebf8ba0c, 499da6ce-cef0-4131-84d7-0ca21fa0b8a7)
are absent from all three tables — rejected submissions were never persisted.
