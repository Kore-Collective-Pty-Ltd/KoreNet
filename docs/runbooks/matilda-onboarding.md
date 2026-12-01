# Matilda Tenant and Welcome Publication

## Implemented Scope

Two workflows are registered in the executor source, not yet deployed:

- `RB-MATILDA-TENANT-PROVISION-001`: creates or verifies the fixed Matilda tenant **record** through the existing authenticated API. It independently reads the persisted record. The API proposes `matilda.korenet.cloud` and `matildaadmin.korenet.cloud`; neither domain is deployed by this workflow.
- `RB-MATILDA-WELCOME-PUBLISH-001`: verifies that tenant, then conditionally uploads the reviewed ZIP into an **existing private** `matilda-onboarding` container, under a tenant-ID/digest path. It verifies metadata, byte count and downloaded SHA-256. It neither replaces existing data nor creates public/SAS links or grants Melanie access.

No M365 user, key, certificate, vault, bank gateway or online orchestrator is created. No balance, token or ledger state changes. The original pack remains accurate about its document-production-session observations; publication does not retroactively turn those into live verification.

## Payloads

Prepared tenant parameters are in `config/tenants/matilda/payloads/`. They contain no credentials or approvals. `execute=true` is only an intent parameter, not authority to run locally.

Regenerate into a new directory:

```powershell
python Scripts/prepare_matilda_onboarding_payloads.py --out-dir .tmp/matilda-parameters
```

After tenant provisioning, independently read its ID and confirm the approved storage account, then generate publication parameters as well:

```powershell
python Scripts/prepare_matilda_onboarding_payloads.py --out-dir .tmp/matilda-publication --tenant-id $VerifiedMatildaTenantId --storage-account $ApprovedStorageAccount
```

The generator refuses missing publication inputs and existing output directories. It does not invent tenant IDs, sign envelopes, populate confirmation fields or execute commands. Handoff file hashes are **not** approval-envelope `parametersSha256` values; the existing approval tooling canonicalises the exact parameter object.

## Production Prerequisites

1. Build and validate the full executor image with the modified Dockerfile. The reviewed ZIP must be present in the build context; `.dockerignore` allows only this release. Commit/publish it with the candidate source using the normal reviewed process. The legacy `Dockerfile.overlay` does **not** package these assets; do not deploy an overlay and expect these handlers to work.
2. Use the approved rollout mechanism to deploy the executor candidate. No existing gate, approval algorithm, PNR preflight or kill-switch behavior has been changed. Verify the two runbooks in the **live** registry before invoking either.
3. Confirm the executor's Workload Identity can authenticate to `https://api.korenet.cloud/api/tenants` using `api://korenet-production/.default`. A locally available credential does not prove production API acceptance. The API remains responsible for JWT signature/issuer/audience and permission checks.
4. Have the storage owner select an existing approved account, disable account-level anonymous blob access, and confirm the private `matilda-onboarding` container. Give the executor identity only the required container-scoped blob access through the existing IAM process. *(mandatory: least-privilege grant by the resource owner — an agent may not widen its own access; role: storage owner/IAM admin; resume automation: none.)* These handlers never create roles, containers or storage accounts.
5. Bind `MATILDA_WELCOME_STORAGE_ACCOUNT` to that account in a reviewed executor deployment change. The signed payload account must match this setting. Neither connection strings, storage keys nor SAS tokens are accepted as payloads.
6. Arrange recipient access separately through the authorised identity/document-delivery process. *(mandatory: recipient access is a separate authorised
   process outside this runbook's scope; role: identity/document-delivery owner;
   resume automation: out of scope.)* A successful upload is not evidence that Melanie can download it.

The handler uses `DefaultAzureCredential`; keys are never loaded into the pack. The Blob SDK runtime dependency is pinned to the tested `azure-storage-blob==12.30.1`.

SDK references: https://learn.microsoft.com/azure/storage/blobs/storage-blob-upload-python and https://learn.microsoft.com/azure/developer/python/sdk/authentication/azure-hosted-apps .

## Invocation Sequence

For each stage, use `runbooks_execute` through the governed executor. Never run `rb_matilda_onboarding_001.py` directly to bypass server-side checks.

1. Review the dry-run parameter file and obtain a fresh approved signing envelope for that exact object.
2. The operator supplies the exact matching confirmation phrase:
   - `CONFIRM RUNBOOK EXECUTION: RB-MATILDA-TENANT-PROVISION-001`
   - `CONFIRM RUNBOOK EXECUTION: RB-MATILDA-WELCOME-PUBLISH-001`
3. Invoke with a UUID correlation ID, registered runbook ID, parameters and the approved envelope. The executor performs its normal preflight, signature, replay, phrase and audit checks before dispatch.
4. Inspect dry-run output. It validates local inputs and package integrity only, makes no network calls and explicitly says `externalStateVerified=false`. It cannot prove API auth, storage permissions or recipient access.
5. Review the corresponding execute parameters; changing `execute` changes the signed object. Use a **new** envelope/nonce and the operator confirmation, never reuse the dry-run envelope.
6. Independently inspect the execution receipt and recorded postconditions. Stage one reports `PERSISTED_RECORD_ONLY`; stage two reports `PRIVATE_BLOB_READBACK`. Neither means full tenant infrastructure or bank production readiness.

Do not invoke tenant provisioning concurrently. The API owns application-ID idempotency, and its examined implementation lacks a demonstrated concurrency guarantee. Conflicting records fail before POST; any concurrency/timeout uncertainty requires independent inspection.

## Failure and Recovery

The Python process emits redacted structured output and exits nonzero. The executor publishes the failure to `korenet-infrastructure-errors`, then its global error path notifies Teams. Tokens, exception response bodies and credentials are not included in the Python output.

There is no destructive automatic rollback. If the API write succeeds but read-back fails, preserve the record and audit, investigate through an authenticated read, then rerun the idempotent lookup path. The receipt says whether POST was submitted, **not** that this invocation necessarily created a new record.

Blob writes are conditional and content-addressed. A pre-existing matching object is read and verified; a mismatched object fails without overwrite. Upload races re-read the winner. If upload succeeds but verification fails, keep the object for investigation rather than deleting potentially shared evidence. Missing or changing privacy metadata fails closed. Do not advertise a released object until verified.

Use fresh approval envelopes for retries; preserve business scope and correlation lineage. No recovery action may alter financial records, grant permissions, publish publicly or bypass the executor.

## Validation

```powershell
python -m pytest tests/test_matilda_onboarding_runbook.py -q --noconftest
node Tools/runbook-executor/node_modules/jest/bin/jest.js --config Tools/runbook-executor/jest.config.js --runInBand --runTestsByPath Tools/runbook-executor/src/matildaOnboardingRunbook.test.ts Tools/runbook-executor/src/tyganpayTenantOnboardRunbook.test.ts
node Tools/runbook-executor/node_modules/typescript/bin/tsc -p Tools/runbook-executor/tsconfig.json --noEmit
```

Tests use fake authenticated API/storage adapters and the real packaged ZIP; they make no production calls. Reference specs are the two `config/runbooks/RB-MATILDA-*.yaml` files. Stage ordering and remaining workstreams are in `config/tenants/matilda/workflow.yaml`.

Validation on 2026-09-10: scoped Python and executor registration tests pass. Full executor type-check is blocked by `TS2345` at `Tools/runbook-executor/src/korsRoutingRepairRunbook.ts:147` (a string passed to an inferred literal-union `includes` argument). That file is outside the Matilda edits and has not been modified by this work. Resolve that build blocker and rerun the full type-check before building or deploying a candidate. No image build or live execution is claimed.