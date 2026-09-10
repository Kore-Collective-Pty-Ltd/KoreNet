# Four-workload repair and KORS release

Status: prepared operator handoff, NOT executed. No production recovery is claimed.

## Approved repair implementation

Owner approved implementation of the narrow repair runbook on 2026-09-09.
`RB-KORS-PREREQUISITE-REPAIR-001` is now implemented and registered in local
executor source. It is NOT yet verified in the live executor registry.

- Handler: `Tools/runbook-executor/src/korsPrerequisiteRepairRunbook.ts`
- Tests: `Tools/runbook-executor/src/korsPrerequisiteRepairRunbook.test.ts`
- Contract: `config/runbooks/RB-KORS-PREREQUISITE-REPAIR-001.yaml`
- Unapplied RBAC: `deploy/k8s/mcp-runbook-executor/rbac-kors-prerequisite-repair.yaml`

Publish the reviewed executor candidate through its existing deployment process,
apply the approved RBAC to the verified executor ServiceAccount, and verify the
registry entry before requesting a short-lived signature. Confirm the executor's
in-cluster ServiceAccount authentication in `korenet-copilot`, fixed Key Vault read
permission, and network access. Workstation calls use the explicit `akskoreneet`
context; pod calls ignore ambient kubeconfig and use mounted cluster identity.
The source SAS must support the read-only namespace-properties authentication check;
this implementation never expands its permissions or consumes messages.

The signed request must acknowledge that the two Service Bus aliases are shared.
It must bind the intended Service Bus FQDN and the current approved Argo revision.
Land the Graph chart corrections in that revision first; the runbook does not
suspend Argo or claim an out-of-band patch will survive self-healing.

### Operator signing prompt

Only after publication, approval of shared-consumer impact, and verification of the
revision and namespace, run this locally as the authorized signer. Do not send
credentials. The script requests a signature using the existing non-exportable
approval key; the agent must not run it as the operator.

```powershell
$revision = Read-Host 'Verified approved Argo revision (40-character SHA)'
$namespaceFqdn = Read-Host 'Approved Service Bus namespace FQDN'
if ($revision -cnotmatch '^[a-f0-9]{40}$') { throw 'Invalid revision' }
if ($namespaceFqdn -cnotmatch '^[a-z0-9-]{6,50}\.servicebus\.windows\.net$') { throw 'Invalid namespace FQDN' }
$request = @{
  execute = $false
  expectedArgoRevision = $revision
  expectedServiceBusNamespace = $namespaceFqdn
  acknowledgeSharedSecretConsumers = $true
  executionIntentObject = @{
    runbookId = 'RB-KORS-PREREQUISITE-REPAIR-001'
    requestedAction = 'REPAIR_FOUR_KORS_PREREQUISITES'
    movesMoney = $false
    financialExecution = $false
    verificationOnly = $false
  }
}
$json = $request | ConvertTo-Json -Depth 5 -Compress
& ./Scripts/mint-golive-arm-approval.ps1 -SigningKeyName 'rb-approval-bryan-maiden' -RunbookId 'RB-KORS-PREREQUISITE-REPAIR-001' -ParametersJson $json
```

This first request is a server dry-run plus read-only credential authentication.
After it succeeds, the operator changes `execute` to `$true` and signs that new
parameter object. Do not reuse the dry-run signature for execution. Both calls use:

`CONFIRM RUNBOOK EXECUTION: RB-KORS-PREREQUISITE-REPAIR-001`

The outer executor verifies the signed envelope, confirmation, nonce/replay state,
and PNR before dispatch. A failed run reports the stage and rollback outcome, never
raw SDK or subprocess errors. Rollback restores owned configuration only and does
not claim that the original unhealthy workloads have become healthy.

## Repair prompt

Repair the following existing deployments in context `akskoreneet`, namespace
`korenet`, before retrying the KORS gateway release:

- `energy-credits`
- `korenet-akskoreneet-security`
- `korenet-akskoreneet-smartcity`
- `korenet-akskoreneet-visibility-engine-sa`

Use an authorized operator or a reviewed, registered executor path. This document
does not register a runbook, grant authority, or supply a signed approval. Do not
reuse a differently scoped runbook or an expired approval envelope.

### 1. Preserve the baseline

Read the current deployment UIDs, resource versions, images, replica counts,
container names, environment references, and Argo ownership. Preserve unrelated
changes and capture rollback state in protected storage. Do not export secret
values into logs, chat, artifacts, command arguments, or source control.

Do not change images, replicas, payment controls, the PNR gate, or the approved
unavailable-deployment baseline. Do not activate workloads in `korenetprod`.

### 2. Repair Graph references

In each of the four deployments, map these application environment variables to
the identically named keys of the existing `korenet-secrets` Secret:

| Environment variable | Secret key |
| --- | --- |
| `MicrosoftGraph__TenantId` | `MicrosoftGraph__TenantId` |
| `MicrosoftGraph__ClientId` | `MicrosoftGraph__ClientId` |
| `MicrosoftGraph__ClientSecret` | `MicrosoftGraph__ClientSecret` |

