# RB-DEAL-FINALITY-EVIDENCE-PACK-V777

## Purpose

Produce per-deal finality evidence packs (PDF-only) for **all historical and current deals
since inception**, on the locked Urban Hub letterhead. Structurally similar to payroll audit
packs but **excludes** payslip, employment contract, EMP201, and labour documents.

## Locked letterhead

- Canonical template: `c:\Users\BryanMaiden\OneDrive - Urban Hub\CI\Payslip_Template.docx`
- Config: `config/payroll/letterhead-lock.yaml`
- Env override: `KORE_PAYSLIP_TEMPLATE_PATH`

## Generator

```powershell
$env:LICK_HMAC_KEY = (az keyvault secret show --vault-name koreconfigsa --name LICK-HMAC-KEY --query value -o tsv)
$env:KORE_PAYSLIP_TEMPLATE_PATH = "c:\Users\BryanMaiden\OneDrive - Urban Hub\CI\Payslip_Template.docx"
$env:DEAL_FINALITY_PACK_TIMEOUT_S = "14400"
python Scripts/generate_deal_finality_evidence_pack.py
```

### Deal universe (merged, deduped)

| Source | Path / API |
|---|---|
| Visibility settlements | `config/portal/visibility_settlements.json` (251+ settled deals) |
| Payment history | KoreNet API `/payments/history` + local payment JSON |
| CRM pipeline | `crm.korenet.cloud/api/pipelines/deals` |

### Per-deal folder (`deals/<Beneficiary_DealId>/`)

- Deal summary
- Settlement confirmation
- Credit line confirmation
- Finality certificate
- Token reconciliation + M1 token confirmation
- Nostro + ledger reconciliation
- Proof of submission (QR), POP, transfer slip (QR)
- GPI tracker, MT103, MT950, sender/beneficiary statement extracts

### Payrun root

- `Dealrun_Bordereaux_Since_Inception.pdf`
- `Dealrun_Summary_Since_Inception.pdf`
- `Dealrun_Reconciliation_Since_Inception.pdf`

## Orchestrator registration

Registers with `sovereign_stack_orchestrator.orchestrate_generation`:

- `deal-finality-pack`
- `vault-pairing-signoff`
- `bank-integration-signoff`

## Timeout

Full since-inception generation is IO-heavy. Use a long-running shell:

- Env: `DEAL_FINALITY_PACK_TIMEOUT_S=14400` (4 hours)
- Progress logs every `DEAL_FINALITY_PROGRESS_EVERY` deals (default 25)
