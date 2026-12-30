# Bob administration

Use MCP tools/list on the authenticated Bob HTTP server. The verification suite catalogue is separate. Each tool takes the configured tenantId and a new UUID correlationId. All operations below are inspection or preparation only. The existing signed Argo executor allowlist is unchanged.

## Tools and runtime dependencies

| Area | Tool | Output and limits |
| --- | --- | --- |
| Gpu | bob_getNvidiaGpuInventory | NVIDIA Kubernetes capacity and allocatable units by node, including MIG and shared resources. Unit counts do not measure utilisation. |
| Gpu | bob_getNvidiaGpuOperator | NVIDIA daemonset rollout and device plugin detection. This is a name-based component check. |
| Gpu | bob_prepareNvidiaGpuMaintenance | Supply node, uid and cordon. Returns a JSON Patch with UID and resource version tests. Cordon changes scheduling for the entire node. No drain, reset, driver installation or patch execution. Re-read before any separate approved reversal. |
| Pipeline | bob_getPaymentPipelineDeployments | Images and rollout convergence of default/korepipeline and default/koresettle. |
| Pipeline | bob_getPipelineRuns | Up to 100 GitHub Actions runs on the resolved main commit. A partial or empty result cannot prove a passing release. |
| Pipeline | bob_getPipelineStages | CRM deal counts by stage type and status. |
| Pipeline | bob_preparePipelineBuild | Review the GlobalPipelines build-only request pinned to current main. |
| Corridor | bob_getCorridorAdministration | Optional code filter. Fabric routes and CRM links are separate. Empty Fabric results cannot establish operational availability. |
| Corridor | bob_prepareCorridorRescore | Supply code and decimal strings liquidityAvailable and liquidityRequired. Produces a dry-run request using caller inputs. CRM-only assessments cannot activate a corridor. |
| Correspondent | bob_getNostroVostroCoverage | Optional three-letter currency. Independent CRM and Fabric counts. Do not add them together or infer pairings. |
| Correspondent | bob_getNostroVostroReconciliation | Optional currency. Groups match status and missing references. No account numbers, names, balances or posting evidence. |
| Correspondent | bob_getNostroClassificationScope | Current global count of untyped pairings explicitly flagged as nostro. |
| Correspondent | bob_prepareNostroClassification | Pass the reviewed expectedRowCount. Stops on count drift. Reconcile the exact affected set separately before any live change. |
| Correspondent | bob_prepareNostroVostroReview | Required currency. Produces a reconciliation review without inferring a Vostro position from a missing nostro flag. |

## Access and rollout

1. Use Bob's existing Entra middleware and tenant. The new policy checks the validated caller's tenant, object ID, expiry and area-specific grant on every request. Define and assign only the approved Entra application roles or delegated scopes named `KoreNet.Bob.<Area>.Read` and `KoreNet.Bob.<Area>.Prepare`. Use the exact area names in the table. Prepare includes Read in that area. The code does not grant these permissions. Stdio, unauthenticated HTTP and generic gateway execution privileges alone cannot access the new data.
2. For Kubernetes checks use the existing read-only kubectl adapter. Bob needs list on daemonsets and get on the two deployments. Node inventory and patch preparation additionally require list on core nodes. The repository's shared service account binding lacks that grant. Prefer a dedicated approved Bob identity for node visibility. Never grant patch, exec or drain for these tools.
3. For GitHub discovery mount a read-only credential using BOB_GITHUB_TOKEN_FILE with repository contents and Actions read access. No caller token is forwarded.
4. For reports verify the existing internal mcp-sql service and cluster network policy. Only fixed SELECT statements with bound filters are sent. Incomplete, truncated, mismatched or invalid responses fail closed. Narrow large inventories with the code or currency filter.
5. Build and promote an immutable Bob image through the existing release process. Confirm the 14 names with tools/list, test denied and allowed requests for each area, then reconcile the returned evidence with that area's source. Audit hashes are for correlation only. They do not replace authority signatures.
6. Treat proposals as review material. The separate executor must validate the exact runbook, scope, parameters, signed approval, confirmation and PNR. Never use a review hash as the executor parameter digest. No tool here sends an execution request. Roll back by reverting the Bob image through the same release process and removing grants issued solely for this change.
