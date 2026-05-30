# GFO-36 Kore Collective Payment Prep

**correlationId:** `SOV-GFO36-KORE-COLLECTIVE-20260521`

**Mode:** DRY-RUN - no live fund movement

| Payment | Amount | Status | runbookId |
|---------|--------|--------|-----------|
| E. Pappas Attorney at Law - USD 1B | USD 1,000,000,000 | **BLOCKED** | `RB-CITI-PAPPAS-1B-USD-GFO36-T0` |
| Media Law Group IOLTA - USD 10M @ Wells Fargo | USD 10,000,000 | **BLOCKED** | `RB-CITI-MLG-WF-10M-USD-GFO36-T0` |
| Media Law Group IOLTA - USD 10M @ Bank of America | USD 10,000,000 | **BLOCKED** | `RB-CITI-MLG-BOFA-10M-USD-GFO36-T0` |
| Groth Attorneys (Groth Law Firm IOLTA) - USD 600M @ JPM | USD 600,000,000 | **BLOCKED** | `RB-JPM-GROTH-600M-USD-GFO36-T0` |

## Confirmation gate

Operator must send the exact phrase per payment:

```
CONFIRM RUNBOOK EXECUTION: <runbookId>
```

## Global blockers

- API: POST /api/treasury/transfer/validate unreachable
- Beneficiary KYC/SSI: set ELAINE_D_PAPA_ATTORNEY_ACCOUNT (and related BIC/ABA env) before live run
- Citi operator approval HMAC required (approve_citibank_pacs008_1b_elaine_papa.py)
- Citibank preflight did not pass (see preflight stdout)
- Script rail mismatch: listed execute scripts default to WF/BoA sources; re-point to Citibank treasury operational (1095827401) before live run
- Sovereign override: requires full stack + override policy sign-off before execute
- Treasury capacity: confirm sovereign stack balance and corridor limits for amount tier