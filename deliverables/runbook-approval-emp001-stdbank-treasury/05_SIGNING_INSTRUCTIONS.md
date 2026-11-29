# Execution procedure — RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001

1. Owner fills `ownerSupplied` in `APPROVAL_TICKET.yaml` (amount, payeAmount,
   payPeriod, koreId, uetr) and ratifies — merge the PR or written ratification
   referencing `APPR-EMP001-STDBANK-TREASURY-2026-11-28-001`.
2. Copy `02_PARAMETERS.template.json` -> `02_PARAMETERS.json`, fill the same
   values, set `dryRun` deliberately (true = no money moves).
3. Sign the approval envelope (5-minute lifetime — execute immediately):

       cd Tools/runbook-executor
       npm run sign:approval -- \
         --key-id https://koreconfigsa.vault.azure.net/keys/rb-approval-bryan-maiden/8acb7ff3657f4f9b801b7c58111e6cf6 \
         --authority-id bryan-maiden --authority-role sovereign-signer \
         --source-channel sovereign-quorum-approvals \
         --runbook-id RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001 \
         --parameters-file 02_PARAMETERS.json

4. Execute via `runbooks_execute` with the exact phrase, the parameters, and
   the envelope. Requires PNR Armed + kill-switch clear.
5. Postflight: the runbook leaves customer-visible PENDING until an independent
   Standard Bank credit confirmation arrives — that is correct behavior, not a
   failure.
