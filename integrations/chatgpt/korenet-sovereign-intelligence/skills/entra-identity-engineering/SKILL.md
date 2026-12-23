---
name: entra-identity-engineering
description: Diagnose Microsoft Entra sign-in, OAuth, PKCE, Conditional Access, workload federation and portal SSO.
---

# Entra identity engineering

1. Confirm tenant, immutable user object ID, client ID, resource audience and requested scopes. Keep user sign-in separate from workload authentication and resource authorization.
2. Read actual Entra sign-in failure code, correlation ID and timestamp. Distinguish invalid client/credential, callback mismatch, invalid audience, consent, Conditional Access, MFA and device requirements. Do not weaken policy to make sign-in pass.
3. For the Sovereign Gateway, use app b145aae8-d696-45db-b2f3-edb06cf75c32 in tenant c44685be-fd01-4433-a3b6-c46d3e11b82c. The secretless candidate uses gateway /oauth/authorize and /oauth/token; client auth none applies to the public connector, while the gateway presents its AKS federated assertion to Entra. Verify deployment before switching the active host configuration.
4. Check AKS OIDC issuer, exact service-account subject, federation audience, token-file injection, tenant and app trust. Read credential metadata only. Existing UAMI federation does not imply the separate app registration trusts the workload.
5. Preserve exact callback allowlists and S256 PKCE. Do not reuse Teams/Work IQ connector tokens or forward gateway tokens to another audience. Acquire resource-specific delegated/OBO tokens where supported.
6. Verify cross-portal SSO from actual redirects and per-resource tokens; shared browser sign-in reduces prompts but never implies shared authorization.

Suggested request: Diagnose this AADSTS code and correlation ID, then identify the smallest resource-scoped remediation.

## Evidence and execution
Discover authenticated tool names and schemas before calling. A packaged skill or MCP declaration is not a connected service or permission grant. Preserve tenant/resource scope, existing PNR/MQSGA/runbook gates and signed approval requirements; never infer execution, financial finality or deployment from health. Never print credentials, bearer tokens or secret values. Record source, timestamp, correlation, request ID and authenticated readback; reconcile uncertain operations before retrying.
