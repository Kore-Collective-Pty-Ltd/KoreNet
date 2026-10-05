# Signing instructions — RB-ESTATE-DEPLOY-WAVE-001

`parametersSha256` is computed over canonical JSON of `02_PARAMETERS.json`
(per deliverables/runbook-approval-szl/04_SIGNING_PROCEDURE.md). Current
value is derivable from the file; regenerate after any parameter change.

## Sign via repo tool (Key Vault; key never leaves HSM)

```
cd Tools/runbook-executor
npx tsx src/signApprovalEnvelope.ts \
  --key-id https://<vault>.vault.azure.net/keys/<key>/<version> \
  --authority-id bryan-maiden \
  --authority-role sovereign-signer \
  --source-channel sovereign-quorum-approvals \
  --runbook-id RB-ESTATE-DEPLOY-WAVE-001 \
  --parameters-file ../../deliverables/runbook-approval-estate-wave-001/02_PARAMETERS.json \
  --lifetime-seconds 300
```

The tool generates correlationId, nonce, issuedAt/expiresAt and prints the
signed envelope. Then execute via mcp-runbook-executor `runbooks_execute`
with the exact phrase in 01_CONFIRMATION_PROMPT.txt, the parameters object,
and the returned envelope — within the 5-minute window.

## Status note (2026-10-05)

Wave executed under direct owner instruction (executor envelope path was
unavailable — bryan-maiden private key not in reachable vaults). Results:
10/13 units already live (skipped); sentinel-web-api, sentinel-web-app,
credential-lifecycle deployed 2/2 healthy, digest-pinned. Record retained
for executor-mediated re-execution / audit replay.
