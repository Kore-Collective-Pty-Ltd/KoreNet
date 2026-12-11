---
name: key-vault-engineering
description: Diagnose Azure Key Vault workload access, RBAC, private endpoints, certificate lifecycle and safe credential rotation.
---

# Key Vault engineering

Resolve the exact vault resource, tenant and caller identity. For koreconfigsa, obtain the resource ID from the real inventory rather than assuming its subscription or resource group. Inspect health, diagnostic/audit events, private endpoint/DNS/firewall, RBAC versus access-policy mode and caller authorization.

Use managed/workload identity and resource-scoped permissions. Compare the requested operation with the minimum data-plane role; management-plane Contributor does not itself establish data access. Do not broaden roles or disable network isolation as a connectivity fix.

Read secret/certificate/key metadata only: names when needed, enabled/expiry/version, certificate thumbprint and rotation status. Never retrieve or print secret values, private keys, PFX contents or access tokens. No secrets belong in plugin archives or chat. The secretless gateway OAuth path should not load CHATGPT-ENTRA-CLIENT-SECRET; confirm its absence from the deployment and successful federated exchanges before retiring prior credentials.

Plan certificate renewal through the existing CA/CSI/Key Vault integration. Check consumers, version pinning, propagation and rollback; an imported APIM certificate copy may require explicit refresh. Respect soft-delete/purge protection and never purge or disable an in-use key as troubleshooting.

Suggested request: Verify gateway workload access to Key Vault and certificate rotation readiness using metadata and audit evidence only.

## Evidence and execution
Discover authenticated tool names and schemas before calling. A packaged skill or MCP declaration is not a connected service or permission grant. Preserve tenant/resource scope, existing PNR/MQSGA/runbook gates and signed approval requirements; never infer execution, financial finality or deployment from health. Never print credentials, bearer tokens or secret values. Record source, timestamp, correlation, request ID and authenticated readback; reconcile uncertain operations before retrying.