The generic `azure-client-secret` key was empty when inspected. The dedicated
Graph keys were present and nonempty; that is not authentication verification.
Validate that the dedicated tenant, application, and credential belong together
through a token request, keeping the token and secret entirely inside the
authorized execution process. Do not rotate credentials or substitute a managed
identity client ID as the application identity without separate authorization.

Matching chart edits already exist in these paths; preserve concurrent work:

- `Infrastructure/helm/korenet-umbrella/charts/energy-credits/templates/deployment.yaml`
- `Infrastructure/helm/korenet-umbrella/charts/security/templates/deployment.yaml`
- `Infrastructure/helm/korenet-umbrella/charts/smartcity/templates/deployment.yaml`
- `Infrastructure/helm/korenet-umbrella/charts/visibility-engine-sa/templates/deployment.yaml`

### 3. Restore Service Bus configuration

The previous `energy-credits` container failed inside `AddOmegaEngine` because
`ServiceBusClient` rejected the connection-string properties. Its configuration
includes `ConnectionStrings__ServiceBus` and `AZURE_SERVICEBUS_CONNECTION_STRING`.
Their referenced Secret keys failed the redacted structural check.

The repository synchronizer identifies `koreconfigsa/ServiceBus-ConnectionString`
as the source for the shared aliases. Treat that as a source reference, not proof
that the stored credential is valid or targets the intended namespace.

Through the authorized credential-handling process, validate the source with the
Azure Service Bus SDK parser, confirm the intended namespace against approved
configuration, and perform a read-only authentication check. Do not publish,
receive, acknowledge, or remove business messages as a connectivity test.

Only after validation, restore the existing aliases consumed by energy-credits:

- `korenet/korenet-secrets:ConnectionStrings__ServiceBus`
- `korenet/korenet-secrets:azure-servicebus-connection-string`

This Secret is shared: review other consumers before changing its aliases.
Preserve every unrelated key and reject concurrent changes using a resource-version
precondition. Verify the resulting values against the validated source in memory;
report only pass/fail. If the source is missing, invalid, or belongs to another
namespace, stop and report that specific blocker. Do not invent a replacement.

Do NOT run `Scripts/sync_korenet_managed_service_secrets.sh` for this repair: it
changes unrelated credentials and its dry-run prints secret-bearing values.

### 4. Apply and verify the four repairs

Use server-side dry-run and the approved execution path for changes. Account for
Argo ownership so an out-of-band reference repair is not silently overwritten.
Restart only the four named deployments after configuration has been validated.
Environment-variable secret updates do not refresh already-running processes.

Verify updated, ready, and available replicas equal each deployment's captured
desired count, with observed generation current. Inspect new-container logs for
Graph configuration failures and Service Bus constructor/authentication failures.
Check actual read-only dependency operations, not only unconditional `/health`
responses. Restore only this operation's changes if verification fails; refuse
rollback over concurrent operator changes. Emit correlated audit/error events.

### 5. Resume the original KORS release

Original gateway correction: PR #7234, commit
`c0d0a95f8d29f2bacac6f62ab0a03c3108831504`.

Recorded rollback: `d36902f1e390def973bbde9dcd995c333d05f77c`; verify it against
the live ApplicationSet before binding any approval.

The original gateway commit does not contain the Graph-reference repairs. Do not
deploy it blindly over repaired configuration. Publish/review a combined immutable
revision containing the gateway correction and the required configuration repairs,
or establish an approved reconciliation strategy that preserves the repairs.
Exclude PaymentsSA database commit `12738699749bbe7c3c2f6562ba405ac202552a67`.

Once the four deployments are verified and the immutable release/rollback pair
and health baseline are known, prepare the exact parameters for
`RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001`. Request a fresh operator-signed RS256
envelope bound to those parameters and the exact confirmation phrase:

`CONFIRM RUNBOOK EXECUTION: RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001`

The phrase alone is not sufficient. Never generate the operator's signature or
relax PNR/kill-switch checks. Do not add these four failures to an accepted
baseline as a substitute for repairing them.

After rollout, verify KORS gateway ownership and upstream routing by namespace.
The umbrella owns `korenet/kors-golive`, not the separate `default/kors-golive`.
Resolve the `rtgs-connector` upstream using actual Service/Endpoint records; the
previously observed connector was in `default`, while the `korenet` configuration
used an unqualified hostname. Verify network access and real read-only upstream
responses; messaging gateway fallback health and empty lists do not prove bank
connectivity. Do not execute payments to test routing or claim settlement success
without independent bank evidence.

## Evidence and limitations

- Previous-container logs identify the Graph startup failures in security,
  smartcity, and visibility-engine-sa, and the Service Bus failure in energy-credits.
- Dedicated Graph keys were nonempty; generic `azure-client-secret` was empty.
- Service Bus aliases were nonempty but failed the structural check. Their values
  were not included in output; no successful authentication was established.
- Local Helm render assertions passed for all four charts: each Graph environment
  variable appears once and references its dedicated Secret key.
- Audit correlation: `9665592d-4dca-49c4-9af1-5554658926dd`.
- These are session observations from 2026-09-09, not a perpetual health claim.
- Live repair and rollout remain pending authorized execution and verification.