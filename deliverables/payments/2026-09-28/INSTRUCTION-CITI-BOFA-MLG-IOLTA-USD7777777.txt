# PAYMENT INSTRUCTION — OPERATOR PLACEMENT REQUIRED

**Runbook:** RB-CITI-BOFA-MLG-IOLTA-FEDWIRE-USD7777777-001
**Generated:** 2026-09-28 (UTC)
**Mode:** Manual bank placement — KoreNet transmits no bank instruction.
**Status:** INSTRUCTION PREPARED — awaiting authorised operator placement at Citibank and IMAD/debit+credit evidence.
**Placement desk:** Citibank wire desk — relationship manager Michael Berkowitz.

## Instruction

| Field | Value |
|---|---|
| Ordering institution | Citibank, N.A. (CITIUS33) |
| Debit account | 1095827401 (USD treasury operational) |
| Debit treasury ref | SOV-CITIUS33-USD-TREASURY |
| Source vault | CITIUS33_CORRIDOR |
| Amount | USD 7,777,777.77 |
| Rail | FEDWIRE — same-day final, no ACH return window |
| Beneficiary name | Media Law Group Inc IOLTA Attorney Trust Account |
| Responsible attorney | Laura Ann Lavi, Esq. |
| Beneficiary bank | Bank of America (BOFAUS3N) |
| Beneficiary account | 138135116634 |
| Beneficiary wire routing | 026009593 (Fedwire; ACH routing 125000024 refused on this rail) |
| Beneficiary address | 999 N Northlake Way, Suite 207, Seattle, WA 98103 |
| Payment reference | KORE COLLECTIVE LEGAL FEES AND PROPERTY |
| Remittance must state | ON BEHALF OF KORE COLLECTIVE PTY LTD |
| Client of record at firm | Kore Collective Pty Ltd (reg. 2020/118214/07) |

## ⚠ HOLD — beneficiary account collision unresolved

**Do not release this wire until resolved.** The BofA account number the firm
states for its IOLTA trust (`138135116634`) is the same number KoreNet records
as its own Bank of America treasury corridor account
(`SOV-BOFAUS3N-138135116634`). A twelve-digit collision is not coincidence —
either KoreNet has recorded a third party's trust account as its own treasury,
or the firm's document is wrong.

Before placement the operator MUST obtain Bank of America confirmation of who
holds `138135116634`. The canonical payment record carries risk flag
`BENEFICIARY_COLLISION_UNRESOLVED`; evidence of resolution must be attached
before the record may leave `PENDING_EVIDENCE`.

## Execution contract (fail-closed)

1. Resolve the account collision with BofA first (above).
2. Authorised operator places the Fedwire instruction at Citibank (dual approval required).
3. KoreNet records reserve-before-instruction on the vault ledger.
4. Source funding: cleared funds only — the Citi credit line/overdraft must NOT fund this trust deposit.
5. Commit only on credit evidence: Citi debit advice AND Fed reference (IMAD) AND BofA IOLTA credit advice.
6. Timeout or ambiguous response = UNKNOWN — requires bank inquiry, never auto-commit.
7. No settlement document may be produced before credit confirmation.

## Trust account controls (IOLTA)

- Segregated client trust: commingling prohibited, overdraft prohibited.
- Disbursement authority: responsible attorney on client instruction.
- Balance must not be counted as Kore Collective spendable treasury, corridor or settlement liquidity, or collateral while in trust.

## Known limitation

No live Citi Fedwire submission endpoint exists in the executor. KoreNet
transmits nothing; placement is a human action in Citibank's channel.
KoreNet's role is reservation, recording, and evidence intake.
