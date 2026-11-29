# PAYMENT ORDER — AJ HIEPNER INC (RMB Private Bank)

**STATUS: DRAFT INSTRUCTION — PENDING BENEFICIARY RE-VERIFICATION + GATED EXECUTION**

KoreNet Treasury Operations · 12 October 2026

## Payment Details

| Field | Value |
|---|---|
| Instruction ID | GLOBALPI-OUT-20261012-007 |
| Runbook | RB-FNB-RMB-JIHF-ZAR2500000000-001 (config/runbooks/RB-FNB-RMB-JIHF-ZAR2500000000-001.yaml) |
| UETR | Assigned at bank submission |
| Rail | FirstRand intra-group book transfer (beneficiary BIC = FIRNZAJJ) — bank to confirm; else domestic RTGS/SAMOS |
| Amount | ZAR 2,500,000,000.00 |
| Source | FNB Treasury (ZAR) — owner-designated treasury account |
| Beneficiary | AJ HIEPNER INC (reg. 2012/080753/21) |
| Beneficiary Bank | RMB Private Bank, a division of FirstRand Limited |
| Beneficiary Account | 62643029003 — RMB PRIVATE BANK JURISTIC ACCOUNT |
| Branch | 258605 — FNB PRIVATE WEALTH SANDTON |
| Beneficiary BIC | FIRNZAJJ |
| Reference | JIHF NPC |
| BoP Code | 297 — Other Business — Sovereign (standing default, config/payments/bop-reporting-defaults.yaml) |
| Settlement | T+0 target |
| Beneficiary Record | config/beneficiaries/aj-hiepner-inc-rmb.yaml |

## Pre-Execution Checklist

- [x] Beneficiary account verified — owner confirmed 2026-10-12 (proof
      supplied). Record bank-side verification reference in Tracking.
- [ ] Sanctions/AML screening CLEAR on beneficiary.
- [ ] FNB treasury source account confirmed + funded (bank-confirmed balance).
- [ ] Signed approval envelope + owner confirmation phrase (commit gate).
- [ ] BoP 297 declaration prepared for SARB reporting via authorised dealer.

## Tracking

Once submitted through the bank channel, record the bank-issued TRN / UETR
here. The bank-issued proof of payment supersedes this document. This
document evidences the instruction as prepared through the governed KoreNet
channel; it is not itself a bank-issued proof of settlement.

## Audit

Prepared 2026-10-12 on owner instruction. Money movement remains gated:
confirmation phrase + PNR preflight + funded-source verification required
before any submission to the bank channel.
