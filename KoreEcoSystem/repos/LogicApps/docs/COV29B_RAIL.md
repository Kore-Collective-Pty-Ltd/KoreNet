# COV-29B Alternate Rail — Azure Logic App as KoreNet SwiftNet Gateway

This runbook explains how to deploy and cut over to the Logic App alternate
rail for the Investec ZAR 29,000,000,000 sovereign cover leg. The Logic
App is an Azure-hosted wrapper around the `korenet_swiftnet_gateway`
reference pattern
([reference bundle](../reference/korenet_swiftnet_gateway/README.md)):
HMAC-SHA256 body signing + mTLS HTTPS POST to a dServer endpoint with an
idempotency key derived from the UETR.

## 1. What this rail is for

The default COV-29B rail (`KORENET_COV29B_RAIL` unset or
`SWIFT_ALLIANCE`) drives the SWIFT Alliance Gateway mTLS socket directly
from `InvestecCov29BOrchestrator` using `KORE_SWIFT_GATEWAY_*` creds.

The Logic App rail (`KORENET_COV29B_RAIL=LOGIC_APP`) hands a LICK-signed
envelope of the MT202 COV + pacs.009 COV to an Azure Logic App HTTPS
trigger. The Logic App then:

1. Verifies the LICK HMAC-SHA256 signature against
   `koreconfigsa/KORE-LICK-HMAC-KEY` (via the
   `https://lick.korenet.cloud/verify` service).
2. HMAC-SHA256 signs the FIN/MX body with the SwiftNet gateway secret
   `koreconfigsa/KORENET-SWIFTNET-GATEWAY-HMAC-KEY`.
3. Delivers the body to the KoreNet SwiftNet Gateway **dServer** endpoint
   over mTLS HTTPS, with `X-Idempotency-Key: cov29b-<uetr>-<leg>`. The
   client certificate is pulled from
   `koreconfigsa/KORENET-SWIFTNET-GATEWAY-CLIENT-PFX` and its password
   from `koreconfigsa/KORENET-SWIFTNET-GATEWAY-CLIENT-PFX-PASSWORD`.
4. Publishes an audit event to `korenet-cov29b-audit` Service Bus with
   both the LICK signature and the gateway HMAC recorded.
5. Returns the dServer bank reference to KoreNet as
   `bank_reference: ...` on HTTP 200.

From KoreNet's point of view it remains a single HTTPS endpoint.

Both rails remain behind the same 5-leg sovereign authority gate and the
same `KORENET_COV29B_EXECUTE=TRUE` human gate. Same partial-transmit
safety: FIN transmitted → MX rejected only writes an MX retry pack, the
FIN is never re-queued under the same UETR.

## 2. Pre-deploy: SwiftNet Gateway secrets

Before first deploy, stage the SwiftNet gateway secrets into
`koreconfigsa`:

```bash
# 1. Gateway HMAC body-signing key (rotate >= quarterly).
az keyvault secret set \
  --vault-name koreconfigsa \
  --name KORENET-SWIFTNET-GATEWAY-HMAC-KEY \
  --value "$(openssl rand -base64 48)"

# 2. mTLS client cert + password (obtained from the dServer operator).
az keyvault secret set \
  --vault-name koreconfigsa \
  --name KORENET-SWIFTNET-GATEWAY-CLIENT-PFX \
  --value "$(base64 -w0 client.pfx)"
az keyvault secret set \
  --vault-name koreconfigsa \
  --name KORENET-SWIFTNET-GATEWAY-CLIENT-PFX-PASSWORD \
  --value "$PFX_PASSWORD"
```

The dServer base URL follows the reference topology
(`korenet_swiftnet_gateway/deployment_topology.json` → `dserver.ip` =
`65.109.233.89`). Use the FQDN the TLS cert was issued for in the
`dServerBaseUrl` parameter (default
`https://dserver.korenet.internal/api/payments`).

## 3. Deploy the Logic App

