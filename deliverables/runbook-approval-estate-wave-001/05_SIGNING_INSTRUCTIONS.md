# Signing instructions — RB-ESTATE-DEPLOY-WAVE-001

parametersSha256 (precomputed, canonical JSON per 04_SIGNING_PROCEDURE.md):
  ceb7aa4321bcef3933bb8754d3fa04766b6e69530e2d72c023ee57d96ad81ddf

The parameters file (02_PARAMETERS.json) is final — any change requires
recomputing parametersSha256.

## Sign via repo tool (Key Vault; key never leaves HSM)

```
cd Tools/runbook-executor
npx tsx src/signApprovalEnvelope.ts   --key-id https://<vault>.vault.azure.net/keys/<key>/<version>   --authority-id bryan-maiden   --authority-role sovereign-signer   --source-channel sovereign-quorum-approvals   --runbook-id RB-ESTATE-DEPLOY-WAVE-001   --parameters-file ../../deliverables/runbook-approval-estate-wave-001/02_PARAMETERS.json   --lifetime-seconds 300
```

The tool generates correlationId, nonce, issuedAt/expiresAt and prints the
signed envelope. Then execute via mcp-runbook-executor `runbooks_execute`
with the exact phrase in 01_CONFIRMATION_PROMPT.txt, the parameters object,
and the returned envelope — within the 5-minute window.

## Scope note

10 of 13 units already run live (dispatcher skips them). Live creates are:
credential-lifecycle, sentinel-web-api, sentinel-web-app (server dry-run
validated). credential-lifecycle rollout timed out in test apply —
investigate before executing.
