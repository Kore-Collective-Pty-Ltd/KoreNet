# COV-29B Alternate Rail — Azure Logic App

This runbook explains how to deploy and cut over to the Logic App alternate
rail for the Investec ZAR 29,000,000,000 sovereign cover leg.

## 1. What this rail is for

The default COV-29B rail (`KORENET_COV29B_RAIL` unset or
`SWIFT_ALLIANCE`) drives the SWIFT Alliance Gateway mTLS socket directly
from `InvestecCov29BOrchestrator` using `KORE_SWIFT_GATEWAY_*` creds.

The Logic App rail (`KORENET_COV29B_RAIL=LOGIC_APP`) hands a LICK-signed
envelope of the MT202 COV + pacs.009 COV to an Azure Logic App HTTPS
trigger. The Logic App then drops the FIN/MX body into the Standard Bank
SAA SFTP inbound folder, publishes an audit event to Service Bus, and
returns a bank reference. From KoreNet's point of view it is a single
HTTPS endpoint.

Both rails remain behind the same 5-leg sovereign authority gate and the
same `KORENET_COV29B_EXECUTE=TRUE` human gate. Same partial-transmit
safety: FIN transmitted → MX rejected only writes an MX retry pack, the
FIN is never re-queued under the same UETR.

## 2. Deploy the Logic App

```bash
az deployment group create \
  --resource-group <your-rg> \
  --template-file KoreEcoSystem/repos/LogicApps/deploy/infra/cov29b_swift_logic_app.bicep \
  --parameters \
      logicAppName=korenet-cov29b-swift \
      keyVaultName=koreconfigsa \
      lickHmacSecretName=KORE-LICK-HMAC-KEY \
      serviceBusNamespace=korenet-servicebus \
      serviceBusQueueName=korenet-cov29b-audit \
      saaSftpHost=saa-sftp.standardbank.co.za \
      saaSftpDirectory=/inbound/cov29b \
      saaSftpCredentialSecretName=SAA-SFTP-CREDENTIAL
```

After deploy, fetch the HTTPS callback URL and store it in Key Vault:

```bash
CALLBACK_URL=$(az rest --method post \
  --uri "https://management.azure.com/subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.Logic/workflows/korenet-cov29b-swift/triggers/When_KoreNet_POSTs_a_cover_leg/listCallbackUrl?api-version=2019-05-01" \
  --query value -o tsv)
az keyvault secret set \
  --vault-name koreconfigsa \
  --name COV29B-LOGICAPP-URL \
  --value "$CALLBACK_URL"
```

## 3. Cut KoreNet over to the Logic App rail

Set these env vars on the `InvestecCov29BOrchestrator` invocation (AKS
deployment env, Genesis executor, or ad-hoc run):

| Var | Required | Value |
| --- | --- | --- |
| `KORENET_COV29B_RAIL` | yes | `LOGIC_APP` |
| `KORENET_COV29B_LOGICAPP_URL` | yes | value of `koreconfigsa/COV29B-LOGICAPP-URL` |
| `KORENET_COV29B_LOGICAPP_API_KEY` | optional | extra APIM key, blank to disable |
| `KORENET_COV29B_LOGICAPP_TIMEOUT` | optional | seconds, default `60` |
| `KORENET_COV29B_EXECUTE` | yes for live send | `TRUE` (human gate) |

The existing 5-leg sovereign authority vars remain mandatory.

## 4. Dry run

Leave `KORENET_COV29B_EXECUTE` unset. The orchestrator will generate the
MT202 COV + pacs.009 COV, write a LICK-signed outbox pack with
`AWAITING_HUMAN_GATE`, and NOT call the Logic App. Review the outbox
pack's `:58A:` + `BkToBkInf` on both legs before flipping the execute
flag.

## 5. Live run sequencing

1. Confirm the outbox pack from a prior dry-run matches the routing
   constants (`SBZAZAJJ` → `INVLZAJJXXX` via `INVESTEC-NOSTRO-MARJORIE-20B`,
   `ZAR 29,000,000,000.00`, UETR parity across FIN + MX).
2. Set `KORENET_COV29B_EXECUTE=TRUE` and the Logic App env vars above.
3. Invoke the orchestrator. Expected terminal state:
   `transmission_mode=LOGIC_APP_HTTPS` and
   `transmission_status=TRANSMITTED` with a `bank_refs=[...]` detail.
4. Evidence pack is sealed under `KORENET_SOVEREIGN_EVIDENCE_DIR/
   investec_cov_29b/` regardless of rail — the same LICK signature format
   as the SWIFT Alliance rail.

## 6. Partial-transmit + failure modes

| Situation | `transmission_mode` | `transmission_status` | Side effect |
| --- | --- | --- | --- |
| `RAIL=LOGIC_APP`, URL missing | `OUTBOX_LICK_SIGNED` | `AWAITING_LOGIC_APP_URL` | Outbox pack written |
| Logic App rejects FIN (non-2xx) | `OUTBOX_LICK_SIGNED` | `FAILED` | Full outbox pack written (neither leg sent) |
| Logic App accepts FIN, rejects MX | `OUTBOX_LICK_SIGNED` | `PARTIAL_TRANSMIT` | MX-only retry pack; FIN NOT re-queued |
| Both legs accepted | `LOGIC_APP_HTTPS` | `TRANSMITTED` | No outbox; evidence sealed |

## 7. Rollback

Unset `KORENET_COV29B_RAIL` (or set it back to `SWIFT_ALLIANCE`). The
orchestrator reverts to the mTLS SAA path — no code change or redeploy
needed.