```bash
az deployment group create \
  --resource-group <your-rg> \
  --template-file KoreEcoSystem/repos/LogicApps/deploy/infra/cov29b_swift_logic_app.bicep \
  --parameters \
      logicAppName=korenet-cov29b-swift \
      keyVaultName=koreconfigsa \
      lickHmacSecretName=KORE-LICK-HMAC-KEY \
      serviceBusNamespace=korenet-servicebus-premium \
      serviceBusQueueName=korenet-cov29b-audit \
      dServerBaseUrl=https://dserver.korenet.internal/api/payments \
      gatewayHmacSecretName=KORENET-SWIFTNET-GATEWAY-HMAC-KEY \
      dServerClientCertPfxSecretName=KORENET-SWIFTNET-GATEWAY-CLIENT-PFX \
      dServerClientCertPasswordSecretName=KORENET-SWIFTNET-GATEWAY-CLIENT-PFX-PASSWORD \
      dServerRequestTimeoutSeconds=30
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

## 4. Cut KoreNet over to the Logic App rail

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

## 5. Dry run

Leave `KORENET_COV29B_EXECUTE` unset. The orchestrator will generate the
MT202 COV + pacs.009 COV, write a LICK-signed outbox pack with
`AWAITING_HUMAN_GATE`, and NOT call the Logic App. Review the outbox
pack's `:58A:` + `BkToBkInf` on both legs before flipping the execute
flag.

## 6. Live run sequencing

1. Confirm the outbox pack from a prior dry-run matches the routing
   constants (`SBZAZAJJ` → `INVLZAJJXXX` via `INVESTEC-NOSTRO-MARJORIE-20B`,
   `ZAR 29,000,000,000.00`, UETR parity across FIN + MX).
2. Set `KORENET_COV29B_EXECUTE=TRUE` and the Logic App env vars above.
3. Invoke the orchestrator. Expected terminal state:
   `transmission_mode=LOGIC_APP_HTTPS` and
   `transmission_status=TRANSMITTED` with a `bank_refs=[...]` detail
   containing the dServer reference echoed from the SwiftNet Gateway.
4. Each Logic App run produces an audit event carrying `lick_signature_hex`,
   `gateway_hmac_hex`, `idempotency_key`, and `dserver_status` on
   `korenet-cov29b-audit`.
5. Evidence pack is sealed under `KORENET_SOVEREIGN_EVIDENCE_DIR/
   investec_cov_29b/` regardless of rail — same LICK signature format as
   the SWIFT Alliance rail.

## 7. Partial-transmit + failure modes

| Situation | `transmission_mode` | `transmission_status` | Side effect |
| --- | --- | --- | --- |
| `RAIL=LOGIC_APP`, URL missing | `OUTBOX_LICK_SIGNED` | `AWAITING_LOGIC_APP_URL` | Outbox pack written |
| Logic App rejects FIN (non-2xx) | `OUTBOX_LICK_SIGNED` | `FAILED` | Full outbox pack written (neither leg sent) |
| Logic App accepts FIN, rejects MX | `OUTBOX_LICK_SIGNED` | `PARTIAL_TRANSMIT` | MX-only retry pack; FIN NOT re-queued |
| dServer mTLS handshake fails | `OUTBOX_LICK_SIGNED` | `FAILED` | Logic App returns 502; KoreNet treats as leg failure |
| dServer returns non-2xx | `OUTBOX_LICK_SIGNED` | `FAILED` or `PARTIAL_TRANSMIT` | KoreNet sees the Logic App response propagated |
| Both legs accepted end-to-end | `LOGIC_APP_HTTPS` | `TRANSMITTED` | No outbox; evidence sealed |

Idempotency: the `X-Idempotency-Key` is deterministic
(`cov29b-<uetr>-<leg>`) so replaying the same envelope against the
dServer must not create a second settlement. The dServer is expected to
return the original `bank_reference` on replay.

## 8. Rollback

Unset `KORENET_COV29B_RAIL` (or set it back to `SWIFT_ALLIANCE`). The
orchestrator reverts to the mTLS SAA path — no code change or redeploy
needed. The Logic App + its managed identity can be left running idle;
re-enable by re-setting the env var.

## 9. Reference bundle

The design of the dServer wire protocol follows the in-repo reference at
[`KoreEcoSystem/repos/LogicApps/reference/korenet_swiftnet_gateway/`](../reference/korenet_swiftnet_gateway/README.md):

- `main.py` — reference sender (IBAN mod-97 validation, HMAC-SHA256
  body signing, mTLS HTTPS POST to dServer, idempotency key).
- `pain001-to-pacs008.xslt` — XSLT for the customer-leg path
  (pain.001 → pacs.008). For the COV leg the orchestrator already emits
  pacs.009 COV directly; no transform is applied in the Logic App.
- `deployment_topology.json` — dServer endpoint, mTLS on nginx-ingress,
  payment-orchestrator container image.
