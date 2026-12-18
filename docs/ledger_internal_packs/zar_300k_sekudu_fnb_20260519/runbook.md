# Runbook - Internal Ledger Pack (ZAR 300k)

## Controls

- Append-only ledger.csv
- No fabricated UETR, TRN, MT, or POP text
- Treasury attaches bank evidence; ops records ledger row

## Intake (partial)

- ZAR 300,000.00 credit
- Daniel Sekudu, FNB, account ****5498
- Bank ref: Kore Collective for ledger beneficiary

## Blocked

POP filename(s) and statement line required before external verification.

## Canonical hash fields (pipe-delimited)

entry_id|recorded_at_utc|entry_type|amount|currency|beneficiary_name|beneficiary_bank|beneficiary_account|method|payment_purpose|internal_approval_ref|bank_reference|bank_pop_filenames|bank_statement_line_ref|evidence_status
