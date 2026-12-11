# MetroBank CHF 500M Execution Handoff

This handoff captures the confirmed operator intent for the MetroBank CHF 500M
runbook and the exact verified transaction anchors. It does not represent an
executed runbook from chat.

## Confirmation

- Recorded confirmation phrase: `CONFIRM RUNBOOK EXECUTION: RB-METROBANK-CHF500M-KIP-POSTCOMPLETE-GFO777`
- Confirmation status: valid for Runbook A
- Chat execution status: not executed from this session because the required governed execution surface is not available in the toolset

## Runbook ID

- `RB-METROBANK-CHF500M-KIP-POSTCOMPLETE-GFO777`

## Verified transaction anchors

- Kore ID: `KORE-TXN-09052601/C5CB9FB6-D914`
- UETR: `4109baed-8d8a-425a-a597-d16bfafadb1c`
- Transaction reference: `KC-NOSTRO-METROBANK-CHF-2026-05-09-F523E9`
- Amount: `500000000 CHF`
- Settlement type: `T+0 NOSTRO INTRABANK`
- Source account: `KORE-NOSTRO-MBTC-CHF-001`
- Beneficiary account: `FIDELITER-MBTC-CHF-001`
- Verified bank officer: `CHESKA BUAN`

## Verified evidence files

- `.bankbridge_pop_body.txt`
- `bankbridge-pop-payload.json`
- `bankbridge_deposit_body_2.txt`
- `bankbridge_deposit_body_3.txt`
- `retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign.py`

## Required KIP resync payload

```json
{
  "koreId": "KORE-TXN-09052601/C5CB9FB6-D914",
  "transactionRef": "KC-NOSTRO-METROBANK-CHF-2026-05-09-F523E9",
  "uetr": "4109baed-8d8a-425a-a597-d16bfafadb1c",
  "includeTraces": true,
  "includeCompliance": true,
  "includeVaultOps": true
}
```

## Operator preflight checklist

*(mandatory: governed execution on the operator workstation — steps 2–7 load
production credentials and verify live health; role: authorized operator;
resume automation: none for credential load — secrets never transit an agent.
Item 1 carries an automation-gap noted below.)*

1. Verify the four evidence files above all match the same Kore ID, UETR, transaction reference, amount, and beneficiary account.
   *(automation-gap: evidence-consistency checker — a read-only script that
   parses the four evidence artifacts and asserts identical Kore ID / UETR /
   transaction reference / amount / beneficiary — blocked on authoring that
   checker; until then the operator performs the cross-check.)*
2. Load live `KORENET_JWT_SECRET` or `JWT_SECRET`.
3. Load live `LICK_HMAC_SECRET` or `KORE_LICK_HMAC_KEY`.
4. Confirm KIP API health is green.
5. Confirm OmniFinal-MX post-transfer completion path is green.
6. Confirm `korenet_protocol.GFO_777_OPERATIONS` loads in the governed production environment.
7. Confirm no fallback, stub, or test credentials are active.

## Non-executed operator command sequence

These commands are for the governed operator environment only. They were not
executed from this chat session.

```powershell
$env:KORENET_JWT_SECRET="<production secret>"
$env:LICK_HMAC_SECRET="<production secret>"
python .\retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign.py
```

## Execution policy reminder

- The repo-backed MetroBank script directly executes GFO operations `1..36`.
- If full sovereign 777 completion is required, operations `37..777` require a second governed continuation in the operator environment.
- Do not mark `GFO777_COMPLETE` unless all 777 operations are executed and logged.

## Expected evidence after governed execution

- KIP resync response and documentation URL
- OmniFinal-MX post-transfer completion evidence
- GFO operations log
- Pay Pack PDF v7.7.7
- Execution summary JSON
- Archived POP and deposit slip evidence

## Constraint note

This chat session could validate the confirmation phrase and prepare the handoff,
but could not execute the runbook because the required `runbooks_execute`
capability is not exposed in the current tool list.