---
name: production-executor
description: Use live KoreNet production executor readiness, exact-scope authorization, signed operational handoff, and evidence-based rollout validation.
---

# Production executor
<<<<<<< origin/main
This plugin targets production, not a simulated development environment. Authentication to the Entra-protected Sovereign Gateway is distinct from permission to mutate production resources. Call executor.requirements and executor.readiness first. The latter connects to the actual Bob mTLS ingress and requests bob_getOperationsReadiness only. Its response proves at most Bob-reported transport and executable registry readiness; it does not establish the caller's execution entitlement, PNR approval, or independent certification.
=======
This plugin targets production, not a simulated development environment. Authentication to the Entra edge is distinct from permission to mutate production resources. Call executor.requirements and executor.readiness first. The latter connects to the actual Bob mTLS ingress and requests bob_getOperationsReadiness only. Its response proves at most Bob-reported transport and executable registry readiness; it does not establish the caller's execution entitlement, PNR approval, or independent certification.
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

## Dedicated provisioning
The authorized platform operator must provision a distinct gateway-owned client certificate/key and trusted server CA via approved custody and restrict its access to the readiness interface before enabling KORENET_BOB_READ_ENABLED=true. Configure KORENET_BOB_READ_CERT_FILE, KORENET_BOB_READ_KEY_FILE and KORENET_BOB_READ_CA_FILE as file references. Never send their contents to ChatGPT, include in archives, borrow Bob's downstream identity or bypass mTLS with an internal HTTP endpoint. No credentials or live grants are supplied by this skill.

## Governed operational handoff
The repository already defines Bob's signed operational executor contract for RB-ARGO-RECONCILIATION-CONTROL-001 and RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001. Use an independently authenticated authorized operator and the existing Bob/executor interface; the ChatGPT plugin does not expose bob_executeOperations or runbooks_execute. Before any authorized action, require resource-specific user entitlement, exact immutable parameters, exact runbook ID and correlation, valid signed approval envelope, PNR, required independent release gates, and a reviewed rollback plan. Unknown execution outcomes must be reconciled against durable audit and resource readback without retries. No financial execution, arbitrary shell, generic proxy, RBAC expansion or credential issuance.

For KQL, Logic Apps, Azure Functions, Kubernetes/AKS, Sentinel and Azure use the corresponding engineering skills. Live execution for each must resolve to an existing reviewed resource-scoped tool and approved operator identity; do not infer a live capability from a skill or a declared catalogue. Record actual deployment SHA, image digest, authenticated readback, audit receipt, scope and independent MQSGA decision. Do not claim deployment if the connector or receipt is missing.
