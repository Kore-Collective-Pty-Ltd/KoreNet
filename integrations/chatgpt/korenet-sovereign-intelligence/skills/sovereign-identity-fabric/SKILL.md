---
name: sovereign-identity-fabric
description: Governed single Entra identity entrance, Work IQ delegation proof, Azure and Dev Box authentication diagnostics, Executor, Finality and Ledger Truth.
---

# Sovereign Identity Fabric
Use the single `korenet-sovereign` MCP connection. Do not create aliases or request another OAuth client for individual capabilities. Reuse the existing Entra browser session when the host supports it; respect consent and conditional access. Never copy connector tokens, secrets, cookies, or refresh tokens between applications.

## Identity diagnostics
- Check tenant + immutable object ID, app assignment, MFA/conditional access, risk, and token audience/issuer; use authorized Entra sign-in logs for failures.
- The edge's GET /identity/workiq/me is an opt-in, authenticated operator diagnostic (not an MCP tool). It exchanges a validated gateway access token for a delegated Graph token and checks /me against the caller oid; it requires separately provisioned server-side OBO credential and Graph delegated User.Read consent. Do not request a token in chat. A successful diagnostic does not prove all Work IQ tools are delegated.
- The Entra edge now intercepts all 20 m365.* tools and issues request-local OBO tokens. It checks Graph /me against the authenticated caller, rejects cross-user selectors, and never forwards these tools to the app-only gateway. Internal fleet workloads remain separate. Require live consent/identity and access-denial evidence before declaring delegated access operational. Responses are bounded first-page metadata/results; continuation links are omitted.
- Record correlation ID, status and failing resource; do not log tokens or claims challenges containing sensitive information.

## Azure / AKS / Dev Box
With an authorized Azure CLI session, run `Scripts/identity/diagnose-entra-azure-devbox.sh` from the repo. Scope the subscription, tenant, optional Dev Center endpoint and project. No role assignment, session reset, restart, deletion, or deployment. A successful Azure inventory read does not prove Dev Box RDP or Kubernetes access. Inspect Entra sign-in logs, device compliance, Dev Box project/user assignment, provisioning and network health separately. If the Dev Center CLI extension is not installed, stop and use the approved workstation tooling.
Use kubernetes-azure-engineering for scoped cluster reads and governed remediation.

## Operational capability
1. Discover actual tools via the gateway. Call executor.requirements and executor.readiness; distinguish transport readiness, operator entitlement, signed approval and actual execution.
2. Call finality.requirements, finality.overview, ledger.truth, ledger.finality and sentinel.overview. Separate DLT confirmation, TRN dispatch, RTN evidence, bank posting, beneficiary credit and reconciliation. Never infer finality from OAuth or readiness.
3. Use governance.mqsga_requirements for independent release evidence. Preserve existing deny rules, institution-specific authorization, PIM, least privilege and separate execution approval.
4. Azure management operations and Dev Box actions need resource-specific authorization. Never relay Graph access tokens to Azure, Dev Center or the Gateway. Use independent resource-audience tokens; no app-only escalation.
5. Report unknowns and blocking permissions, not fabricated availability.
