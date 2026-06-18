# RB-PAYROLL-FULL-AUDIT-PACK-V777

## Purpose

Produce a comprehensive per-employee payroll audit pack (PDF-only) on the locked
**Urban Hub `Payslip_Template.docx`** letterhead, plus payrun root bordereaux,
summary, and reconciliation documents.

## Locked letterhead

- Canonical template: `c:\Users\BryanMaiden\OneDrive - Urban Hub\CI\Payslip_Template.docx`
- Config: `config/payroll/letterhead-lock.yaml`
- Env override: `KORE_PAYSLIP_TEMPLATE_PATH` (must point to the same file in production)

## Generator

```powershell
$env:LICK_HMAC_KEY = (az keyvault secret show --vault-name koreconfigsa --name LICK-HMAC-KEY --query value -o tsv)
$env:KORE_PAYSLIP_TEMPLATE_PATH = "c:\Users\BryanMaiden\OneDrive - Urban Hub\CI\Payslip_Template.docx"
python Scripts/generate_full_payroll_audit_pack.py --period 2026-06
```

### Per-employee folder (`payments/<Name_EMP-ID>/`)

PDFs only, filename includes employee name:

- Payslip (Urban Hub template)
- Employment contract (copied from Scribe pack)
- EMP201 employee line (ZA)
- Labour submission proof (ZA)
- Pay Pack 7.7.7 (from emergency paypack pass)
- Proof of payment / transfer slip (QR, bank sub-brand)
- Customer copy proof of submission (QR)
- GPI tracker (bank sub-brand)
- Settlement confirmation
- Credit line confirmation
- Finality certificate
- MT103 / MT950 extracts (bank sub-brand)
- Sender / beneficiary statement extracts
- Nostro + ledger reconciliation
- M1 token + payment token reconciliation

### Payrun root

- `Payrun_Bordereaux_<period>.pdf`
- `Payrun_Summary_<period>.pdf`
- `Payrun_Reconciliation_<period>.pdf`
- `SARS_EMP201_Submission_Receipt_<period>.pdf`
- `Department_of_Labour_Submission_Receipt_<period>.pdf`

## Orchestrator registration

The generator registers with `sovereign_stack_orchestrator.orchestrate_generation`:

- `payroll-audit-pack`
- `vault-pairing-signoff`
- `bank-integration-signoff`

## Statutory remittance gate (fail-closed)

SARS EMP201 and Department of Labour **payments** are **not** executed by this
runbook. Submission receipt PDFs are evidence that packs were prepared.

To execute statutory remittances:

```
CONFIRM RUNBOOK EXECUTION: RB-PAYROLL-STATUTORY-REMITTANCE-V777
```

## Resume orchestrator

After pack generation:

```powershell
python Scripts/generate_full_payroll_audit_pack.py --period 2026-06 --register-orchestrator
```

Emergency payroll orchestrator resume (payments dispatch) remains gated on PNR
preflight and operator confirmation — see `RB-EMERGENCY-PAYROLL-SOV-001`.
